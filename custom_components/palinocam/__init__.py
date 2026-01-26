"""The Palinocam integration - Madrid Pollen Network.

This integration provides pollen data from the Red Palinocam
(Palynological Network of the Community of Madrid).

Data source: https://datos.comunidad.madrid
License: Creative Commons Attribution (CC-BY)
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady

from .const import CONF_STATION, DOMAIN, PLATFORMS, PREDICTION_STATION_ORDER
from .coordinator import PalinocamDataUpdateCoordinator
from .prediction_coordinator import PredictionCoordinator

if TYPE_CHECKING:
    from typing import TypeAlias

    PalinocamConfigEntry: TypeAlias = ConfigEntry[dict[str, Any]]
else:
    PalinocamConfigEntry = ConfigEntry

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass: HomeAssistant, entry: PalinocamConfigEntry) -> bool:
    """Set up Palinocam from a config entry."""
    _LOGGER.debug("Setting up Palinocam integration for entry: %s", entry.entry_id)

    station_code = entry.data.get(CONF_STATION)

    # Create the main data coordinator for measurements
    coordinator = PalinocamDataUpdateCoordinator(hass, entry)

    # Fetch initial measurement data
    try:
        await coordinator.async_config_entry_first_refresh()
    except Exception as err:
        _LOGGER.error("Error fetching initial Palinocam data: %s", err)
        raise ConfigEntryNotReady(f"Error fetching pollen data: {err}") from err

    # Create prediction coordinator if station has prediction data
    prediction_coordinator: PredictionCoordinator | None = None
    if station_code in PREDICTION_STATION_ORDER:
        _LOGGER.debug(
            "Station %s has prediction data available, setting up prediction coordinator",
            station_code,
        )
        prediction_coordinator = PredictionCoordinator(hass, entry)
        
        # Fetch initial prediction data (don't fail if this doesn't work)
        try:
            await prediction_coordinator.async_config_entry_first_refresh()
        except Exception as err:
            _LOGGER.warning(
                "Error fetching initial prediction data (will retry later): %s",
                err,
            )
            # Don't raise - predictions are optional
    else:
        _LOGGER.info(
            "Station %s does not have prediction images available. "
            "Predictions are only available for: %s",
            station_code,
            PREDICTION_STATION_ORDER,
        )

    # Store coordinators in runtime data as dict
    entry.runtime_data = {
        "coordinator": coordinator,
        "prediction_coordinator": prediction_coordinator,
    }

    # Forward setup to platforms
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    # Register update listener for options changes
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))

    _LOGGER.info(
        "Palinocam integration set up successfully for station: %s%s",
        entry.data.get("station_name", station_code),
        " (with predictions)" if prediction_coordinator else "",
    )

    return True


async def async_unload_entry(hass: HomeAssistant, entry: PalinocamConfigEntry) -> bool:
    """Unload a Palinocam config entry."""
    _LOGGER.debug("Unloading Palinocam integration for entry: %s", entry.entry_id)

    # Unload platforms
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    
    # Clean up runtime data
    if unload_ok:
        entry.runtime_data = None
    
    return unload_ok


async def _async_update_listener(
    hass: HomeAssistant, entry: PalinocamConfigEntry
) -> None:
    """Handle options update.

    When options are updated (e.g., pollen types selection changes),
    reload the entry to apply changes.
    """
    _LOGGER.debug("Options updated for Palinocam entry: %s", entry.entry_id)
    await hass.config_entries.async_reload(entry.entry_id)
