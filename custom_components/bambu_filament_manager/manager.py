"""Persistent manager for the Bambu Filament Manager integration."""

from __future__ import annotations

import asyncio
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.storage import Store

from .const import SIGNAL_DATA_UPDATED, STORAGE_KEY_PREFIX, STORAGE_VERSION
from .model import FilamentInventory


class FilamentManager:
    """Persist and expose one configured filament inventory."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, slot_count: int) -> None:
        self.hass = hass
        self.entry = entry
        self.store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, f"{STORAGE_KEY_PREFIX}.{entry.entry_id}"
        )
        self.inventory = FilamentInventory(slot_count)
        self._lock = asyncio.Lock()

    async def async_load(self) -> None:
        """Load saved data."""
        saved = await self.store.async_load()
        self.inventory = FilamentInventory(self.inventory.slot_count, saved)

    def summary(self) -> dict[str, Any]:
        """Return state for sensors and the dashboard card."""
        return self.inventory.summary()

    async def async_mutate(self, operation: str, **data: Any) -> Any:
        """Apply, save and announce one mutation."""
        async with self._lock:
            method = getattr(self.inventory, operation)
            result = method(**data)
            await self.store.async_save(self.inventory.snapshot())
        async_dispatcher_send(
            self.hass, f"{SIGNAL_DATA_UPDATED}_{self.entry.entry_id}"
        )
        return result

    async def async_deduct_print(
        self, *, print_key: str, slot_weights: dict[int, Any], source: str | None
    ) -> dict[str, Any]:
        """Deduct a completed print and persist the result."""
        return await self.async_mutate(
            "deduct_print",
            print_key=print_key,
            slot_weights=slot_weights,
            source=source,
        )
