#!/usr/bin/env python3
"""
push_stats.py — push character/combat stats to the DnD display server.

Stats are merged by player name on the server, so partial updates work.

Usage:
    # Full stats push (on campaign load — read from character sheet):
    python3 push_stats.py --json '{"players":[{"name":"Flerb","race":"Tiefling",...}]}'

    # Quick HP update (damage / healing):
    python3 push_stats.py --player Flerb --hp 7 12         # current max

    # Temp HP (e.g. Symbiotic Entity, Aid spell):
    python3 push_stats.py --player Flerb --temp-hp 8       # set temp HP
    python3 push_stats.py --player Flerb --temp-hp 0       # clear temp HP

    # Quick XP update:
    python3 push_stats.py --player Flerb --xp 220 300      # current next_level

    # Hit dice (short rest):
    python3 push_stats.py --player Flerb --hit-dice-use    # spend one hit die
    python3 push_stats.py --player Flerb --hit-dice-restore 2  # restore N hit dice

    # Feature flag (e.g. Second Wind used):
    python3 push_stats.py --player Flerb --second-wind false

    # Conditions — full replace:
    python3 push_stats.py --player Flerb --conditions "Poisoned,Frightened"
    python3 push_stats.py --player Flerb --conditions ""   # clear all

    # Conditions — granular add/remove (preferred mid-session):
    python3 push_stats.py --player Flerb --conditions-add "Poisoned"
    python3 push_stats.py --player Flerb --conditions-add "Poisoned:3r"   # ends by itself: 3r / 10m / 1h

    # Death saves (the track starts by itself at 0 HP and ends with any healing):
    python3 push_stats.py --player Flerb --death-save failure   # hit while down (crit = two failures)
    python3 push_stats.py --player Flerb --death-save stable    # start | success | failure | crit | stable | reset
    python3 push_stats.py --player Flerb --death-save call      # outside a fight: the next roll on their phone
    python3 push_stats.py --player Flerb --conditions-remove "Poisoned"

    # Concentration:
    python3 push_stats.py --player Flerb --concentrate "Bless"
    python3 push_stats.py --player Flerb --concentrate ""   # clear

    # Spell slots — full replace:
    python3 push_stats.py --player Flerb --spell-slots '{"1":{"used":1,"max":4},"2":{"used":0,"max":2}}'

    # Spell slots — granular use/restore (preferred mid-session):
    python3 push_stats.py --player Flerb --slot-use 1      # expend one 1st-level slot
    python3 push_stats.py --player Flerb --slot-restore 2  # restore one 2nd-level slot

    # Inventory — granular add/remove (preferred to full --sheet rewrite):
    python3 push_stats.py --player Flerb --inventory-add "Iron key"
    python3 push_stats.py --player Flerb --inventory-remove "Folded paper"

    # Faction standings (party-wide):
    python3 push_stats.py --factions '[{"name":"Pale Court","standing":"Suspicious"},{"name":"Merchant Guild","standing":"Friendly"}]'
    python3 push_stats.py --factions '[]'   # clear all

    # Combat — set full turn order:
    python3 push_stats.py --turn-order '{"order":["Goblin 1","Flerb"],"current":"Goblin 1","round":1}'

    # Combat — advance turn pointer:
    python3 push_stats.py --turn-current "Flerb"

    # Combat — advance round:
    python3 push_stats.py --turn-round 2

    # Combat ended — clear turn order:
    python3 push_stats.py --turn-clear

    # A split party fighting in two places: one order each, seen only by who is there
    python3 push_stats.py --fight Cortile --who "Aldric,Mira" --turn-order '{"order":["Aldric","Goblin 1","Mira"],"current":"Aldric","round":1}'
    python3 push_stats.py --fight Cortile --turn-current "Goblin 1"
    python3 push_stats.py --fight Cortile --turn-clear

    # A creature died: out of the order (tracker.py does it at 0 HP)
    python3 push_stats.py --turn-remove "Goblin 1"

    # Clear all text + stats (use on /dnd load — token-aware, works in LAN mode):
    python3 push_stats.py --clear
"""

