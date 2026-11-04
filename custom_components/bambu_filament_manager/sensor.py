"""Sensor entities for Bambu Filament Manager."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from homeassistant.components.sensor import (
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfMass
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, SIGNAL_DATA_UPDATED
from .manager import FilamentManager


@dataclass(frozen=True, kw_only=True)
class FilamentSensorDescription(SensorEntityDescription):
    """Describe a manager sensor."""

    value_fn: Callable[[dict[str, Any]], float | int]


SENSORS = (
    FilamentSensorDescription(
        key="active_rolls",
        translation_key="active_rolls",
        icon="mdi:printer-3d-nozzle",
        value_fn=lambda data: data["active_roll_count"],
    ),
    FilamentSensorDescription(
        key="total_remaining",
        translation_key="total_remaining",
        icon="mdi:weight-gram",
        native_unit_of_measurement=UnitOfMass.GRAMS,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda data: data["total_remaining"],
    ),
    FilamentSensorDescription(
        key="last_deduction",
        translation_key="last_deduction",
        icon="mdi:minus-circle-outline",
        native_unit_of_measurement=UnitOfMass.GRAMS,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda data: data["last_deduction"],
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up manager sensors."""
    manager: FilamentManager = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        FilamentManagerSensor(manager, entry, description) for description in SENSORS
    )


class FilamentManagerSensor(SensorEntity):
    """Expose one aggregate value from the manager."""

    entity_description: FilamentSensorDescription
    _attr_has_entity_name = True

    def __init__(
        self,
        manager: FilamentManager,
        entry: ConfigEntry,
        description: FilamentSensorDescription,
    ) -> None:
        self.manager = manager
        self.entry = entry
        self.entity_description = description
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="Bambu Filament Manager",
            model="Filament inventory",
        )

    @property
    def native_value(self) -> float | int:
        """Return the current aggregate value."""
        return self.entity_description.value_fn(self.manager.summary())

    async def async_added_to_hass(self) -> None:
        """Listen for manager updates."""
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                f"{SIGNAL_DATA_UPDATED}_{self.entry.entry_id}",
                self._handle_update,
            )
        )

    @callback
    def _handle_update(self) -> None:
        self.async_write_ha_state()
