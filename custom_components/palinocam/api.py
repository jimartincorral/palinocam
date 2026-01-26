"""API client for Palinocam - Madrid Pollen Network.

Fetches pollen data from the Madrid Open Data Portal.
Data source: https://datos.comunidad.madrid
License: Creative Commons Attribution (CC-BY)
"""

from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Any

import aiohttp
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util

from .const import API_MEASUREMENTS_URL, API_STATIONS_URL

_LOGGER = logging.getLogger(__name__)

# Request timeout in seconds
REQUEST_TIMEOUT = 60


class PalinocamApiError(Exception):
    """Base exception for Palinocam API errors."""


class PalinocamConnectionError(PalinocamApiError):
    """Connection error to the API."""


class PalinocamDataError(PalinocamApiError):
    """Error in the data returned by the API."""


@dataclass
class PollenReading:
    """A single pollen reading from a station."""

    station_code: str
    date: datetime
    pollen_type: str
    grains_per_m3: int


@dataclass
class StationData:
    """Aggregated data for a station."""

    code: str
    name: str
    readings: dict[str, PollenReading]  # pollen_type -> latest reading
    last_reading_date: datetime | None


class PalinocamApiClient:
    """API client for the Palinocam pollen network."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the API client."""
        self.hass = hass
        self._session: aiohttp.ClientSession | None = None

    @property
    def session(self) -> aiohttp.ClientSession:
        """Get the aiohttp session."""
        return async_get_clientsession(self.hass)

    async def _fetch_json(self, url: str) -> dict[str, Any]:
        """Fetch JSON data from a URL."""
        _LOGGER.debug("Fetching data from: %s", url)

        try:
            async with asyncio.timeout(REQUEST_TIMEOUT):
                async with self.session.get(
                    url,
                    headers={
                        "Accept": "application/json, text/plain, */*",
                        "User-Agent": "Mozilla/5.0 (compatible; HomeAssistant/Palinocam)",
                    },
                    allow_redirects=True,
                ) as response:
                    _LOGGER.debug(
                        "Response status: %s, content-type: %s, url: %s",
                        response.status,
                        response.content_type,
                        response.url,
                    )

                    # Read raw text first to avoid content-type issues
                    text = await response.text()
                    
                    if response.status != 200:
                        _LOGGER.error(
                            "API returned status %s: %s", response.status, text[:500]
                        )
                        raise PalinocamApiError(
                            f"API returned HTTP {response.status}"
                        )

                    # Check for HTML error page (redirect issue)
                    if text.strip().startswith("<!") or text.strip().startswith("<html"):
                        _LOGGER.error(
                            "API returned HTML instead of JSON (possible redirect): %s",
                            text[:300],
                        )
                        raise PalinocamDataError(
                            "API returned HTML instead of JSON"
                        )

                    # Parse JSON manually to avoid content-type issues
                    try:
                        data = json.loads(text)
                        _LOGGER.debug("Successfully parsed JSON response (%d bytes)", len(text))
                        return data
                    except json.JSONDecodeError as json_err:
                        _LOGGER.error(
                            "Failed to parse JSON: %s, response start: %s",
                            json_err,
                            text[:300],
                        )
                        raise PalinocamDataError(
                            f"Failed to parse JSON response: {json_err}"
                        ) from json_err

        except asyncio.TimeoutError as err:
            _LOGGER.error("Timeout connecting to API after %ss", REQUEST_TIMEOUT)
            raise PalinocamConnectionError(
                f"Timeout connecting to Palinocam API"
            ) from err
        except aiohttp.ClientSSLError as err:
            _LOGGER.error("SSL error connecting to API: %s", err)
            raise PalinocamConnectionError(
                f"SSL error connecting to Palinocam API: {err}"
            ) from err
        except aiohttp.ClientResponseError as err:
            _LOGGER.error("HTTP error from API: %s %s", err.status, err.message)
            raise PalinocamApiError(
                f"API returned HTTP {err.status}: {err.message}"
            ) from err
        except aiohttp.ClientError as err:
            _LOGGER.error("Connection error to API: %s", err)
            raise PalinocamConnectionError(
                f"Error connecting to Palinocam API: {err}"
            ) from err
        except (PalinocamApiError, PalinocamConnectionError, PalinocamDataError):
            raise
        except Exception as err:
            _LOGGER.exception("Unexpected error fetching from API: %s", err)
            raise PalinocamConnectionError(
                f"Unexpected error: {err}"
            ) from err

    async def async_get_stations(self) -> dict[str, dict[str, Any]]:
        """Fetch station information from the API.

        Returns:
            Dictionary of station_code -> station_info
        """
        _LOGGER.debug("Fetching Palinocam stations")

        try:
            data = await self._fetch_json(API_STATIONS_URL)
        except (PalinocamApiError, PalinocamConnectionError, PalinocamDataError):
            raise
        except Exception as err:
            raise PalinocamApiError(f"Unexpected error fetching stations: {err}") from err

        if not isinstance(data, dict) or "data" not in data:
            _LOGGER.error("Invalid stations data format: %s", type(data))
            raise PalinocamDataError("Invalid stations data format")

        stations = {}
        for station in data.get("data", []):
            code = station.get("codigo")
            if not code:
                continue

            stations[code] = {
                "name": station.get("nombre", code),
                "lat": station.get("lat_epsg4258"),
                "lon": station.get("long_epsg4258"),
                # Note: "direccion_localidad " has a trailing space in the API response
                "location": station.get("direccion_localidad ", "").strip(),
                "address": station.get("direccion_ubicacion", ""),
                "altitude": station.get("altitud"),
                "pollen_types": station.get("tipos_de_polen_registrados", ""),
            }

        _LOGGER.debug("Found %d stations", len(stations))
        return stations

    async def async_get_measurements(
        self, station_code: str | None = None
    ) -> dict[str, StationData]:
        """Fetch pollen measurements from the API.

        Args:
            station_code: Optional station code to filter results

        Returns:
            Dictionary of station_code -> StationData with latest readings
        """
        _LOGGER.debug(
            "Fetching Palinocam measurements%s",
            f" for station {station_code}" if station_code else "",
        )

        try:
            data = await self._fetch_json(API_MEASUREMENTS_URL)
        except (PalinocamApiError, PalinocamConnectionError, PalinocamDataError):
            raise
        except Exception as err:
            raise PalinocamApiError(
                f"Unexpected error fetching measurements: {err}"
            ) from err

        if not isinstance(data, dict) or "data" not in data:
            _LOGGER.error("Invalid measurements data format: %s", type(data))
            raise PalinocamDataError("Invalid measurements data format")

        # Group readings by station, keeping only the latest for each pollen type
        stations: dict[str, dict[str, PollenReading]] = {}
        latest_dates: dict[str, datetime] = {}

        for reading in data.get("data", []):
            code = reading.get("captador")
            if not code:
                continue

            # Filter by station if specified
            if station_code and code != station_code:
                continue

            # Parse date - handle format "YYYY-MM-DD HH:MM:SS.S" from API
            date_str = reading.get("fecha_lectura", "")
            if not date_str:
                _LOGGER.debug("Skipping reading with empty date for station %s", code)
                continue

            try:
                # Remove milliseconds (.0) if present
                date_str_clean = date_str.split(".")[0] if "." in date_str else date_str
                date = datetime.strptime(date_str_clean, "%Y-%m-%d %H:%M:%S")
                # Add Madrid timezone info (data is from Community of Madrid)
                madrid_tz = dt_util.get_time_zone("Europe/Madrid")
                date = date.replace(tzinfo=madrid_tz)
            except (ValueError, AttributeError) as err:
                _LOGGER.warning(
                    "Failed to parse date '%s' for station %s: %s",
                    date_str,
                    code,
                    err,
                )
                continue

            pollen_type = reading.get("tipo_polinico", "")
            if not pollen_type:
                _LOGGER.debug("Skipping reading with empty pollen type for station %s", code)
                continue

            # Parse grains value
            grains_raw = reading.get("granos_de_polen_x_metro_cubico", 0)
            try:
                grains = int(grains_raw)
            except (ValueError, TypeError) as err:
                _LOGGER.debug(
                    "Failed to parse grains value '%s' for %s/%s, defaulting to 0: %s",
                    grains_raw,
                    code,
                    pollen_type,
                    err,
                )
                grains = 0

            # Initialize station if not exists
            if code not in stations:
                stations[code] = {}
                latest_dates[code] = date

            # Keep only the latest reading for each pollen type
            if pollen_type not in stations[code] or date > stations[code][pollen_type].date:
                stations[code][pollen_type] = PollenReading(
                    station_code=code,
                    date=date,
                    pollen_type=pollen_type,
                    grains_per_m3=grains,
                )

            # Track latest date for station
            if date > latest_dates[code]:
                latest_dates[code] = date

        # Convert to StationData objects
        result = {}
        for code, readings in stations.items():
            # Get station name from const or use code
            from .const import STATIONS

            station_info = STATIONS.get(code, {})
            name = station_info.get("name", code)

            result[code] = StationData(
                code=code,
                name=name,
                readings=readings,
                last_reading_date=latest_dates.get(code),
            )

        _LOGGER.debug(
            "Fetched measurements for %d stations, %d total readings",
            len(result),
            sum(len(s.readings) for s in result.values()),
        )

        # Log which stations were found (helps debug missing stations)
        if station_code and station_code not in result:
            _LOGGER.warning(
                "Station %s not found in API response. Available stations: %s",
                station_code,
                list(stations.keys()) if stations else "none",
            )

        return result

    async def async_get_station_data(self, station_code: str) -> StationData | None:
        """Fetch data for a specific station.

        Args:
            station_code: The station code (e.g., "FACF")

        Returns:
            StationData for the station, or None if not found
        """
        data = await self.async_get_measurements(station_code)
        return data.get(station_code)
