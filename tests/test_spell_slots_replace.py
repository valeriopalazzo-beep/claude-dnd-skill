"""
test_spell_slots_replace.py — pushed spell slots replace the ones on the card.

`push_stats.py --spell-slots` and a `--json` with spell_slots send the whole
table. They used to be merged level by level, so a warlock who levelled up kept
the two old 3rd-level slots next to the two new 4th-level ones.

Run from repo root:
    python -m pytest tests/test_spell_slots_replace.py -q
"""
import importlib.util
import pathlib
import sys
import unittest

REPO = pathlib.Path(__file__).resolve().parent.parent
SKILL = REPO / "skills" / "dnd" if (REPO / "skills" / "dnd").is_dir() else REPO
sys.path.insert(0, str(SKILL / "display"))


def _import_app():
    spec = importlib.util.spec_from_file_location(
        "dnd_display_app_spell_slots", str(SKILL / "display" / "dnd-display-app.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class SpellSlotsReplaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = _import_app()
        cls.mod._token_ok = lambda: True
        cls.client = cls.mod.app.test_client()

    def setUp(self):
        self.mod._current_stats = {"players": [
            {"name": "Mira", "hp": {"current": 20, "max": 30, "temp": 0},
             "spell_slots": {"3": {"used": 1, "max": 2}}}]}

    def push(self, **fields):
        r = self.client.post("/stats", json={"players": [{"name": "Mira", **fields}]})
        self.assertEqual(r.status_code, 204)
        return self.mod._current_stats["players"][0]

    def test_the_old_level_goes_when_the_slots_move_up(self):
        mira = self.push(spell_slots={"4": {"used": 0, "max": 2}})
        self.assertEqual(mira["spell_slots"], {"4": {"used": 0, "max": 2}})

    def test_an_empty_table_clears_them(self):
        self.assertEqual(self.push(spell_slots={})["spell_slots"], {})

    def test_spending_one_slot_still_touches_only_that_slot(self):
        self.push(spell_slots={"1": {"used": 0, "max": 4}, "2": {"used": 0, "max": 2}})
        self.assertEqual(self.push(_slot_use=1)["spell_slots"],
                         {"1": {"used": 1, "max": 4}, "2": {"used": 0, "max": 2}})

    def test_other_tables_are_still_merged(self):
        self.assertEqual(self.push(hp={"current": 12})["hp"], {"current": 12, "max": 30, "temp": 0})


if __name__ == "__main__":
    unittest.main()
