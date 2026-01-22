"""The Palinocam integration - Madrid Pollen Network.

This integration provides pollen data from the Red Palinocam
(Palynological Network of the Community of Madrid).

Data source: https://datos.comunidad.madrid
License: Creative Commons Attribution (CC-BY)
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady

from .const import DOMAIN, PLATFORMS
from .coordinator import PalinocamDataUpdateCoordinator

if TYPE_CHECKING:
    from typing import TypeAlias

    PalinocamConfigEntry: TypeAlias = ConfigEntry[PalinocamDataUpdateCoordinator]
else:
    PalinocamConfigEntry = ConfigEntry

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass: HomeAssistant, entry: PalinocamConfigEntry) -> bool:
    """Set up Palinocam from a config entry."""
    _LOGGER.debug("Setting up Palinocam integration for entry: %s", entry.entry_id)

    # Create the data coordinator
    coordinator = PalinocamDataUpdateCoordinator(hass, entry)

    # Fetch initial data
    try:
        await coordinator.async_config_entry_first_refresh()
    except Exception as err:
        _LOGGER.error("Error fetching initial Palinocam data: %s", err)
        raise ConfigEntryNotReady(f"Error fetching pollen data: {err}") from err

    # Store coordinator in runtime data
    entry.runtime_data = coordinator

    # Forward setup to platforms
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    # Register update listener for options changes
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))

    _LOGGER.info(
        "Palinocam integration set up successfully for station: %s",
        entry.data.get("station_name", entry.data.get("station")),
    )

    return True


async def async_unload_entry(hass: HomeAssistant, entry: PalinocamConfigEntry) -> bool:
    """Unload a Palinocam config entry."""
    _LOGGER.debug("Unloading Palinocam integration for entry: %s", entry.entry_id)

    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _async_update_listener(
    hass: HomeAssistant, entry: PalinocamConfigEntry
) -> None:
    """Handle options update.

    When options are updated (e.g., pollen types selection changes),
    reload the entry to apply changes.
    """
    _LOGGER.debug("Options updated for Palinocam entry: %s", entry.entry_id)
    await hass.config_entries.async_reload(entry.entry_id)
