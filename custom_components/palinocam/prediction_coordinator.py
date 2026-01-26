"""Data update coordinator for Palinocam predictions.

Handles fetching and caching daily prediction images.
"""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import (
    CONF_STATION,
    DOMAIN,
    PREDICTION_UPDATE_INTERVAL_HOURS,
    PREDICTION_STATION_ORDER,
)
from .prediction import PredictionClient, PredictionData, StationPrediction

_LOGGER = logging.getLogger(__name__)


class PredictionCoordinator(DataUpdateCoordinator[dict[str, PredictionData]]):
    """Coordinator to manage fetching Palinocam prediction data.
    
    Fetches daily prediction images and extracts prediction levels
    for all available pollen types.
    """

    config_entry: ConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        config_entry: ConfigEntry,
    ) -> None:
        """Initialize the prediction coordinator."""
        self.client = PredictionClient(hass)
        self.station_code = config_entry.data.get(CONF_STATION)
        
        # Track fetch status
        self._last_successful_fetch: Any = None
        self._last_error: str | None = None
        self._available_types: list[str] = []

        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{self.station_code}_prediction",
            config_entry=config_entry,
            update_interval=timedelta(hours=PREDICTION_UPDATE_INTERVAL_HOURS),
        )

    @property
    def station_in_predictions(self) -> bool:
        """Check if the configured station has prediction data available."""
        return self.station_code in PREDICTION_STATION_ORDER

    @property
    def available_pollen_types(self) -> list[str]:
        """Get list of pollen types with available predictions."""
        return self._available_types

    def get_station_prediction(
        self, pollen_slug: str
    ) -> StationPrediction | None:
        """Get prediction data for the configured station and pollen type.
        
        Args:
            pollen_slug: The pollen type slug (e.g., "cupresaceas")
        
        Returns:
            StationPrediction for the station, or None if not available
        """
        if self.data is None:
            return None
        
        prediction_data = self.data.get(pollen_slug)
        if prediction_data is None:
            return None
        
        return prediction_data.stations.get(self.station_code)

    def get_all_station_predictions(self) -> dict[str, StationPrediction]:
        """Get all predictions for the configured station.
        
        Returns:
            Dictionary of pollen_slug -> StationPrediction
        """
        if self.data is None:
            return {}
        
        result = {}
        for pollen_slug, prediction_data in self.data.items():
            station_pred = prediction_data.stations.get(self.station_code)
            if station_pred:
                result[pollen_slug] = station_pred
        
        return result

    async def _async_update_data(self) -> dict[str, PredictionData]:
        """Fetch prediction data from the prediction images.
        
        Returns:
            Dictionary of pollen_slug -> PredictionData
        """
        _LOGGER.debug(
            "Updating Palinocam predictions for station %s",
            self.station_code,
        )

        # Check if station has predictions
        if not self.station_in_predictions:
            _LOGGER.info(
                "Station %s is not included in prediction images. "
                "Predictions are only available for: %s",
                self.station_code,
                PREDICTION_STATION_ORDER,
            )
            # Return empty dict but don't raise error
            return self.data or {}

        try:
            # Fetch all available predictions
            predictions = await self.client.async_fetch_all_predictions()
            
            self._last_successful_fetch = dt_util.now()
            self._last_error = None
            self._available_types = list(predictions.keys())
            
            _LOGGER.debug(
                "Successfully fetched predictions for %d pollen types",
                len(predictions),
            )
            
            # Log what we found for this station
            for pollen_slug, pred_data in predictions.items():
                station_pred = pred_data.stations.get(self.station_code)
                if station_pred:
                    today = station_pred.today.level_name_en if station_pred.today else "N/A"
                    tomorrow = station_pred.tomorrow.level_name_en if station_pred.tomorrow else "N/A"
                    _LOGGER.debug(
                        "Station %s - %s: Today=%s, Tomorrow=%s",
                        self.station_code,
                        pred_data.pollen_type,
                        today,
                        tomorrow,
                    )
            
            return predictions

        except Exception as err:
            self._last_error = str(err)
            _LOGGER.exception("Error fetching predictions: %s", err)
            
            # Return previous data if available
            if self.data is not None:
                _LOGGER.info("Using cached prediction data")
                return self.data
            
            raise UpdateFailed(f"Error fetching predictions: {err}") from err

    def get_freshness_attributes(self) -> dict[str, Any]:
        """Get attributes related to prediction data freshness.
        
        Returns:
            Dictionary with freshness-related attributes for sensors.
        """
        attrs: dict[str, Any] = {
            "station_in_predictions": self.station_in_predictions,
            "available_pollen_types": self._available_types,
            "last_prediction_fetch": (
                self._last_successful_fetch.isoformat()
                if self._last_successful_fetch
                else None
            ),
            "last_prediction_error": self._last_error,
        }
        
        # Add image dates for each pollen type
        if self.data:
            for pollen_slug, pred_data in self.data.items():
                attrs[f"prediction_{pollen_slug}_date"] = pred_data.image_date.isoformat()
        
        return attrs