import sys
import json
import argparse
import os
import re
import ssl
import time
import urllib.request

# Windows CJK fix: piped stdout defaults to the system codepage (cp936/GBK),
# which garbles or crashes on Chinese — force UTF-8.
try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

_DISPLAY_DIR = os.path.dirname(os.path.abspath(__file__))
if _DISPLAY_DIR not in sys.path:
    sys.path.insert(0, _DISPLAY_DIR)
from runtime_paths import rt          # writable runtime dir (update-safe)
_SCHEME_FILE = os.path.join(_DISPLAY_DIR, ".scheme")   # launch marker → code dir
_SCHEME = open(_SCHEME_FILE, encoding="utf-8").read().strip() if os.path.exists(_SCHEME_FILE) else "http"
FLASK_URL  = f"{_SCHEME}://127.0.0.1:5001/stats"
TOKEN_FILE = rt(".token")
TIMEOUT    = 2.0

# SSL context — only used when running HTTPS (self-signed cert)
if _SCHEME == "https":
    _SSL_CTX = ssl.create_default_context()
    _SSL_CTX.check_hostname = False
    _SSL_CTX.verify_mode = ssl.CERT_NONE
else:
    _SSL_CTX = None


def _read_token() -> str:
    try:
        return open(TOKEN_FILE, encoding="utf-8").read().strip()
    except FileNotFoundError:
        return ""


def _send(url: str, data: bytes, token: str) -> None:
    headers = {"Content-Type": "application/json"}
    if token:
        headers["X-DND-Token"] = token
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        resp = urllib.request.urlopen(req, timeout=TIMEOUT, context=_SSL_CTX)
        body = resp.read()
    except Exception:
        return  # Display not running — fail silently
    try:
        ignored = json.loads(body).get("ignored_players") if body else None
    except Exception:
        ignored = None
    if ignored:
        print("push_stats: not a PC (no character sheet), left off the player list: "
              + ", ".join(ignored) + ". NPCs never go in the player list.", file=sys.stderr)


_DURATION_RE = re.compile(r"^(\d+)\s*([rmh])$", re.IGNORECASE)


def _duration_fields(text: str) -> "dict | None":
    """'3r' / '10m' / '1h' → the duration fields of a timed effect or condition."""
    m = _DURATION_RE.match((text or "").strip())
    if not m or int(m.group(1)) <= 0:
        return None
    n, unit = int(m.group(1)), m.group(2).lower()
    if unit == "r":
        return {"duration_type": "rounds", "duration_remaining": n}
    return {"duration_type": "minutes" if unit == "m" else "hours",
            "duration_seconds": n * (60 if unit == "m" else 3600), "started_at": time.time()}


def _condition_value(text: str):
    """'Poisoned' stays a name; 'Poisoned:3r' becomes a condition that ends by itself."""
    name, sep, tail = text.strip().rpartition(":")
    fields = _duration_fields(tail) if sep else None
    if not fields or not name.strip():
        return text.strip()
    return {"name": name.strip(), **fields}


