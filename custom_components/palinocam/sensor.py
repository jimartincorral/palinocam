"""Sensor platform for Palinocam integration.

Creates sensors for:
- Individual pollen types (user-selected)
- Combined allergy risk score
- Daily predictions (today and tomorrow)

Handles data freshness:
- Shows last known values during weekends/off-season
- Includes freshness indicators in attributes
- Sensors remain available even with stale data
"""

from __future__ import annotations

import logging
import re
import unicodedata
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    ATTRIBUTION,
    CONF_POLLEN_TYPES,
    CONF_STATION,
    CONF_STATION_NAME,
    DEFAULT_POLLEN_TYPES,
    DOMAIN,
    POLLEN_TYPES,
    PREDICTION_POLLEN_TYPES,
    PREDICTION_STATION_ORDER,
    STATIONS,
    get_level_name,
    get_pollen_level,
)
from .coordinator import PalinocamDataUpdateCoordinator
from .prediction_coordinator import PredictionCoordinator

_LOGGER = logging.getLogger(__name__)


def _slugify(text: str) -> str:
    """Create a slug from text for entity IDs."""
    # Normalize unicode characters
    text = unicodedata.normalize("NFKD", text)
    text = text.encode("ascii", "ignore").decode("ascii")
    # Replace spaces and special chars with underscore
    text = re.sub(r"[^\w\s-]", "", text.lower())
    text = re.sub(r"[-\s]+", "_", text)
    return text.strip("_")


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Palinocam sensors from a config entry."""
    # Get coordinators from runtime_data
    data = entry.runtime_data
    coordinator: PalinocamDataUpdateCoordinator = data["coordinator"]
    prediction_coordinator: PredictionCoordinator | None = data.get(
        "prediction_coordinator"
    )

    station_code = entry.data.get(CONF_STATION)
    station_name = entry.data.get(CONF_STATION_NAME, station_code)
    selected_pollen = entry.options.get(CONF_POLLEN_TYPES, DEFAULT_POLLEN_TYPES)

    _LOGGER.debug(
        "Setting up %d pollen sensors for station %s",
        len(selected_pollen),
        station_name,
    )

    entities: list[SensorEntity] = []

    # Create pollen sensors for selected types
    for pollen_type in selected_pollen:
        if pollen_type in POLLEN_TYPES:
            entities.append(
                PalinocamPollenSensor(
                    coordinator=coordinator,
                    station_code=station_code,
                    station_name=station_name,
                    pollen_type=pollen_type,
                )
            )

    # Create allergy risk sensor
    entities.append(
        PalinocamAllergyRiskSensor(
            coordinator=coordinator,
            station_code=station_code,
            station_name=station_name,
            selected_pollen=selected_pollen,
        )
    )

    # Create last update sensor
    entities.append(
        PalinocamLastUpdateSensor(
            coordinator=coordinator,
            station_code=station_code,
            station_name=station_name,
        )
    )

    # Create prediction sensors if available for this station
    if prediction_coordinator and station_code in PREDICTION_STATION_ORDER:
        _LOGGER.debug(
            "Setting up prediction sensors for station %s",
            station_name,
        )

        # Create a prediction sensor for each available pollen type
        for pollen_slug, pollen_name in PREDICTION_POLLEN_TYPES.items():
            entities.append(
                PalinocamPredictionSensor(
                    coordinator=prediction_coordinator,
                    station_code=station_code,
                    station_name=station_name,
                    pollen_slug=pollen_slug,
                    pollen_name=pollen_name,
                )
            )
    else:
        _LOGGER.debug(
            "Prediction sensors not available for station %s (not in prediction list)",
            station_code,
        )

    async_add_entities(entities)


class PalinocamBaseSensor(
    CoordinatorEntity[PalinocamDataUpdateCoordinator], SensorEntity
):
    """Base class for Palinocam sensors."""

    _attr_has_entity_name = True
    _attr_attribution = ATTRIBUTION

    def __init__(
        self,
        coordinator: PalinocamDataUpdateCoordinator,
        station_code: str,
        station_name: str,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self._station_code = station_code
        self._station_name = station_name

        # Device info groups sensors under one device per station
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, station_code)},
            name=f"Palinocam {station_name}",
            manufacturer="Red Palinocam",
            model="Estación Aerobiológica",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url="https://www.comunidad.madrid/servicios/salud/polen",
        )

    @property
    def available(self) -> bool:
        """Return True if entity is available.

        We keep sensors available even with stale data, since Palinocam
        only updates Monday-Friday and has off-season periods.
        """
        # Available if coordinator has ever fetched data successfully
        return self.coordinator.data is not None or self.coordinator.last_update_success


class PalinocamPollenSensor(PalinocamBaseSensor):
    """Sensor for a specific pollen type."""

    def __init__(
        self,
        coordinator: PalinocamDataUpdateCoordinator,
        station_code: str,
        station_name: str,
        pollen_type: str,
    ) -> None:
        """Initialize the pollen sensor."""
        super().__init__(coordinator, station_code, station_name)

        self._pollen_type = pollen_type
        pollen_info = POLLEN_TYPES.get(pollen_type, {})

        # Entity attributes
        self._attr_name = pollen_type
        self._attr_unique_id = f"{DOMAIN}_{station_code}_{_slugify(pollen_type)}"
        self._attr_icon = pollen_info.get("icon", "mdi:flower-pollen")
        self._attr_translation_key = "pollen"

    @property
    def native_value(self) -> str | None:
        """Return the current pollen level as text."""
        reading = self._get_reading()
        if reading is None:
            return None

        grains = reading.get("grains_per_m3", 0)
        level = get_pollen_level(self._pollen_type, grains)
        return get_level_name(level, "en")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return additional state attributes."""
        reading = self._get_reading()
        pollen_info = POLLEN_TYPES.get(self._pollen_type, {})

        # Get freshness info from coordinator
        freshness = self.coordinator.get_freshness_attributes()

        base_attrs = {
            "pollen_type_es": self._pollen_type,
            "pollen_type_en": pollen_info.get("en", self._pollen_type),
            "station": self._station_name,
            "station_code": self._station_code,
            # Include freshness information
            "data_freshness": freshness.get("data_freshness"),
            "data_age_days": freshness.get("data_age_days"),
            "is_stale": freshness.get("is_stale"),
        }

        if reading is None:
            return base_attrs

        grains = reading.get("grains_per_m3", 0)
        level = get_pollen_level(self._pollen_type, grains)
        reading_date = reading.get("date")

        return {
            **base_attrs,
            "grains_per_m3": grains,
            "numeric_state": level,
            "level_name_es": get_level_name(level, "es"),
            "level_name_en": get_level_name(level, "en"),
            "allergy_weight": pollen_info.get("weight", 1),
            "last_reading": reading_date.isoformat() if reading_date else None,
            "thresholds": pollen_info.get("thresholds"),
        }

    def _get_reading(self) -> dict[str, Any] | None:
        """Get the current reading for this pollen type."""
        if self.coordinator.data is None:
            return None

        reading = self.coordinator.data.readings.get(self._pollen_type)
        if reading is None:
            return None

        return {
            "grains_per_m3": reading.grains_per_m3,
            "date": reading.date,
        }


