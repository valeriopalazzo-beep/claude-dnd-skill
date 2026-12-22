"""A split party fighting in two places: each player gets their own turn order."""
import importlib.util
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parents[1] / "skills" / "dnd" / "display" / "dnd-display-app.py"


@pytest.fixture(scope="module")
def app_mod():
    spec = importlib.util.spec_from_file_location("dnd_display_app_fights", APP)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _turn():
    return {"order": ["Goblin 1", "Aldric"], "current": "Aldric", "round": 1,
            "fights": [{"who": ["Aldric"], "order": ["Goblin 1", "Aldric"], "current": "Aldric", "round": 1},
                       {"who": ["Mira"], "order": ["Mira", "Ogre"], "current": "Ogre", "round": 2}]}


def test_each_player_sees_their_own_fight(app_mod):
    payload = {"stats": {"players": [], "turn_order": _turn()}}
    assert app_mod._for_viewer(payload, "mira")["stats"]["turn_order"] == {
        "order": ["Mira", "Ogre"], "current": "Ogre", "round": 2}
    assert app_mod._for_viewer(payload, "aldric")["stats"]["turn_order"]["current"] == "Aldric"
    assert app_mod._for_viewer(payload, "lio")["stats"]["turn_order"] is None
    assert app_mod._for_viewer(payload, None) == payload


def test_one_fight_is_unchanged(app_mod):
    turn = {"order": ["A"], "current": "A", "round": 1}
    assert app_mod._for_viewer({"stats": {"turn_order": turn}}, "mira")["stats"]["turn_order"] == turn


def test_the_dead_leave_their_own_fight(app_mod):
    turn = _turn()
    app_mod._turn_drop(turn, ["Ogre"])
    assert turn["fights"][1]["order"] == ["Mira"]


# ── push_stats.py --fight: the updates the DM sends ──────────────────────────

@pytest.fixture
def post(app_mod, monkeypatch):
    monkeypatch.setattr(app_mod, "_token_ok", lambda: True)
    monkeypatch.setattr(app_mod, "_current_stats", {"players": [
        {"name": "Aldric", "effects": [{"name": "Bless", "duration_type": "rounds", "duration_remaining": 5}]},
        {"name": "Mira"}]})
    client = app_mod.app.test_client()

    def send(turn):
        assert client.post("/stats", json={"turn_order": turn}).status_code == 204
        return app_mod._current_stats["turn_order"]
    send({"fight": "Court", "who": ["Aldric"], "order": ["Goblin 1", "Aldric"], "current": "Goblin 1", "round": 1})
    send({"fight": "Forge", "who": ["Mira"], "order": ["Mira", "Goblin 1", "Ogre"], "current": "Mira", "round": 1})
    return send


def _fight(turn, name):
    return next(f for f in turn["fights"] if f["name"] == name)


def _bless(app_mod):
    return app_mod._current_stats["players"][0]["effects"][0]["duration_remaining"]


def test_a_fight_moves_alone(app_mod, post):
    turn = post({"fight": "Court", "current": "Aldric"})
    assert (_fight(turn, "Court")["current"], _fight(turn, "Forge")["current"]) == ("Aldric", "Mira")
    assert (turn["current"], turn["fight"]) == ("Aldric", "Court")
    assert _bless(app_mod) == 4
    post({"fight": "Forge", "current": "Ogre"})
    post({"fight": "Court", "current": "Aldric"})      # the same turn sent again is not a round gone
    assert _bless(app_mod) == 4


def test_without_a_name_the_fight_is_found_by_the_actor(post):
    turn = post({"current": "Aldric", "round": 2})
    assert _fight(turn, "Court")["round"] == 2 and _fight(turn, "Forge")["round"] == 1


def test_a_namesake_dies_in_one_fight_only(post):
    turn = post({"fight": "Court", "remove": ["Goblin 1"]})
    assert _fight(turn, "Court")["order"] == ["Aldric"] == turn["order"]
    assert _fight(turn, "Forge")["order"] == ["Mira", "Goblin 1", "Ogre"]


def test_one_fight_ends_the_other_goes_on(app_mod, post):
    turn = post({"fight": "Forge", "clear": True})
    assert [f["name"] for f in turn["fights"]] == ["Court"] and turn["order"] == ["Goblin 1", "Aldric"]
    seen = app_mod._for_viewer({"stats": {"turn_order": turn}}, "mira")
    assert seen["stats"]["turn_order"] is None
    assert post({"fight": "Court", "clear": True}) is None


def test_plain_clear_ends_both(post):
    assert post(None) is None


def test_a_dying_character_rolls_on_the_turn_of_their_own_fight(app_mod, post, monkeypatch):
    monkeypatch.setattr(app_mod, "_is_other_character", lambda name: False)
    app_mod._current_stats["players"][0]["death_saves"] = {
        "successes": 0, "failures": 0, "stable": False, "dead": False}
    client = app_mod.app.test_client()
    post({"fight": "Court", "current": "Aldric"})
    post({"fight": "Forge", "current": "Ogre"})
    assert client.post("/death-save/roll", json={"character": "Aldric"}).status_code == 200


def test_push_stats_refuses_a_fight_nobody_sees():
    import subprocess
    import sys
    r = subprocess.run([sys.executable, str(APP.parent / "push_stats.py"), "--fight", "Court", "--turn-order",
                        '{"order": ["A"], "current": "A"}'], capture_output=True, text=True)
    assert r.returncode == 2 and "--who" in r.stderr
