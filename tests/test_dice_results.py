"""
test_dice_results.py — send.py --wait hands the DM the numbers.

A dice request keeps what each prescribed character rolled; GET
/dice-request/<id> returns it, also once the request is complete, and
send.py --wait prints one line per character instead of a bare "all rolls
received".

Run from repo root:
    python -m pytest tests/test_dice_results.py -q
"""
import contextlib
import http.server
import importlib.util
import io
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock

REPO = pathlib.Path(__file__).resolve().parent.parent
SKILL = REPO / "skills" / "dnd" if (REPO / "skills" / "dnd").is_dir() else REPO
DISPLAY = SKILL / "display"
NODE = shutil.which("node")
sys.path.insert(0, str(DISPLAY))
sys.path.insert(0, str(SKILL / "scripts"))


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = _load("dnd_display_app_dice_results", DISPLAY / "dnd-display-app.py")
        cls.mod._token_ok = lambda: True
        cls.mod._broadcast = lambda payload: None
        cls.client = cls.mod.app.test_client()

    def request(self, **body):
        r = self.client.post("/dice-request", json=body)
        self.assertEqual(r.status_code, 200)
        return r.get_json()["request_id"]

    def roll(self, who, rid, **extra):
        r = self.client.post("/player-input/dice", json={"character": who, "spec": "1d20", "request_id": rid, **extra})
        self.assertEqual(r.status_code, 200)
        return r.get_json()

    def test_the_results_are_there_while_waiting_and_after(self):
        rid = self.request(characters=["Ajeje", "Lyra"], spec="1d20", modifier=3, label="Furtività", dc=15)
        first = self.roll("Ajeje", rid, modifier=3)
        st = self.client.get(f"/dice-request/{rid}").get_json()
        self.assertEqual((st["complete"], st["pending"], st["dc"], st["label"]), (False, ["Lyra"], 15, "Furtività"))
        self.assertEqual([(r["character"], r["total"]) for r in st["results"]], [("Ajeje", first["total"])])
        second = self.roll("lyra", rid, modifier=3, advantage="advantage")
        st = self.client.get(f"/dice-request/{rid}").get_json()
        self.assertTrue(st["complete"])
        self.assertEqual([r["total"] for r in st["results"]], [first["total"], second["total"]])
        self.assertEqual(st["results"][1]["natural"], second["kept"][0])
        self.assertEqual(len(st["results"][1]["both"]), 2)

    def test_a_second_tap_gets_the_roll_that_counted(self):
        # The answer got lost on the way to the phone: the player taps again and
        # must see the number the DM has, with nothing new in the story.
        for chars in (["Ajeje"], ["Ajeje", "Lyra"]):        # request complete, and still waiting for someone else
            with self.subTest(chars=chars):
                rid = self.request(characters=chars, modifier=2)
                first = self.roll("Ajeje", rid, modifier=2, advantage="advantage")
                self.assertNotIn("already", first)
                told = len(self.mod._text_log)
                for _ in range(5):
                    again = self.roll("ajeje", rid, modifier=2)
                    self.assertTrue(again["already"])
                    self.assertEqual({k: again[k] for k in ("total", "subtotal", "kept", "both", "advantage")},
                                     {k: first[k] for k in ("total", "subtotal", "kept", "both", "advantage")})
                self.assertEqual(len(self.mod._text_log), told)
                self.assertEqual(len(self.client.get(f"/dice-request/{rid}").get_json()["results"]), 1)

    def test_the_same_dice_asked_again_are_a_new_roll(self):
        self.roll("Ajeje", self.request(characters=["Ajeje"]))
        self.assertNotIn("already", self.roll("Ajeje", self.request(characters=["Ajeje"])))
        self.assertNotIn("already", self.roll("Ajeje", ""))

    def test_a_roll_for_someone_not_asked_is_not_a_result(self):
        rid = self.request(characters=["Ajeje"])
        self.roll("Lyra", rid)
        st = self.client.get(f"/dice-request/{rid}").get_json()
        self.assertEqual((st["complete"], st["results"]), (False, []))

    def test_different_dice_in_one_roll(self):
        self.assertEqual(self.mod._dice_sides("2d6+1d8"), [6, 6, 8])
        for bad, why in (("2d6+4", "bad spec"), ("d6", "bad spec"), ("2d6+", "bad spec"), ("0d6", "out of range"),
                         ("2d1", "out of range"), ("15d6+6d8", "out of range")):
            with self.subTest(spec=bad):
                for url in ("/dice-request", "/player-input/dice"):
                    r = self.client.post(url, json={"character": "Berta", "spec": bad})
                    self.assertEqual((r.status_code, r.get_json()["error"]), (400, why))
        with mock.patch.object(self.mod.secrets, "randbelow", side_effect=lambda faces: faces - 1):
            rid = self.request(characters=["Berta"], spec="2d6+1d8", modifier=4)
            got = self.roll("Berta", rid, spec="2d6+1d8", modifier=4)
            self.assertEqual((got["rolls"], got["subtotal"], got["total"]), ([6, 6, 8], 20, 24))
            self.assertEqual(got["text"], "Berta rolls 2d6+1d8+4: [6, 6] + [8] +4 = 24")
            # one die at a time: every tap throws the next die of the spec, with its own faces
            rid = self.request(characters=["Berta"], spec="1d8+2d4")
            taps = [self.roll("Berta", rid, spec="1d8+2d4", one_die=True) for _ in range(3)]
        self.assertEqual([t.get("last") for t in taps[:2]], [8, 4])
        self.assertEqual((taps[2]["rolls"], taps[2]["total"]), ([8, 4, 4], 16))
        st = self.client.get(f"/dice-request/{rid}").get_json()
        self.assertEqual((st["complete"], st["results"][0]["total"]), (True, 16))

    def test_who_is_asked_to_roll_is_read_at_once_when_they_write(self):
        mod = self.mod
        queue = pathlib.Path(tempfile.mkdtemp()) / "queue"
        self.addCleanup(shutil.rmtree, queue.parent, True)

        def stage(who, ready=True):
            mod._staged[who] = {"text": "no, altro", "ready": ready, "timestamp": 0}
            mod._check_auto_trigger()

        def read():
            text = queue.read_text(encoding="utf-8") if queue.exists() else ""
            queue.unlink(missing_ok=True)
            return text
        with mock.patch.object(mod, "QUEUE_FILE", str(queue)), mock.patch.object(mod, "_expected_count", 3), \
                mock.patch.object(mod, "_autorun_threshold", None), mock.patch.object(mod, "_in_combat", lambda: False), \
                mock.patch.dict(mod._staged, clear=True), mock.patch.dict(mod._dice_pending, clear=True):
            self.request(characters=["Lyra"])                      # nobody listens: the party is waited for as always
            stage("Lyra")
            self.assertEqual(read(), "")
            self.request(characters=["lyra"], listen=True)         # what she had already written goes out now
            self.assertEqual(read(), "[Lyra]: no, altro")
            stage("Ajeje")                                         # not asked for anything
            stage("Lyra", ready=False)                             # still writing
            self.assertEqual(read(), "")
            stage("Lyra")
            self.assertEqual(read(), "[Lyra]: no, altro")
            self.assertEqual(list(mod._staged), ["Ajeje"])

    def test_old_requests_are_forgotten(self):
        first = self.request(characters=["Ajeje"])
        for _ in range(self.mod._DICE_RESULTS_MAX):
            self.request(characters=["Ajeje"])
        self.assertNotIn(first, self.mod._dice_results)
        self.assertEqual(self.client.get(f"/dice-request/{first}").get_json().get("results"), None)


class FormatTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.send = _load("send_dice_results", DISPLAY / "send.py")

    def test_one_line_per_roll(self):
        f = self.send._format_roll_result
        r = {"character": "Ajeje", "spec": "1d20", "modifier": 3, "rolls": [14], "kept": [14], "both": None, "total": 17, "natural": 14}
        self.assertEqual(f(r, 15, "Furtività"), "Ajeje: 17 (1d20+3: [14] +3) — Furtività — DC 15: success")
        adv = dict(r, rolls=[20], kept=[20], both=[20, 4], advantage="advantage", total=23, natural=20)
        self.assertEqual(f(adv), "Ajeje: 23 (1d20+3: [20, 4] keep 20 (advantage) +3) — natural 20")
        dmg = {"character": "Lyra", "spec": "2d6", "modifier": 0, "rolls": [1, 5], "kept": [1, 5], "both": None, "total": 6, "natural": None}
        self.assertEqual(f(dmg, None, "Danno"), "Lyra: 6 (2d6: [1, 5]) — Danno")
        mixed = dict(dmg, spec="2d6+1d8", modifier=4, rolls=[1, 5, 7], total=17)
        self.assertEqual(f(mixed, None, "Danno"), "Lyra: 17 (2d6+1d8+4: [1, 5] + [7] +4) — Danno")
        low = dict(r, rolls=[1], kept=[1], total=4, natural=1)
        self.assertEqual(f(low, 10), "Ajeje: 4 (1d20+3: [1] +3) — natural 1 — DC 10: failure")

    def test_the_spec_is_only_dice(self):
        self.assertEqual([self.send._normal_spec(s) for s in ("d20", "2D6 + d8", "4d6")], ["1d20", "2d6+1d8", "4d6"])
        for bad in ("2d6+4", "2d6-1d4", "sei", ""):
            with self.subTest(spec=bad), self.assertRaises(ValueError):
                self.send._normal_spec(bad)

    def test_the_results_go_to_stdout(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.send._print_roll_results({"dc": None, "label": "", "results": [
                {"character": "A", "spec": "1d4", "modifier": 0, "rolls": [2], "kept": [2], "total": 2}]})
            self.send._print_roll_results({})
        self.assertEqual(out.getvalue(), "A: 2 (1d4: [2])\n")


class TimeoutTests(unittest.TestCase):
    """send.py --wait against a stand-in display, over real HTTP."""

    def setUp(self):
        self.send = _load("send_dice_timeout", DISPLAY / "send.py")
        self.calls, self.state, outer = [], {}, self

        class Handler(http.server.BaseHTTPRequestHandler):
            def answer(self, body, code=200):
                raw = json.dumps(body).encode()
                self.send_response(code)
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_POST(self):
                outer.calls.append("POST")
                outer.body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)))
                self.answer({"request_id": "abc", "pending": ["Ajeje", "Lyra"], "complete": False})

            def do_GET(self):
                outer.calls.append("GET")
                self.answer(outer.state)

            def do_DELETE(self):
                outer.calls.append("DELETE " + self.path)
                outer.state = {**outer.state, "complete": True, "pending": [],
                               "results": outer.state["results"] + outer.last_moment}
                self.answer({})

            def log_message(self, *a):
                pass
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.send.DICE_REQ_URL = f"http://127.0.0.1:{self.server.server_address[1]}/dice-request"
        self.send._read_token = lambda: ""
        box = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, box, True)
        self.queue, self.inbox = box / "queue", box / "inbox"
        self.send.QUEUE_FILE, self.send.INBOX_FILE = str(self.queue), str(self.inbox)

    def wait(self, last_moment=(), extra=(), complete=False):
        roll = {"spec": "1d20", "modifier": 0, "rolls": [11], "kept": [11], "both": None, "total": 11, "natural": 11}
        self.state = {"complete": complete, "pending": [] if complete else ["Lyra"], "results": [{"character": "Ajeje", **roll}]}
        self.last_moment = [{"character": who, **roll} for who in last_moment]
        out, err, code = io.StringIO(), io.StringIO(), 0
        argv, sys.argv = sys.argv, ["send.py", "--dice-request", "--character", "Ajeje,Lyra", "--wait", "--wait-timeout", "1", *extra]
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                self.send.main()
        except SystemExit as e:
            code = e.code
        finally:
            sys.argv = argv
        return code, out.getvalue(), err.getvalue()

    def test_a_wait_that_runs_out_closes_the_request(self):
        code, out, err = self.wait()
        self.assertEqual(code, 2)
        self.assertIn("DELETE /dice-request/abc", self.calls)
        self.assertIn("Ajeje: 11", out)
        self.assertIn("still pending: Lyra. The request is closed", err)

    def test_a_roll_that_lands_at_the_last_moment_counts(self):
        code, out, err = self.wait(last_moment=["Lyra"])
        self.assertFalse(code)
        self.assertIn("Lyra: 11", out)
        self.assertNotIn("still pending", err)

    def test_who_writes_instead_of_rolling_ends_the_wait(self):
        for what in ("action", "secret note"):
            with self.subTest(what):
                if what == "action":
                    self.queue.write_text("[Ajeje]: aspetto\n[Lyra]: palla di fuoco invece", encoding="utf-8")
                else:
                    self.queue.unlink()
                    self.inbox.write_text(json.dumps([{"from": "lyra", "text": "posso cambiare?"}]), encoding="utf-8")
                self.calls.clear()
                code, out, err = self.wait()
                self.assertEqual(code, 3)
                self.assertTrue(self.body["listen"])
                self.assertIn("DELETE /dice-request/abc", self.calls)
                self.assertIn("Ajeje: 11", out)                         # what did arrive is not lost
                self.assertIn("wrote instead of rolling — still to roll: Lyra. The request is closed", err)
                self.assertTrue(self.queue.exists() or self.inbox.exists())     # the message is still there to be read

    def test_a_message_from_someone_else_does_not_stop_the_roll(self):
        self.queue.write_text("[Ajeje]: aspetto", encoding="utf-8")     # Ajeje has rolled already
        self.assertEqual(self.wait()[0], 2)
        code, out, err = self.wait(complete=True)
        self.assertFalse(code)
        self.assertIn("Ajeje wrote meanwhile", err)

    def test_the_wait_can_be_told_to_ignore_messages(self):
        self.queue.write_text("[Lyra]: un attimo", encoding="utf-8")
        code, out, err = self.wait(extra=["--ignore-messages"])
        self.assertEqual((code, "listen" in self.body), (2, False))


@unittest.skipUnless(NODE, "node is not installed")
class PadTests(unittest.TestCase):
    def test_the_pad_knows_the_faces_of_every_die(self):
        page = (DISPLAY / "templates" / "index.html").read_text(encoding="utf-8")
        js = page[page.index("function _diceFaces("):page.index("// ── end dice faces ──")]
        specs = ["1d20", "2d6+1d8", "2d6+4", "15d6+6d8"]
        out = subprocess.run([NODE, "-e", js + f"console.log(JSON.stringify({json.dumps(specs)}.map(_diceFaces)))"],
                             capture_output=True, text=True, encoding="utf-8", check=True).stdout
        self.assertEqual(json.loads(out), [[20], [6, 6, 8], [], []])


if __name__ == "__main__":
    unittest.main()
