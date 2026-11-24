"""
test_split_queue.py — with the party split, a group that has all written goes on.

Out of combat the display holds the players' actions until the whole table
has written. With a split party (split.py) each group plays its own scene:
a group whose players are all ready is released at once, the others keep
waiting, and a queue the wait has not taken yet is added to, never
overwritten.

Run from repo root:
    python -m pytest tests/test_split_queue.py -q
"""
import importlib.util
import os
import pathlib
import tempfile
import unittest

DISPLAY = pathlib.Path(__file__).resolve().parent.parent / "skills" / "dnd" / "display"


class SplitQueueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("dnd_display_app_split_queue", str(DISPLAY / "dnd-display-app.py"))
        cls.mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.mod)

    def setUp(self):
        m = self.mod
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        saved = (m._broadcast, m._party_split, m._in_combat, m.QUEUE_FILE,
                 m._expected_count, m._autorun_threshold)
        def restore():
            (m._broadcast, m._party_split, m._in_combat, m.QUEUE_FILE,
             m._expected_count, m._autorun_threshold) = saved
        self.addCleanup(restore)
        self.sent = []
        m._broadcast = lambda payload: self.sent.append(payload)
        m._in_combat = lambda: False
        m.QUEUE_FILE = os.path.join(tmp.name, ".input_queue")
        m._expected_count = 3
        m._autorun_threshold = None
        self.groups = []
        m._party_split = lambda: self.groups
        with m._staged_lock:
            m._staged.clear()
        with m._queue_status_lock:
            m._queue_status.clear()

    def stage(self, name, text):
        with self.mod._staged_lock:
            self.mod._staged[name] = {"text": text, "ready": True, "timestamp": 0}
        self.mod._check_auto_trigger()

    def queue(self):
        if not os.path.exists(self.mod.QUEUE_FILE):
            return ""
        with open(self.mod.QUEUE_FILE, encoding="utf-8") as f:
            return f.read()

    def test_together_waits_for_everybody(self):
        self.stage("Finocchio", "Andiamo.")
        self.stage("Aerendyl Vaelthar", "Andiamo anche io.")
        self.assertEqual(self.queue(), "")

    def test_a_whole_group_goes_on_without_the_others(self):
        self.groups = [{"name": "Valico", "members": ["Finocchio", "Aerendyl Vaelthar"]},
                       {"name": "Gelonero", "members": ["Berta Tully"]}]
        self.stage("Finocchio", "Faccio mangiare il goblin.")
        self.assertEqual(self.queue(), "")
        self.stage("Aerendyl Vaelthar", "Prendo le monete.")
        self.assertEqual(self.queue(), "[Finocchio]: Faccio mangiare il goblin.\n[Aerendyl Vaelthar]: Prendo le monete.")
        with self.mod._staged_lock:
            self.assertEqual(self.mod._staged, {})

    def test_the_other_group_keeps_waiting(self):
        self.groups = [{"name": "Valico", "members": ["Finocchio", "Aerendyl Vaelthar"]},
                       {"name": "Gelonero", "members": ["Berta Tully"]}]
        self.stage("Finocchio", "Salta il turno.")
        self.stage("Berta Tully", "Vado dalla jarl.")
        self.assertEqual(self.queue(), "[Berta Tully]: Vado dalla jarl.")
        with self.mod._staged_lock:
            self.assertEqual(list(self.mod._staged), ["Finocchio"])
        self.assertEqual(self.sent[-1]["staged_inputs"], {"Finocchio": {"text": "Salta il turno.", "ready": True}})

    def test_a_queue_not_yet_taken_is_added_to(self):
        self.groups = [{"name": "Valico", "members": ["Finocchio"]},
                       {"name": "Gelonero", "members": ["Berta Tully"]}]
        self.stage("Berta Tully", "Vado dalla jarl.")
        self.stage("Finocchio", "Vado coi draghi.")
        self.assertEqual(self.queue(), "[Berta Tully]: Vado dalla jarl.\n[Finocchio]: Vado coi draghi.")
        self.assertEqual(self.sent[-1]["queue_status"], ["Berta Tully", "Finocchio"])

    def test_names_match_without_case(self):
        self.groups = [{"name": "Valico", "members": ["finocchio"]}]
        self.stage("Finocchio", "Avanti.")
        self.assertEqual(self.queue(), "[Finocchio]: Avanti.")

    def test_an_explicit_threshold_still_wins(self):
        self.mod._autorun_threshold = 3
        self.groups = [{"name": "Valico", "members": ["Finocchio"]}]
        self.stage("Finocchio", "Avanti.")
        self.assertEqual(self.queue(), "")


if __name__ == "__main__":
    unittest.main()