def main() -> None:
    parser = argparse.ArgumentParser(description="Push stats to the DnD display server.")
    parser.add_argument("--json", metavar="JSON",
                        help="Full or partial stats JSON (top-level keys: players, turn_order)")
    parser.add_argument("--player", metavar="NAME",
                        help="Target player name for shorthand flags below")
    parser.add_argument("--hp", nargs=2, metavar=("CURRENT", "MAX"), type=int,
                        help="Update HP current and max (requires --player)")
    parser.add_argument("--temp-hp", metavar="N", type=int,
                        help="Set temp HP; use 0 to clear (requires --player)")
    parser.add_argument("--xp", nargs=2, metavar=("CURRENT", "NEXT"), type=int,
                        help="Update XP (requires --player)")
    parser.add_argument("--hit-dice-use", action="store_true",
                        help="Spend one hit die (requires --player)")
    parser.add_argument("--hit-dice-restore", metavar="N", type=int,
                        help="Restore N hit dice (requires --player)")
    parser.add_argument("--second-wind", metavar="BOOL",
                        help="Second Wind available: true or false (requires --player)")
    parser.add_argument("--conditions", metavar="LIST",
                        help="Comma-separated active conditions, full replace (requires --player); empty string clears all")
    parser.add_argument("--conditions-add", metavar="CONDITION[:DURATION]",
                        help="Add one condition without replacing others (requires --player); "
                             "'Poisoned:3r' / ':10m' / ':1h' ends by itself")
    parser.add_argument("--death-save", metavar="ACTION",
                        choices=["start", "success", "failure", "crit", "stable", "reset", "call"],
                        help="Death-save track of a PC at 0 HP (requires --player): failure / crit for damage "
                             "taken while down, stable for Spare the Dying or a Medicine check, success, "
                             "start, reset, call (outside a fight: offer the dying player their next roll)")
    parser.add_argument("--conditions-remove", metavar="CONDITION",
                        help="Remove one condition by name, case-insensitive (requires --player)")
    parser.add_argument("--concentrate", metavar="SPELL",
                        help="Spell being concentrated on (requires --player); empty string clears")
    parser.add_argument("--spell-slots", metavar="JSON",
                        help='Spell slots per level, full replace: {"1":{"used":1,"max":4},...} (requires --player)')
    parser.add_argument("--slot-use", metavar="LEVEL", type=int,
                        help="Expend one slot at the given level (requires --player)")
    parser.add_argument("--slot-restore", metavar="LEVEL", type=int,
                        help="Restore one slot at the given level (requires --player)")
    parser.add_argument("--inventory-add", metavar="ITEM",
                        help="Append one item to inventory (requires --player)")
    parser.add_argument("--inventory-remove", metavar="ITEM",
                        help="Remove one item from inventory by name, case-insensitive (requires --player)")
    parser.add_argument("--ability-scores", metavar="JSON",
                        help='Set ability scores: {"str":18,"dex":16,...} or {"str":{"score":18,"mod":"+4"},...} (requires --player)')
    parser.add_argument("--spells", metavar="JSON",
                        help='Set spells inside the sheet tab: {"cantrips":["Mending"],"level1":["Cure Wounds"],...} (requires --player)')
    parser.add_argument("--inspiration", metavar="BOOL",
                        help="Set Inspiration: true or false (requires --player)")
    parser.add_argument("--sheet", metavar="JSON",
                        help='Full character sheet data: {"attacks":[...],"spells":{...},"features":[...],"inventory":[...]} (requires --player)')
    parser.add_argument("--factions", metavar="JSON",
                        help='Party faction standings: [{"name":"Pale Court","standing":"Suspicious"},...]; [] clears')
    parser.add_argument("--quests", metavar="JSON",
                        help='Quest tracker: [{"name":"The Ward-Points","status":"resolved"},{"name":"Vedra Ceth","status":"threat"},...]; [] clears. Status values: active, threat, resolved, failed. '
                             'Optional detail shown when a quest is tapped: summary, giver, location, reward, deadline (strings), '
                             'objectives ([{"text":"...","done":false}]) and clues (["..."]) — only what the party knows')
    parser.add_argument("--turn-order", metavar="JSON",
                        help='Full turn order JSON: {"order":[...],"current":"Name","round":1}')
    parser.add_argument("--turn-current", metavar="NAME",
                        help="Advance the turn pointer to this combatant name")
    parser.add_argument("--turn-round", metavar="N", type=int,
                        help="Set the current round number")
    parser.add_argument("--turn-remove", metavar="NAME", action="append",
                        help="Take a creature that died out of the turn order (repeatable); "
                             "the pointer stays — move it on with --turn-current")
    parser.add_argument("--turn-clear", action="store_true",
                        help="Clear the turn order (combat ended)")
    parser.add_argument("--fight", metavar="NAME",
                        help="A split party fighting in two places: the --turn-* flags of this call are about this fight only")
    parser.add_argument("--who", metavar="A,B",
                        help="With --fight and --turn-order: the characters in it; only their players see its order")
    parser.add_argument("--replace-players", action="store_true",
                        help="Replace the entire player list (use on /dnd load to clear stale characters)")
    parser.add_argument("--clear", action="store_true",
                        help="Clear all text and stats on the display (token-aware; safe in LAN mode)")
    parser.add_argument("--world-time", metavar="JSON",
                        help='World time: {"date":"19 Ashveil 1312 AR","day_name":"Moonday","time":"morning","season":"Long Hollow","weather":"calm"}')
    parser.add_argument("--autorun-waiting", metavar="BOOL",
                        help="true = show autorun waiting indicator on display; false = hide it")
    parser.add_argument("--autorun-cycle", metavar="SECONDS", type=int,
                        help="Start autorun countdown: broadcast interval + current timestamp to display")
    parser.add_argument("--autorun-threshold", metavar="N", type=int,
                        help="Set min players needed to auto-fire (0 or omit to reset to player count)")
    parser.add_argument("--set-campaign", metavar="NAME",
                        help="Set the active campaign name (written to .campaign for dm_help.py). "
                             "Server auto-resolves ruleset from the campaign's state.md.")
    parser.add_argument("--scene", metavar="NAME",
                        help="Where the party is now — sets the display's background and music. "
                             "One of: tavern, city, castle, temple, forest, mountain, desert, swamp, "
                             "ocean, mine, cave, dungeon, ruins, crypt, fire, arcane, night")
    parser.add_argument("--ruleset", metavar="2014|2024",
                        help="Override the ruleset badge displayed in the sidebar. "
                             "Normally the server resolves this from the campaign on --set-campaign.")
    args = parser.parse_args()

    payload: dict = {}

    # ── Full JSON passthrough ──────────────────────────────────────────────────
    if args.json:
        try:
            payload = json.loads(args.json)
        except json.JSONDecodeError as e:
            print(f"Invalid JSON: {e}", file=sys.stderr)
            sys.exit(1)

    # ── Per-player shorthands ──────────────────────────────────────────────────
    _player_flags = (
        args.hp or args.temp_hp is not None or args.xp
        or args.second_wind is not None
        or args.conditions is not None or args.conditions_add or args.conditions_remove
        or args.death_save
        or args.concentrate is not None
        or args.spell_slots is not None or args.slot_use or args.slot_restore
        or args.hit_dice_use or args.hit_dice_restore
        or args.sheet is not None or args.inventory_add or args.inventory_remove
        or args.ability_scores is not None or args.spells is not None
        or args.inspiration is not None
    )
    if _player_flags:
        if not args.player:
            print("Per-player flags require --player NAME", file=sys.stderr)
            sys.exit(1)
        player_update: dict = {"name": args.player}
        if args.hp:
            player_update["hp"] = {"current": args.hp[0], "max": args.hp[1]}
        if args.temp_hp is not None:
            player_update["hp"] = player_update.get("hp") or {}
            player_update["hp"]["temp"] = args.temp_hp
        if args.xp:
            player_update["xp"] = {"current": args.xp[0], "next": args.xp[1]}
        if args.second_wind is not None:
            player_update["second_wind"] = args.second_wind.lower() == "true"
        if args.conditions is not None:
            player_update["conditions"] = (
                [c.strip() for c in args.conditions.split(",") if c.strip()]
                if args.conditions.strip() else []
            )
        if args.conditions_add:
            player_update["_conditions_add"] = _condition_value(args.conditions_add)
        if args.conditions_remove:
            player_update["_conditions_remove"] = args.conditions_remove
        if args.death_save:
            player_update["_death_save"] = args.death_save
        if args.concentrate is not None:
            player_update["concentration"] = args.concentrate.strip() or None
        if args.spell_slots is not None:
            try:
                player_update["spell_slots"] = json.loads(args.spell_slots)
            except json.JSONDecodeError as e:
                print(f"Invalid spell-slots JSON: {e}", file=sys.stderr)
                sys.exit(1)
        if args.slot_use:
            player_update["_slot_use"] = args.slot_use
        if args.slot_restore:
            player_update["_slot_restore"] = args.slot_restore
        if args.sheet is not None:
            try:
                player_update["sheet"] = json.loads(args.sheet)
            except json.JSONDecodeError as e:
                print(f"Invalid sheet JSON: {e}", file=sys.stderr)
                sys.exit(1)
        if args.ability_scores is not None:
            try:
                raw = json.loads(args.ability_scores)
                # Accept shorthand {str:18, dex:16, ...} and expand to {str:{score:18,mod:"+N"}}
                expanded: dict = {}
                for stat, val in raw.items():
                    if isinstance(val, int):
                        mod = (val - 10) // 2
                        expanded[stat] = {"score": val, "mod": f"+{mod}" if mod >= 0 else str(mod)}
                    else:
                        expanded[stat] = val
                player_update["ability_scores"] = expanded
            except json.JSONDecodeError as e:
                print(f"Invalid ability-scores JSON: {e}", file=sys.stderr)
                sys.exit(1)
        if args.spells is not None:
            try:
                spells_data = json.loads(args.spells)
                # Merge into sheet.spells — uses _sheet_patch key so server merges rather than replaces
                player_update["_sheet_spells"] = spells_data
            except json.JSONDecodeError as e:
                print(f"Invalid spells JSON: {e}", file=sys.stderr)
                sys.exit(1)
        if args.inspiration is not None:
            player_update["inspiration"] = args.inspiration.lower() in ("true", "1", "yes")
        if args.inventory_add:
            player_update["_inventory_add"] = args.inventory_add
        if args.inventory_remove:
            player_update["_inventory_remove"] = args.inventory_remove
        if args.hit_dice_use:
            player_update["_hd_use"] = 1
        if args.hit_dice_restore:
            player_update["_hd_restore"] = args.hit_dice_restore
        payload.setdefault("players", []).append(player_update)

    # ── Factions ───────────────────────────────────────────────────────────────
    if args.factions is not None:
        try:
            payload["factions"] = json.loads(args.factions)
        except json.JSONDecodeError as e:
            print(f"Invalid factions JSON: {e}", file=sys.stderr)
            sys.exit(1)

    # ── Quests ─────────────────────────────────────────────────────────────────
    if args.quests is not None:
        try:
            payload["quests"] = json.loads(args.quests)
        except json.JSONDecodeError as e:
            print(f"Invalid quests JSON: {e}", file=sys.stderr)
            sys.exit(1)

    # ── Turn order ─────────────────────────────────────────────────────────────
    if args.turn_order:
        try:
            payload["turn_order"] = json.loads(args.turn_order)
        except json.JSONDecodeError as e:
            print(f"Invalid turn-order JSON: {e}", file=sys.stderr)
            sys.exit(1)

    if args.turn_current:
        # Partial update: just advance the pointer
        payload["turn_order"] = {"current": args.turn_current}
        if args.turn_round:
            payload["turn_order"]["round"] = args.turn_round

    if args.turn_round and not args.turn_current:
        payload["turn_order"] = {"round": args.turn_round}

    if args.turn_remove:
        payload.setdefault("turn_order", {})
        if isinstance(payload["turn_order"], dict):
            payload["turn_order"]["remove"] = args.turn_remove

    if args.turn_clear:
        payload["turn_order"] = {"clear": True} if args.fight else None

    if args.fight or args.who:
        if not args.fight or not isinstance(payload.get("turn_order"), dict):
            print("--fight NAME goes with a --turn-* flag, and --who with --fight", file=sys.stderr)
            sys.exit(2)
        payload["turn_order"]["fight"] = args.fight.strip()
        if args.who:
            payload["turn_order"]["who"] = [w.strip() for w in args.who.split(",") if w.strip()]
        elif args.turn_order and not payload["turn_order"].get("who"):
            print("a new --fight needs --who \"A,B\": without it no player sees its order", file=sys.stderr)
            sys.exit(2)

    if isinstance(payload.get("turn_order"), dict):
        import turns
        try:
            payload["turn_order"] = turns.clean(payload["turn_order"])
        except ValueError as e:
            print(f"Invalid turn order: {e}. Nothing was sent.", file=sys.stderr)
            sys.exit(1)

    # ── Replace-players flag ───────────────────────────────────────────────────
    if args.replace_players:
        payload["replace_players"] = True

    # ── World time ─────────────────────────────────────────────────────────────
    if args.world_time:
        try:
            payload["world_time"] = json.loads(args.world_time)
        except json.JSONDecodeError as e:
            print(f"Invalid world-time JSON: {e}", file=sys.stderr)
            sys.exit(1)

    if args.autorun_waiting is not None:
        payload["autorun_waiting"] = args.autorun_waiting.lower() == "true"

    if args.autorun_cycle is not None:
        payload["autorun_cycle"] = {"interval": args.autorun_cycle, "ts": time.time()}

    if args.autorun_threshold is not None:
        # 0 = reset to auto (use player count); positive int = explicit minimum
        payload["autorun_threshold"] = args.autorun_threshold if args.autorun_threshold > 0 else None

    if args.set_campaign:
        payload["campaign"] = args.set_campaign

    if args.ruleset:
        rs = args.ruleset.strip()
        if rs not in ("2014", "2024"):
            print(f"--ruleset must be 2014 or 2024 (got {rs!r})", file=sys.stderr)
            sys.exit(2)
        payload["ruleset"] = rs

    # ── Scene (background + music) ─────────────────────────────────────────────
    if args.scene:
        _send(FLASK_URL.replace("/stats", "/scene"),
              json.dumps({"scene": args.scene.strip().lower()}).encode("utf-8"), _read_token())
        if not payload and not args.clear:
            return

    # ── Clear display ─────────────────────────────────────────────────────────
    if args.clear:
        _send(FLASK_URL.replace("/stats", "/clear"), b"", _read_token())
        if not payload:
            return

    if not payload:
        print("Nothing to push. Use --help for usage.", file=sys.stderr)
        return

    prev_turn = _saved_turn_order() if isinstance(payload.get("turn_order"), dict) else None
    _send(FLASK_URL, json.dumps(payload).encode("utf-8"), _read_token())
    if prev_turn is not None:
        _legendary_news(prev_turn, payload["turn_order"])


def _saved_turn_order() -> dict:
    """The turn order the display holds now (its stats.json), before this push moves it."""
    try:
        with open(rt("stats.json"), encoding="utf-8") as f:
            to = json.load(f).get("turn_order")
        return to if isinstance(to, dict) else {}
    except (OSError, ValueError, AttributeError):
        return {}


def _legendary_news(prev: dict, new: dict) -> None:
    """Legendary actions back, a legendary action due, a lair action on 20 (scripts/tracker.py). For the DM."""
    try:
        import media
        camp = media.active_campaign()
        if not camp:
            return
        import tracker
        import turns
        _turn, was, now = turns.merge(prev, new)
        for line in tracker.turn_news(camp, was, now):
            print(line)
    except Exception:
        pass


if __name__ == "__main__":
    main()