class PalinocamAllergyRiskSensor(PalinocamBaseSensor):
    """Sensor for combined allergy risk."""

    def __init__(
        self,
        coordinator: PalinocamDataUpdateCoordinator,
        station_code: str,
        station_name: str,
        selected_pollen: list[str],
    ) -> None:
        """Initialize the allergy risk sensor."""
        super().__init__(coordinator, station_code, station_name)

        self._selected_pollen = selected_pollen

        # Entity attributes
        self._attr_name = "Allergy Risk"
        self._attr_unique_id = f"{DOMAIN}_{station_code}_allergy_risk"
        self._attr_icon = "mdi:alert-circle"
        self._attr_translation_key = "allergy_risk"

    @property
    def native_value(self) -> str | None:
        """Return the combined allergy risk level."""
        risk_level = self._calculate_risk()
        if risk_level is None:
            return None
        return get_level_name(risk_level, "en")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return additional state attributes."""
        # Get freshness info from coordinator
        freshness = self.coordinator.get_freshness_attributes()

        base_attrs = {
            "station": self._station_name,
            "station_code": self._station_code,
            "tracked_pollen_count": len(self._selected_pollen),
            # Include freshness information
            "data_freshness": freshness.get("data_freshness"),
            "data_age_days": freshness.get("data_age_days"),
            "is_stale": freshness.get("is_stale"),
            "last_reading_date": freshness.get("last_reading_date"),
        }

        if self.coordinator.data is None:
            return base_attrs

        risk_level = self._calculate_risk()
        breakdown = self._get_breakdown()
        top_contributors = sorted(
            [b for b in breakdown if b["level"] > 0],
            key=lambda x: (-x["level"], -x["grains_per_m3"]),
        )[:5]

        return {
            **base_attrs,
            "numeric_state": risk_level,
            "level_name_es": get_level_name(risk_level or 0, "es"),
            "level_name_en": get_level_name(risk_level or 0, "en"),
            "top_contributors": top_contributors,
            "breakdown": breakdown,
        }

    def _calculate_risk(self) -> int | None:
        """Calculate the combined allergy risk level.

        Uses weighted average of individual pollen levels,
        with higher weights for more allergenic pollens.
        """
        if self.coordinator.data is None:
            return None

        total_weight = 0
        weighted_sum = 0

        for pollen_type in self._selected_pollen:
            reading = self.coordinator.data.readings.get(pollen_type)
            if reading is None:
                continue

            pollen_info = POLLEN_TYPES.get(pollen_type, {})
            weight = pollen_info.get("weight", 1)

            if weight == 0:  # Skip unidentified pollen
                continue

            level = get_pollen_level(pollen_type, reading.grains_per_m3)
            weighted_sum += level * weight
            total_weight += weight

        if total_weight == 0:
            return 0

        # Calculate weighted average and round to nearest level
        avg = weighted_sum / total_weight
        return round(avg)

    def _get_breakdown(self) -> list[dict[str, Any]]:
        """Get breakdown of all tracked pollen types."""
        if self.coordinator.data is None:
            return []

        breakdown = []
        for pollen_type in self._selected_pollen:
            reading = self.coordinator.data.readings.get(pollen_type)
            pollen_info = POLLEN_TYPES.get(pollen_type, {})

            if reading is None:
                breakdown.append(
                    {
                        "pollen_type_es": pollen_type,
                        "pollen_type_en": pollen_info.get("en", pollen_type),
                        "grains_per_m3": 0,
                        "level": 0,
                        "level_name": get_level_name(0, "en"),
                    }
                )
            else:
                level = get_pollen_level(pollen_type, reading.grains_per_m3)
                breakdown.append(
                    {
                        "pollen_type_es": pollen_type,
                        "pollen_type_en": pollen_info.get("en", pollen_type),
                        "grains_per_m3": reading.grains_per_m3,
                        "level": level,
                        "level_name": get_level_name(level, "en"),
                    }
                )

        return breakdown


class PalinocamLastUpdateSensor(PalinocamBaseSensor):
    """Sensor for the last update timestamp."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(
        self,
        coordinator: PalinocamDataUpdateCoordinator,
        station_code: str,
        station_name: str,
    ) -> None:
        """Initialize the last update sensor."""
        super().__init__(coordinator, station_code, station_name)

        # Entity attributes
        self._attr_name = "Last Update"
        self._attr_unique_id = f"{DOMAIN}_{station_code}_last_update"
        self._attr_icon = "mdi:clock-outline"
        self._attr_translation_key = "last_update"

    @property
    def native_value(self) -> datetime | None:
        """Return the last update timestamp."""
        return self.coordinator.last_reading_date


