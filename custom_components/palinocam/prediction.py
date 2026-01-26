"""Prediction image parser for Palinocam integration.

Fetches and parses daily prediction images from the Madrid Health Department.
These images are updated daily and show predictions for today and tomorrow.

The images use color-coded cells to indicate pollen levels:
- Green: Bajo (Low)
- Yellow: Medio (Medium)  
- Orange: Alto (High)
- Red: Muy Alto (Very High)
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime, date
from io import BytesIO
from typing import Any

import aiohttp
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util

from .const import (
    PREDICTION_IMAGE_URL,
    PREDICTION_POLLEN_TYPES,
    PREDICTION_STATION_ORDER,
)

_LOGGER = logging.getLogger(__name__)

# Request timeout in seconds
REQUEST_TIMEOUT = 30

# Image analysis constants (based on observed image structure)
# The image has a header area, then rows for each station (10 stations)
# Each row has two columns: today and tomorrow
# Image size is typically ~2362x3543 pixels
IMAGE_HEADER_HEIGHT = 440  # Pixels from top to first data row
IMAGE_ROW_HEIGHT = 229  # Height of each station row (~2289px / 10 stations)
IMAGE_COL_TODAY_X = 1325  # X coordinate for center of "today" column
IMAGE_COL_TOMORROW_X = 1950  # X coordinate for center of "tomorrow" column
IMAGE_SAMPLE_SIZE = 40  # Size of area to sample for color detection


class PredictionError(Exception):
    """Error fetching or parsing prediction data."""


@dataclass
class PredictionLevel:
    """A single prediction level for a station/day."""

    level: str  # bajo, medio, alto, muy_alto
    level_numeric: int  # 0-3 (bajo=0, medio=1, alto=2, muy_alto=3)
    level_name_es: str
    level_name_en: str


@dataclass
class StationPrediction:
    """Prediction data for a single station."""

    station_code: str
    station_name: str
    pollen_type: str
    today: PredictionLevel | None
    tomorrow: PredictionLevel | None
    prediction_date: date  # The date the prediction was made for


@dataclass
class PredictionData:
    """All prediction data for a pollen type."""

    pollen_type: str  # Spanish name
    pollen_type_slug: str  # URL slug (e.g., "cupresaceas")
    image_date: date  # Date in the image filename
    fetch_time: datetime  # When we fetched this data
    stations: dict[str, StationPrediction]  # station_code -> prediction


def _detect_level_from_color(r: int, g: int, b: int) -> str | None:
    """Detect the prediction level from RGB color values.
    
    Returns the level name or None if color doesn't match any known level.
    
    Known colors from actual images:
    - Green (Bajo): RGB(50, 161, 94), also variations like RGB(40, 130, 76)
    - Yellow (Medio): ~RGB(255, 230, 0) - high red+green, low blue
    - Orange (Alto): ~RGB(255, 140, 0) - high red, medium green
    - Red (Muy Alto): ~RGB(200, 50, 50) - dominant red
    """
    # Green (Bajo/Low) - dominant green channel, low red
    # Actual colors range from RGB(40, 127, 74) to RGB(55, 163, 98)
    if g > 120 and g > r * 1.5 and r < 100:
        return "bajo"
    
    # Yellow (Medio/Medium) - high red and green, low blue
    if r > 200 and g > 200 and b < 120:
        return "medio"
    
    # Orange (Alto/High) - high red, medium green, low blue
    if r > 200 and 100 < g < 200 and b < 120:
        return "alto"
    
    # Red (Muy Alto/Very High) - dominant red channel
    if r > 150 and r > g * 1.5 and r > b * 1.5:
        return "muy_alto"
    
    return None


def _level_to_prediction(level: str | None) -> PredictionLevel | None:
    """Convert a level string to a PredictionLevel object."""
    if level is None:
        return None
    
    level_map = {
        "bajo": (0, "Bajo", "Low"),
        "medio": (1, "Medio", "Medium"),
        "alto": (2, "Alto", "High"),
        "muy_alto": (3, "Muy Alto", "Very High"),
    }
    
    if level not in level_map:
        return None
    
    numeric, es, en = level_map[level]
    return PredictionLevel(
        level=level,
        level_numeric=numeric,
        level_name_es=es,
        level_name_en=en,
    )


def _parse_prediction_image(
    image_data: bytes,
    pollen_type: str,
    pollen_slug: str,
    image_date: date,
) -> PredictionData:
    """Parse a prediction image and extract level data.
    
    This function analyzes the color of specific regions in the image
    to determine the prediction level for each station.
    """
    try:
        from PIL import Image
    except ImportError:
        _LOGGER.error(
            "Pillow library not available. Install with: pip install Pillow"
        )
        raise PredictionError("Pillow library required for prediction parsing")
    
    # Load image
    try:
        img = Image.open(BytesIO(image_data))
        img = img.convert("RGB")
    except Exception as err:
        raise PredictionError(f"Failed to open prediction image: {err}") from err
    
    width, height = img.size
    _LOGGER.debug("Parsing prediction image: %dx%d pixels", width, height)
    
    stations: dict[str, StationPrediction] = {}
    
    # Station names for display
    from .const import STATIONS
    
    for row_idx, station_code in enumerate(PREDICTION_STATION_ORDER):
        station_info = STATIONS.get(station_code, {})
        station_name = station_info.get("name", station_code)
        
        # Calculate Y position for this row
        row_y = IMAGE_HEADER_HEIGHT + (row_idx * IMAGE_ROW_HEIGHT) + (IMAGE_ROW_HEIGHT // 2)
        
        # Sample colors for today and tomorrow columns
        today_level = None
        tomorrow_level = None
        
        if row_y < height:
            # Sample "today" column
            if IMAGE_COL_TODAY_X < width:
                try:
                    # Get average color from a small region
                    today_colors = _sample_region(
                        img, IMAGE_COL_TODAY_X, row_y, IMAGE_SAMPLE_SIZE
                    )
                    today_level = _detect_level_from_color(*today_colors)
                    _LOGGER.debug(
                        "Station %s today: RGB(%d,%d,%d) -> %s",
                        station_code,
                        *today_colors,
                        today_level,
                    )
                except Exception as err:
                    _LOGGER.warning(
                        "Failed to sample today color for %s: %s",
                        station_code,
                        err,
                    )
            
            # Sample "tomorrow" column
            if IMAGE_COL_TOMORROW_X < width:
                try:
                    tomorrow_colors = _sample_region(
                        img, IMAGE_COL_TOMORROW_X, row_y, IMAGE_SAMPLE_SIZE
                    )
                    tomorrow_level = _detect_level_from_color(*tomorrow_colors)
                    _LOGGER.debug(
                        "Station %s tomorrow: RGB(%d,%d,%d) -> %s",
                        station_code,
                        *tomorrow_colors,
                        tomorrow_level,
                    )
                except Exception as err:
                    _LOGGER.warning(
                        "Failed to sample tomorrow color for %s: %s",
                        station_code,
                        err,
                    )
        
        stations[station_code] = StationPrediction(
            station_code=station_code,
            station_name=station_name,
            pollen_type=pollen_type,
            today=_level_to_prediction(today_level),
            tomorrow=_level_to_prediction(tomorrow_level),
            prediction_date=image_date,
        )
    
    return PredictionData(
        pollen_type=pollen_type,
        pollen_type_slug=pollen_slug,
        image_date=image_date,
        fetch_time=dt_util.now(),
        stations=stations,
    )


def _sample_region(img, center_x: int, center_y: int, size: int) -> tuple[int, int, int]:
    """Sample the average color from a region of the image.
    
    Returns (R, G, B) tuple of average colors.
    """
    half_size = size // 2
    x1 = max(0, center_x - half_size)
    y1 = max(0, center_y - half_size)
    x2 = min(img.width, center_x + half_size)
    y2 = min(img.height, center_y + half_size)
    
    region = img.crop((x1, y1, x2, y2))
    
    # Calculate average color
    pixels = list(region.getdata())
    if not pixels:
        return (0, 0, 0)
    
    r_sum = sum(p[0] for p in pixels)
    g_sum = sum(p[1] for p in pixels)
    b_sum = sum(p[2] for p in pixels)
    count = len(pixels)
    
    return (r_sum // count, g_sum // count, b_sum // count)


class PredictionClient:
    """Client for fetching pollen prediction images."""
    
    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the prediction client."""
        self.hass = hass
    
    @property
    def session(self) -> aiohttp.ClientSession:
        """Get the aiohttp session."""
        return async_get_clientsession(self.hass)
    
    async def async_check_prediction_available(
        self, pollen_slug: str, target_date: date | None = None
    ) -> bool:
        """Check if a prediction image is available for a pollen type.
        
        Args:
            pollen_slug: The pollen type slug (e.g., "cupresaceas")
            target_date: The date to check (defaults to today)
        
        Returns:
            True if the prediction image exists
        """
        if target_date is None:
            # Get today's date in Madrid timezone (or UTC if timezone not available)
            madrid_tz = dt_util.get_time_zone("Europe/Madrid")
            if madrid_tz:
                target_date = dt_util.now(madrid_tz).date()
            else:
                target_date = dt_util.now().date()
        
        date_str = target_date.strftime("%Y%m%d")
        url = PREDICTION_IMAGE_URL.format(date=date_str, pollen_type=pollen_slug)
        
        try:
            async with asyncio.timeout(10):
                async with self.session.head(url, allow_redirects=True) as response:
                    return response.status == 200
        except Exception:
            return False
    
    async def async_get_available_predictions(
        self, target_date: date | None = None
    ) -> list[str]:
        """Get list of pollen types with available predictions.
        
        Args:
            target_date: The date to check (defaults to today)
        
        Returns:
            List of pollen type slugs that have predictions available
        """
        available = []
        
        # Check all known prediction types in parallel
        tasks = [
            self.async_check_prediction_available(slug, target_date)
            for slug in PREDICTION_POLLEN_TYPES.keys()
        ]
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        for slug, result in zip(PREDICTION_POLLEN_TYPES.keys(), results):
            if result is True:
                available.append(slug)
        
        _LOGGER.debug("Available prediction types: %s", available)
        return available
    
    async def async_fetch_prediction(
        self, pollen_slug: str, target_date: date | None = None
    ) -> PredictionData | None:
        """Fetch and parse a prediction image.
        
        Args:
            pollen_slug: The pollen type slug (e.g., "cupresaceas")
            target_date: The date to fetch (defaults to today)
        
        Returns:
            PredictionData with parsed predictions, or None if not available
        """
        if pollen_slug not in PREDICTION_POLLEN_TYPES:
            _LOGGER.warning("Unknown prediction pollen type: %s", pollen_slug)
            return None
        
        pollen_name = PREDICTION_POLLEN_TYPES[pollen_slug]
        
        if target_date is None:
            # Get today's date in Madrid timezone (or UTC if timezone not available)
            madrid_tz = dt_util.get_time_zone("Europe/Madrid")
            if madrid_tz:
                target_date = dt_util.now(madrid_tz).date()
            else:
                target_date = dt_util.now().date()
        
        date_str = target_date.strftime("%Y%m%d")
        url = PREDICTION_IMAGE_URL.format(date=date_str, pollen_type=pollen_slug)
        
        _LOGGER.debug("Fetching prediction image: %s", url)
        
        try:
            async with asyncio.timeout(REQUEST_TIMEOUT):
                async with self.session.get(
                    url,
                    headers={
                        "Accept": "image/png,image/*",
                        "User-Agent": "Mozilla/5.0 (compatible; HomeAssistant/Palinocam)",
                    },
                    allow_redirects=True,
                ) as response:
                    if response.status == 404:
                        _LOGGER.debug(
                            "Prediction image not available for %s on %s",
                            pollen_slug,
                            target_date,
                        )
                        return None
                    
                    if response.status != 200:
                        _LOGGER.warning(
                            "Failed to fetch prediction image: HTTP %s",
                            response.status,
                        )
                        return None
                    
                    image_data = await response.read()
                    _LOGGER.debug(
                        "Downloaded prediction image: %d bytes",
                        len(image_data),
                    )
        
        except asyncio.TimeoutError:
            _LOGGER.warning("Timeout fetching prediction image")
            return None
        except aiohttp.ClientError as err:
            _LOGGER.warning("Error fetching prediction image: %s", err)
            return None
        
        # Parse the image (run in executor to avoid blocking)
        try:
            return await self.hass.async_add_executor_job(
                _parse_prediction_image,
                image_data,
                pollen_name,
                pollen_slug,
                target_date,
            )
        except PredictionError as err:
            _LOGGER.error("Failed to parse prediction image: %s", err)
            return None
        except Exception as err:
            _LOGGER.exception("Unexpected error parsing prediction image: %s", err)
            return None
    
    async def async_fetch_all_predictions(
        self, target_date: date | None = None
    ) -> dict[str, PredictionData]:
        """Fetch all available prediction images.
        
        Args:
            target_date: The date to fetch (defaults to today)
        
        Returns:
            Dictionary of pollen_slug -> PredictionData
        """
        # First check which predictions are available
        available = await self.async_get_available_predictions(target_date)
        
        if not available:
            _LOGGER.info("No prediction images available for today")
            return {}
        
        # Fetch all available predictions in parallel
        tasks = [
            self.async_fetch_prediction(slug, target_date)
            for slug in available
        ]
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        predictions = {}
        for slug, result in zip(available, results):
            if isinstance(result, PredictionData):
                predictions[slug] = result
            elif isinstance(result, Exception):
                _LOGGER.warning("Error fetching %s prediction: %s", slug, result)
        
        _LOGGER.info(
            "Fetched %d prediction images: %s",
            len(predictions),
            list(predictions.keys()),
        )
        
        return predictions
