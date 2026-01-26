"""Data update coordinator for Palinocam integration.

Handles data freshness and stale data scenarios:
- Palinocam only updates Monday-Friday
- Some periods of the year have no updates (off-season)
- Sensors continue showing last known values with staleness indicators
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import (
    PalinocamApiClient,
    PalinocamApiError,
    PalinocamConnectionError,
    StationData,
)
from .const import CONF_STATION, DOMAIN, UPDATE_INTERVAL_HOURS

_LOGGER = logging.getLogger(__name__)

# Data is considered stale after 3 days (covers weekends)
STALE_THRESHOLD_DAYS = 3

# Data is considered very stale (off-season) after 14 days
VERY_STALE_THRESHOLD_DAYS = 14


class PalinocamDataUpdateCoordinator(DataUpdateCoordinator[StationData | None]):
    """Coordinator to manage fetching Palinocam data.
    
    Handles scenarios where data may not be updated:
    - Weekends (no updates Saturday/Sunday)
    - Off-season periods (reduced or no updates)
    - API connectivity issues
    
    The coordinator preserves the last known data and tracks staleness.
    """

    config_entry: ConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        config_entry: ConfigEntry,
    ) -> None:
        """Initialize the coordinator."""
        self.api = PalinocamApiClient(hass)
        self.station_code = config_entry.data.get(CONF_STATION)
        
        # Track data freshness
        self._last_successful_fetch: datetime | None = None
        self._last_api_contact: datetime | None = None  # When we last reached the API successfully
        self._last_api_error: str | None = None
        self._consecutive_failures: int = 0

        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{self.station_code}",
            config_entry=config_entry,
            update_interval=timedelta(hours=UPDATE_INTERVAL_HOURS),
        )

    @property
    def last_reading_date(self) -> datetime | None:
        """Get the date of the last pollen reading."""
        if self.data is None:
            return None
        return self.data.last_reading_date

    @property
    def data_age_days(self) -> float | None:
        """Get the age of the data in days."""
        if self.last_reading_date is None:
            return None
        
        # current time (aware)
        now = dt_util.now()
        
        # Ensure last_reading_date is aware for comparison
        last_reading = self.last_reading_date
        if last_reading.tzinfo is None:
            # Fallback for old cached data if it exists
            # We assume it's in the system local timezone or Madrid time
            madrid_tz = dt_util.get_time_zone("Europe/Madrid")
            last_reading = last_reading.replace(tzinfo=madrid_tz)

        delta = now - last_reading
        return delta.total_seconds() / 86400  # Convert to days

    @property
    def is_data_stale(self) -> bool:
        """Check if data is stale (older than threshold)."""
        age = self.data_age_days
        if age is None:
            return True
        return age > STALE_THRESHOLD_DAYS

    @property
    def is_data_very_stale(self) -> bool:
        """Check if data is very stale (off-season or major issue)."""
        age = self.data_age_days
        if age is None:
            return True
        return age > VERY_STALE_THRESHOLD_DAYS

    @property
    def data_freshness_status(self) -> str:
        """Get a human-readable freshness status."""
        age = self.data_age_days
        if age is None:
            return "unknown"
        if age <= 1:
            return "fresh"
        if age <= STALE_THRESHOLD_DAYS:
            return "recent"
        if age <= VERY_STALE_THRESHOLD_DAYS:
            return "stale"
        return "very_stale"

    async def _async_update_data(self) -> StationData | None:
        """Fetch data from the API.

        This method handles various scenarios:
        1. Fresh data available -> return new data
        2. No new data but have cached data -> return cached data (weekends/off-season)
        3. API error but have cached data -> return cached data
        4. No data at all -> raise UpdateFailed

        Returns:
            StationData for the configured station, or cached data if fresh data unavailable.
        """
        _LOGGER.debug("Updating Palinocam data for station %s", self.station_code)

        try:
            data = await self.api.async_get_station_data(self.station_code)

            # We successfully contacted the API (even if no data for our station)
            self._last_api_contact = dt_util.now()

            if data is None:
                _LOGGER.warning(
                    "Station %s not found in API response. This could mean the station "
                    "code is incorrect or the station is temporarily unavailable.",
                    self.station_code,
                )
                # Return previous data if available
                if self.data is not None:
                    _LOGGER.info(
                        "Using cached data from %s for station %s",
                        self.data.last_reading_date,
                        self.station_code,
                    )
                    return self.data
                # No cached data either
                self._last_api_error = f"Station {self.station_code} not found in API"
                self._consecutive_failures += 1
                raise UpdateFailed(f"No data available for station {self.station_code}")

            # Success - we have new data
            self._last_successful_fetch = dt_util.now()
            self._last_api_error = None
            self._consecutive_failures = 0

            _LOGGER.debug(
                "Successfully fetched %d pollen readings for %s (last update: %s)",
                len(data.readings),
                data.name,
                data.last_reading_date,
            )

            # Check if the data is actually new
            if self.data is not None and self.data.last_reading_date == data.last_reading_date:
                _LOGGER.debug("Data unchanged since last fetch")

            return data

        except PalinocamConnectionError as err:
            self._last_api_error = str(err)
            self._consecutive_failures += 1
            
            # If we have cached data, use it instead of failing
            if self.data is not None:
                _LOGGER.warning(
                    "Connection error, using cached data from %s: %s",
                    self.data.last_reading_date,
                    err,
                )
                return self.data
            
            raise UpdateFailed(f"Error connecting to Palinocam API: {err}") from err
            
        except PalinocamApiError as err:
            self._last_api_error = str(err)
            self._consecutive_failures += 1
            
            # If we have cached data, use it instead of failing
            if self.data is not None:
                _LOGGER.warning(
                    "API error, using cached data from %s: %s",
                    self.data.last_reading_date,
                    err,
                )
                return self.data
            
            raise UpdateFailed(f"Error fetching Palinocam data: {err}") from err
            
        except Exception as err:
            _LOGGER.exception("Unexpected error updating Palinocam data")
            self._last_api_error = str(err)
            self._consecutive_failures += 1
            
            # If we have cached data, use it instead of failing
            if self.data is not None:
                _LOGGER.warning(
                    "Unexpected error, using cached data from %s: %s",
                    self.data.last_reading_date,
                    err,
                )
                return self.data
            
            raise UpdateFailed(f"Unexpected error: {err}") from err

    def get_reading(self, pollen_type: str) -> dict[str, Any] | None:
        """Get the latest reading for a specific pollen type.

        Args:
            pollen_type: The pollen type (Spanish name)

        Returns:
            Dictionary with reading data, or None if not available
        """
        if self.data is None:
            return None

        reading = self.data.readings.get(pollen_type)
        if reading is None:
            return None

        return {
            "pollen_type": reading.pollen_type,
            "grains_per_m3": reading.grains_per_m3,
            "date": reading.date,
            "station_code": reading.station_code,
        }

    def get_all_readings(self) -> dict[str, dict[str, Any]]:
        """Get all readings as a dictionary.

        Returns:
            Dictionary of pollen_type -> reading data
        """
        if self.data is None:
            return {}

        return {
            pollen_type: {
                "grains_per_m3": reading.grains_per_m3,
                "date": reading.date,
            }
            for pollen_type, reading in self.data.readings.items()
        }

    def get_freshness_attributes(self) -> dict[str, Any]:
        """Get attributes related to data freshness.
        
        Returns:
            Dictionary with freshness-related attributes for sensors.
        """
        return {
            "data_freshness": self.data_freshness_status,
            "data_age_days": round(self.data_age_days, 1) if self.data_age_days else None,
            "is_stale": self.is_data_stale,
            "is_weekend_or_offseason": self.is_data_stale and not self.is_data_very_stale,
            "last_reading_date": (
                self.last_reading_date.isoformat() if self.last_reading_date else None
            ),
            "last_successful_fetch": (
                self._last_successful_fetch.isoformat()
                if self._last_successful_fetch
                else None
            ),
            "last_api_contact": (
                self._last_api_contact.isoformat()
                if self._last_api_contact
                else None
            ),
            "last_api_error": self._last_api_error,
            "consecutive_failures": self._consecutive_failures,
        }
