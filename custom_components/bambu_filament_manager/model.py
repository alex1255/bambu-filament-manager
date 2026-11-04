"""Pure data model for filament rolls and AMS assignments."""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
import re
from typing import Any
from uuid import uuid4


class FilamentModelError(ValueError):
    """Raised when a requested filament operation is invalid."""


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_grams(value: Any) -> float:
    """Convert common Home Assistant attribute values to grams."""
    if value is None or isinstance(value, bool):
        return 0.0
    if isinstance(value, (int, float)):
        return max(0.0, float(value))
    match = re.search(r"-?\d+(?:[.,]\d+)?", str(value))
    if not match:
        return 0.0
    return max(0.0, float(match.group(0).replace(",", ".")))


class FilamentInventory:
    """Manage rolls, slot assignments and deduction history."""

    def __init__(self, slot_count: int, data: dict[str, Any] | None = None) -> None:
        self.slot_count = max(1, int(slot_count))
        self.data = self._normalise(data or {})

    def _normalise(self, data: dict[str, Any]) -> dict[str, Any]:
        rolls = data.get("rolls")
        slots = data.get("slots")
        history = data.get("history")
        normalised = {
            "next_sticker": max(1, int(data.get("next_sticker", 1))),
            "rolls": rolls if isinstance(rolls, dict) else {},
            "slots": slots if isinstance(slots, dict) else {},
            "history": history if isinstance(history, list) else [],
            "last_print_key": data.get("last_print_key"),
            "last_deduction": parse_grams(data.get("last_deduction", 0)),
        }
        for slot in range(1, self.slot_count + 1):
            normalised["slots"].setdefault(str(slot), None)
        for slot in list(normalised["slots"]):
            if not slot.isdigit() or int(slot) > self.slot_count:
                normalised["slots"].pop(slot)
        return normalised

    def snapshot(self) -> dict[str, Any]:
        """Return a copy suitable for storage or a frontend response."""
        return deepcopy(self.data)

    def summary(self) -> dict[str, Any]:
        """Return frontend data and aggregate values."""
        rolls = sorted(
            (deepcopy(roll) for roll in self.data["rolls"].values()),
            key=lambda roll: (roll.get("sticker", ""), roll.get("created_at", "")),
        )
        return {
            "rolls": rolls,
            "slots": deepcopy(self.data["slots"]),
            "slot_count": self.slot_count,
            "history": deepcopy(self.data["history"][-25:]),
            "active_roll_count": len(rolls),
            "total_remaining": round(
                sum(parse_grams(roll.get("remaining_weight")) for roll in rolls), 1
            ),
            "last_deduction": self.data["last_deduction"],
        }

    def _next_sticker(self) -> str:
        used = {str(roll.get("sticker", "")) for roll in self.data["rolls"].values()}
        candidate = self.data["next_sticker"]
        while f"{candidate:04d}" in used:
            candidate += 1
        self.data["next_sticker"] = candidate + 1
        return f"{candidate:04d}"

    def create_roll(
        self,
        *,
        material: str,
        manufacturer: str,
        color: str,
        color_hex: str,
        initial_weight: float,
        slot: int | None = None,
    ) -> dict[str, Any]:
        """Create a roll and optionally assign it to a slot."""
        weight = parse_grams(initial_weight)
        if not material.strip():
            raise FilamentModelError("Material is required")
        if weight <= 0:
            raise FilamentModelError("Initial weight must be greater than zero")

        roll_id = uuid4().hex
        roll = {
            "id": roll_id,
            "sticker": self._next_sticker(),
            "material": material.strip(),
            "manufacturer": manufacturer.strip(),
            "color": color.strip(),
            "color_hex": color_hex.strip() or "#808080",
            "initial_weight": round(weight, 1),
            "remaining_weight": round(weight, 1),
            "created_at": _now_iso(),
            "updated_at": _now_iso(),
        }
        self.data["rolls"][roll_id] = roll
        if slot is not None:
            self.assign_slot(slot, roll_id)
        return deepcopy(roll)

    def update_roll(self, roll_id: str, **changes: Any) -> dict[str, Any]:
        """Update editable roll properties."""
        roll = self._get_roll(roll_id)
        for key in ("material", "manufacturer", "color", "color_hex"):
            if key in changes and changes[key] is not None:
                value = str(changes[key]).strip()
                if key == "material" and not value:
                    raise FilamentModelError("Material is required")
                roll[key] = value
        for key in ("initial_weight", "remaining_weight"):
            if key in changes and changes[key] is not None:
                value = parse_grams(changes[key])
                if key == "initial_weight" and value <= 0:
                    raise FilamentModelError("Initial weight must be greater than zero")
                roll[key] = round(value, 1)
        roll["updated_at"] = _now_iso()
        return deepcopy(roll)

    def delete_roll(self, roll_id: str) -> None:
        """Delete a roll and remove it from every slot."""
        self._get_roll(roll_id)
        for slot, assigned_id in self.data["slots"].items():
            if assigned_id == roll_id:
                self.data["slots"][slot] = None
        del self.data["rolls"][roll_id]

    def assign_slot(self, slot: int, roll_id: str | None) -> None:
        """Assign one roll to one slot, moving it from any previous slot."""
        slot_key = self._slot_key(slot)
        if roll_id in (None, ""):
            self.data["slots"][slot_key] = None
            return
        self._get_roll(str(roll_id))
        for other_slot, assigned_id in self.data["slots"].items():
            if assigned_id == roll_id:
                self.data["slots"][other_slot] = None
        self.data["slots"][slot_key] = str(roll_id)

    def adjust_weight(
        self, roll_id: str, *, remaining_weight: float | None = None, delta: float | None = None
    ) -> dict[str, Any]:
        """Set the remaining weight or apply a signed correction."""
        if remaining_weight is None and delta is None:
            raise FilamentModelError("A remaining weight or delta is required")
        roll = self._get_roll(roll_id)
        if remaining_weight is not None:
            new_weight = parse_grams(remaining_weight)
        else:
            new_weight = max(0.0, parse_grams(roll["remaining_weight"]) + float(delta or 0))
        roll["remaining_weight"] = round(new_weight, 1)
        roll["updated_at"] = _now_iso()
        return deepcopy(roll)

    def deduct_print(
        self,
        *,
        print_key: str,
        slot_weights: dict[int, Any],
        source: str | None = None,
    ) -> dict[str, Any]:
        """Deduct one finished print exactly once."""
        if not print_key:
            raise FilamentModelError("A print key is required")
        if self.data.get("last_print_key") == print_key:
            return {"duplicate": True, "total": 0.0, "deductions": []}

        deductions: list[dict[str, Any]] = []
        total = 0.0
        for slot in range(1, self.slot_count + 1):
            grams = round(parse_grams(slot_weights.get(slot)), 1)
            roll_id = self.data["slots"].get(str(slot))
            if grams <= 0 or not roll_id or roll_id not in self.data["rolls"]:
                continue
            roll = self.data["rolls"][roll_id]
            before = parse_grams(roll.get("remaining_weight"))
            after = round(max(0.0, before - grams), 1)
            roll["remaining_weight"] = after
            roll["updated_at"] = _now_iso()
            total += grams
            deductions.append(
                {
                    "slot": slot,
                    "roll_id": roll_id,
                    "sticker": roll.get("sticker"),
                    "grams": grams,
                    "before": round(before, 1),
                    "after": after,
                }
            )

        event = {
            "timestamp": _now_iso(),
            "print_key": print_key,
            "source": source,
            "total": round(total, 1),
            "deductions": deductions,
        }
        self.data["last_print_key"] = print_key
        self.data["last_deduction"] = round(total, 1)
        self.data["history"].append(event)
        self.data["history"] = self.data["history"][-100:]
        return {"duplicate": False, **deepcopy(event)}

    def _get_roll(self, roll_id: str) -> dict[str, Any]:
        try:
            return self.data["rolls"][roll_id]
        except KeyError as err:
            raise FilamentModelError(f"Unknown roll: {roll_id}") from err

    def _slot_key(self, slot: int) -> str:
        slot_number = int(slot)
        if not 1 <= slot_number <= self.slot_count:
            raise FilamentModelError(f"Slot must be between 1 and {self.slot_count}")
        return str(slot_number)
