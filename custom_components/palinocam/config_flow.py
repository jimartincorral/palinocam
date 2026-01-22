"""Config flow for Palinocam integration.

Supports two methods of station selection:
1. Select from a dropdown list of stations
2. Enter coordinates to auto-detect the nearest station

Also allows selection of which pollen types to track.
"""

from __future__ import annotations

import logging
import math
from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.config_entries import ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    LocationSelector,
    LocationSelectorConfig,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .api import PalinocamApiClient, PalinocamApiError, PalinocamConnectionError
from .const import (
    CONF_POLLEN_TYPES,
    CONF_STATION,
    CONF_STATION_NAME,
    DEFAULT_POLLEN_TYPES,
    DOMAIN,
    POLLEN_TYPES,
    STATIONS,
)

_LOGGER = logging.getLogger(__name__)

# Madrid center coordinates for map default
MADRID_CENTER = {"latitude": 40.4168, "longitude": -3.7038, "radius": 50000}


def _calculate_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate distance between two points using Haversine formula.

    Returns distance in kilometers.
    """
    R = 6371  # Earth's radius in km

    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    delta_lat = math.radians(lat2 - lat1)
    delta_lon = math.radians(lon2 - lon1)

    a = (
        math.sin(delta_lat / 2) ** 2
        + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(delta_lon / 2) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    return R * c


def _find_nearest_station(lat: float, lon: float) -> tuple[str | None, str | None, float]:
    """Find the nearest station to the given coordinates.

    Returns tuple of (station_code, station_name, distance_km).
    """
    nearest_code: str | None = None
    nearest_name: str | None = None
    nearest_distance = float("inf")

    for code, info in STATIONS.items():
        distance = _calculate_distance(lat, lon, info["lat"], info["lon"])
        if distance < nearest_distance:
            nearest_distance = distance
            nearest_code = code
            nearest_name = info["name"]

    return nearest_code, nearest_name, nearest_distance


class PalinocamConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Palinocam."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize the config flow."""
        self._station_code: str | None = None
        self._station_name: str | None = None
        self._selection_method: str | None = None

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step - choose selection method."""
        errors: dict[str, str] = {}

        if user_input is not None:
            self._selection_method = user_input.get("method")

            if self._selection_method == "list":
                return await self.async_step_select_station()
            elif self._selection_method == "coordinates":
                return await self.async_step_coordinates()

        # Schema for method selection
        data_schema = vol.Schema(
            {
                vol.Required("method", default="list"): SelectSelector(
                    SelectSelectorConfig(
                        options=[
                            {"value": "list", "label": "Select from list"},
                            {"value": "coordinates", "label": "Use coordinates"},
                        ],
                        mode=SelectSelectorMode.LIST,
                    )
                ),
            }
        )

        return self.async_show_form(
            step_id="user",
            data_schema=data_schema,
            errors=errors,
        )

    async def async_step_select_station(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle station selection from dropdown."""
        errors: dict[str, str] = {}

        if user_input is not None:
            station_code = user_input.get(CONF_STATION)
            _LOGGER.info("User selected station: %s", station_code)

            # Check if already configured
            await self.async_set_unique_id(station_code)
            self._abort_if_unique_id_configured()

            # Validate station exists
            if station_code not in STATIONS:
                errors[CONF_STATION] = "invalid_station"
            else:
                self._station_code = station_code
                self._station_name = STATIONS[station_code]["name"]

                # Skip API validation - let the coordinator handle errors
                # This allows setup to proceed even if API is temporarily down
                _LOGGER.info("Skipping API validation, proceeding to pollen selection")
                return await self.async_step_select_pollen()

        # Build station options
        station_options = [
            {"value": code, "label": f"{info['name']} ({info['location']})"}
            for code, info in STATIONS.items()
        ]

        data_schema = vol.Schema(
            {
                vol.Required(CONF_STATION): SelectSelector(
                    SelectSelectorConfig(
                        options=station_options,
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                ),
            }
        )

        return self.async_show_form(
            step_id="select_station",
            data_schema=data_schema,
            errors=errors,
        )

    async def async_step_coordinates(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle station selection by coordinates."""
        errors: dict[str, str] = {}

        # Default to HA location or Madrid center
        default_location = MADRID_CENTER.copy()
        if self.hass.config.latitude and self.hass.config.longitude:
            default_location = {
                "latitude": self.hass.config.latitude,
                "longitude": self.hass.config.longitude,
                "radius": 10000,
            }

        if user_input is not None:
            location = user_input.get("location", {})
            lat = location.get("latitude")
            lon = location.get("longitude")
            _LOGGER.debug("User selected coordinates: lat=%s, lon=%s", lat, lon)

            if lat is None or lon is None:
                errors["location"] = "invalid_location"
            else:
                # Find nearest station
                station_code, station_name, distance = _find_nearest_station(lat, lon)
                _LOGGER.debug(
                    "Nearest station: %s (%s) at %.1f km",
                    station_code,
                    station_name,
                    distance,
                )

                if station_code is None:
                    errors["base"] = "no_station_found"
                else:
                    # Check if already configured
                    await self.async_set_unique_id(station_code)
                    self._abort_if_unique_id_configured()

                    self._station_code = station_code
                    self._station_name = station_name

                    # Skip API validation - let the coordinator handle errors
                    _LOGGER.info("Skipping API validation, proceeding to pollen selection")
                    return await self.async_step_select_pollen()

        data_schema = vol.Schema(
            {
                vol.Required("location", default=default_location): LocationSelector(
                    LocationSelectorConfig(radius=True)
                ),
            }
        )

        return self.async_show_form(
            step_id="coordinates",
            data_schema=data_schema,
            errors=errors,
            description_placeholders={
                "info": "Select a location on the map. The nearest station will be used."
            },
        )

    async def async_step_select_pollen(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle pollen type selection."""
        errors: dict[str, str] = {}

        if user_input is not None:
            pollen_types = user_input.get(CONF_POLLEN_TYPES, [])

            if not pollen_types:
                errors[CONF_POLLEN_TYPES] = "no_pollen_selected"
            else:
                # Create the config entry
                return self.async_create_entry(
                    title=self._station_name or self._station_code,
                    data={
                        CONF_STATION: self._station_code,
                        CONF_STATION_NAME: self._station_name,
                    },
                    options={
                        CONF_POLLEN_TYPES: pollen_types,
                    },
                )

        # Build pollen type options with Spanish and English names
        pollen_options = [
            {"value": es_name, "label": f"{es_name} ({info['en']})"}
            for es_name, info in POLLEN_TYPES.items()
            if info.get("weight", 0) > 0  # Exclude PNI (unidentified)
        ]

        # Sort by allergy weight (most allergenic first)
        pollen_options.sort(
            key=lambda x: -POLLEN_TYPES.get(x["value"], {}).get("weight", 0)
        )

        data_schema = vol.Schema(
            {
                vol.Required(
                    CONF_POLLEN_TYPES, default=DEFAULT_POLLEN_TYPES
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=pollen_options,
                        multiple=True,
                        mode=SelectSelectorMode.LIST,
                    )
                ),
            }
        )

        return self.async_show_form(
            step_id="select_pollen",
            data_schema=data_schema,
            errors=errors,
            description_placeholders={
                "station": self._station_name or self._station_code,
            },
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> OptionsFlow:
        """Get the options flow handler."""
        return PalinocamOptionsFlow(config_entry)


class PalinocamOptionsFlow(OptionsFlow):
    """Handle options flow for Palinocam."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        """Initialize options flow."""
        self.config_entry = config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage the options."""
        errors: dict[str, str] = {}

        if user_input is not None:
            pollen_types = user_input.get(CONF_POLLEN_TYPES, [])

            if not pollen_types:
                errors[CONF_POLLEN_TYPES] = "no_pollen_selected"
            else:
                return self.async_create_entry(
                    title="",
                    data={CONF_POLLEN_TYPES: pollen_types},
                )

        # Get current selection
        current_pollen = self.config_entry.options.get(
            CONF_POLLEN_TYPES, DEFAULT_POLLEN_TYPES
        )

        # Build pollen type options
        pollen_options = [
            {"value": es_name, "label": f"{es_name} ({info['en']})"}
            for es_name, info in POLLEN_TYPES.items()
            if info.get("weight", 0) > 0
        ]

        pollen_options.sort(
            key=lambda x: -POLLEN_TYPES.get(x["value"], {}).get("weight", 0)
        )

        data_schema = vol.Schema(
            {
                vol.Required(CONF_POLLEN_TYPES, default=current_pollen): SelectSelector(
                    SelectSelectorConfig(
                        options=pollen_options,
                        multiple=True,
                        mode=SelectSelectorMode.LIST,
                    )
                ),
            }
        )

        return self.async_show_form(
            step_id="init",
            data_schema=data_schema,
            errors=errors,
        )