class PalinocamPredictionSensor(CoordinatorEntity[PredictionCoordinator], SensorEntity):
    """Sensor for pollen predictions (today and tomorrow).

    Shows the predicted level for a specific pollen type based on
    daily prediction images from the Madrid Health Department.
    """

    _attr_has_entity_name = True
    _attr_attribution = ATTRIBUTION

    def __init__(
        self,
        coordinator: PredictionCoordinator,
        station_code: str,
        station_name: str,
        pollen_slug: str,
        pollen_name: str,
    ) -> None:
        """Initialize the prediction sensor."""
        super().__init__(coordinator)
        self._station_code = station_code
        self._station_name = station_name
        self._pollen_slug = pollen_slug
        self._pollen_name = pollen_name

        # Get pollen info for icon
        pollen_info = POLLEN_TYPES.get(pollen_name, {})

        # Entity attributes
        self._attr_name = f"{pollen_name} Prediction"
        self._attr_unique_id = f"{DOMAIN}_{station_code}_prediction_{pollen_slug}"
        self._attr_icon = pollen_info.get("icon", "mdi:crystal-ball")
        self._attr_translation_key = "prediction"

        # Device info groups sensors under one device per station
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, station_code)},
            name=f"Palinocam {station_name}",
            manufacturer="Red Palinocam",
            model="Estación Aerobiológica",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url="https://www.comunidad.madrid/servicios/salud/polen",
        )

    @property
    def available(self) -> bool:
        """Return True if entity is available.

        We keep prediction sensors available even without data, since:
        - Predictions may not be available for all pollen types (seasonal)
        - First fetch may fail but will retry
        - Showing 'unavailable' is confusing for users
        """
        # Always available if coordinator exists and station is in prediction list
        return self.coordinator is not None

    @property
    def native_value(self) -> str | None:
        """Return today's predicted pollen level."""
        prediction = self.coordinator.get_station_prediction(self._pollen_slug)
        if prediction is None or prediction.today is None:
            return None
        return prediction.today.level_name_en

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return additional state attributes including tomorrow's prediction."""
        prediction = self.coordinator.get_station_prediction(self._pollen_slug)

        base_attrs: dict[str, Any] = {
            "pollen_type_es": self._pollen_name,
            "pollen_type_en": POLLEN_TYPES.get(self._pollen_name, {}).get(
                "en", self._pollen_name
            ),
            "station": self._station_name,
            "station_code": self._station_code,
            "source": "daily_prediction_image",
        }

        if prediction is None:
            return {
                **base_attrs,
                "today": None,
                "tomorrow": None,
                "prediction_date": None,
            }

        # Today's prediction
        if prediction.today:
            base_attrs["today_level_en"] = prediction.today.level_name_en
            base_attrs["today_level_es"] = prediction.today.level_name_es
            base_attrs["today_numeric_state"] = prediction.today.level_numeric
        else:
            base_attrs["today_level_en"] = None
            base_attrs["today_level_es"] = None
            base_attrs["today_numeric_state"] = None

        # Tomorrow's prediction
        if prediction.tomorrow:
            base_attrs["tomorrow_level_en"] = prediction.tomorrow.level_name_en
            base_attrs["tomorrow_level_es"] = prediction.tomorrow.level_name_es
            base_attrs["tomorrow_numeric_state"] = prediction.tomorrow.level_numeric
        else:
            base_attrs["tomorrow_level_en"] = None
            base_attrs["tomorrow_level_es"] = None
            base_attrs["tomorrow_numeric_state"] = None

        # Prediction date
        base_attrs["prediction_date"] = prediction.prediction_date.isoformat()

        # Get freshness info from coordinator
        freshness = self.coordinator.get_freshness_attributes()
        base_attrs["last_prediction_fetch"] = freshness.get("last_prediction_fetch")

        return base_attrs
