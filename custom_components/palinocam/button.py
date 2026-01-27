"""Button platform for Palinocam integration."""

from __future__ import annotations

import logging

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import ATTRIBUTION, CONF_STATION, CONF_STATION_NAME, DOMAIN
from .coordinator import PalinocamDataUpdateCoordinator
from .prediction_coordinator import PredictionCoordinator

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Palinocam button from a config entry."""
    data = entry.runtime_data
    coordinator: PalinocamDataUpdateCoordinator = data["coordinator"]
    prediction_coordinator: PredictionCoordinator | None = data.get("prediction_coordinator")
    station_code = entry.data.get(CONF_STATION)
    station_name = entry.data.get(CONF_STATION_NAME, station_code)

    async_add_entities(
        [
            PalinocamUpdateButton(
                coordinator=coordinator,
                prediction_coordinator=prediction_coordinator,
                station_code=station_code,
                station_name=station_name,
            )
        ]
    )


class PalinocamUpdateButton(
    CoordinatorEntity[PalinocamDataUpdateCoordinator], ButtonEntity
):
    """Button to manually update Palinocam data."""

    _attr_has_entity_name = True
    _attr_attribution = ATTRIBUTION

    def __init__(
        self,
        coordinator: PalinocamDataUpdateCoordinator,
        prediction_coordinator: PredictionCoordinator | None,
        station_code: str,
        station_name: str,
    ) -> None:
        """Initialize the button."""
        super().__init__(coordinator)
        self._prediction_coordinator = prediction_coordinator
        self._station_code = station_code
        self._station_name = station_name
        
        # Entity attributes
        self._attr_name = "Update Data"
        self._attr_unique_id = f"{DOMAIN}_{station_code}_update_button"
        self._attr_icon = "mdi:refresh"
        self._attr_translation_key = "update_button"
        
        # Device info
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, station_code)},
            name=f"Palinocam {station_name}",
            manufacturer="Red Palinocam",
            model="Estación Aerobiológica",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url="https://www.comunidad.madrid/servicios/salud/polen",
        )

    async def async_press(self) -> None:
        """Press the button to refresh all data."""
        _LOGGER.debug("Update button pressed, refreshing all data")
        
        # Refresh main measurement data
        await self.coordinator.async_request_refresh()
        
        # Also refresh prediction data if available
        if self._prediction_coordinator:
            await self._prediction_coordinator.async_request_refresh()
