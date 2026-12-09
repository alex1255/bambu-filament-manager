"""Tests for the pure filament inventory model."""

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import unittest

MODEL_PATH = (
    Path(__file__).parents[1]
    / "custom_components"
    / "bambu_filament_manager"
    / "model.py"
)
SPEC = spec_from_file_location("bambu_filament_manager_model", MODEL_PATH)
assert SPEC and SPEC.loader
MODEL = module_from_spec(SPEC)
SPEC.loader.exec_module(MODEL)
FilamentInventory = MODEL.FilamentInventory
FilamentModelError = MODEL.FilamentModelError
parse_grams = MODEL.parse_grams


class FilamentInventoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.inventory = FilamentInventory(4)

    def create_roll(self, **overrides):
        values = {
            "material": "PETG",
            "manufacturer": "SUNLU",
            "color": "White Bone",
            "color_hex": "#e8ddc3",
            "initial_weight": 1000,
        }
        values.update(overrides)
        return self.inventory.create_roll(**values)

    def test_stickers_are_four_digit_and_unique(self) -> None:
        first = self.create_roll()
        second = self.create_roll(material="PLA")
        self.assertEqual("0001", first["sticker"])
        self.assertEqual("0002", second["sticker"])

    def test_roll_moves_between_slots(self) -> None:
        roll = self.create_roll(slot=1)
        self.inventory.assign_slot(3, roll["id"])
        self.assertIsNone(self.inventory.data["slots"]["1"])
        self.assertEqual(roll["id"], self.inventory.data["slots"]["3"])

    def test_inventory_accepts_more_than_32_rolls(self) -> None:
        rolls = [self.create_roll() for _ in range(33)]
        self.assertEqual(33, self.inventory.summary()["active_roll_count"])
        self.assertEqual(33, len({roll["sticker"] for roll in rolls}))

    def test_pla_plus_2_material_survives_reload(self) -> None:
        roll = self.create_roll(material="PLA+ 2.0")
        restored = FilamentInventory(4, self.inventory.snapshot())
        self.assertEqual("PLA+ 2.0", restored.summary()["rolls"][0]["material"])
        self.assertEqual("SUNLU", restored.data["rolls"][roll["id"]]["manufacturer"])

    def test_deduction_is_applied_only_once(self) -> None:
        roll = self.create_roll(slot=2)
        first = self.inventory.deduct_print(
            print_key="print-1", slot_weights={2: "159 g"}, source="test.3mf"
        )
        second = self.inventory.deduct_print(
            print_key="print-1", slot_weights={2: 159}, source="test.3mf"
        )
        self.assertFalse(first["duplicate"])
        self.assertTrue(second["duplicate"])
        self.assertEqual(841, self.inventory.data["rolls"][roll["id"]]["remaining_weight"])

    def test_delete_clears_slot(self) -> None:
        roll = self.create_roll(slot=4)
        self.inventory.delete_roll(roll["id"])
        self.assertIsNone(self.inventory.data["slots"]["4"])

    def test_weight_can_be_corrected(self) -> None:
        roll = self.create_roll()
        self.inventory.adjust_weight(roll["id"], delta=-42.5)
        self.assertEqual(957.5, self.inventory.data["rolls"][roll["id"]]["remaining_weight"])
        self.inventory.adjust_weight(roll["id"], remaining_weight=900)
        self.assertEqual(900, self.inventory.data["rolls"][roll["id"]]["remaining_weight"])

    def test_material_and_positive_weight_are_required(self) -> None:
        with self.assertRaises(FilamentModelError):
            self.create_roll(material="")
        with self.assertRaises(FilamentModelError):
            self.create_roll(initial_weight=0)


class ParseGramsTests(unittest.TestCase):
    def test_parses_numeric_and_localized_strings(self) -> None:
        self.assertEqual(12.5, parse_grams(12.5))
        self.assertEqual(12.5, parse_grams("12,5 g"))
        self.assertEqual(0, parse_grams("unknown"))


if __name__ == "__main__":
    unittest.main()
