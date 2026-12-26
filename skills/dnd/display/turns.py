"""turns.py - the turn order, also when a split party fights in two places at once.

One fight is {"order": [...], "current": "Name", "round": 1, "init": {...}}.
Two or more keep one of those each in "fights", with a "name" and "who" (the
characters whose players see it); the top level mirrors the fight that moved
last, for the DM's and the table's screens.
"""

_OWN = ("order", "current", "round", "init")


def _same(a, b) -> bool:
    return str(a or "").strip().lower() == str(b or "").strip().lower()


def _has(fight: dict, name) -> bool:
    return any(_same(n, name) for n in fight.get("order") or [])


def fights(turn) -> list:
    """The separate fights of a turn order; empty when there is a single one."""
    return [f for f in turn.get("fights") or [] if isinstance(f, dict)] if isinstance(turn, dict) else []


def of(turn, character):
    """The fight this character is in: theirs when there are several, else the turn order itself."""
    several = fights(turn)
    if not several:
        return turn if isinstance(turn, dict) else None
    return next((f for f in several if any(_same(w, character) for w in f.get("who") or [])), None)


def _named(entry):
    """(name, initiative or None) of one entry of an order: "Mira", or {"name": "Mira", "initiative": 14}."""
    score = None
    if isinstance(entry, dict):
        score = next((entry[k] for k in ("initiative", "init", "total") if isinstance(entry.get(k), (int, float))), None)
        entry = entry.get("name")
    if not isinstance(entry, str) or not entry.strip():
        raise ValueError("every entry of the turn order needs a name")
    return entry.strip(), score


def clean(new):
    """A pushed turn order with plain names in it, whatever shape it came in.

    The screens print the entries as they are, so the combatants of
    `combat.py init` ({"name": …, "initiative": …}) became "[object Object]".
    Their scores go to "init" unless it was sent. Raises ValueError on an entry
    with no name.
    """
    if not isinstance(new, dict):
        return new
    out = dict(new)
    if isinstance(out.get("current"), dict):
        out["current"] = _named(out["current"])[0]
    if "order" in out:
        if not isinstance(out["order"], list):
            raise ValueError('"order" is a list of names')
        rows = [_named(e) for e in out["order"]]
        out["order"] = [name for name, _ in rows]
        scores = {name: score for name, score in rows if score is not None}
        if scores and "init" not in out:
            out["init"] = scores
    return out


def _target(prev, new):
    """The name of the fight an update is about, or None for the whole turn order."""
    if new.get("fight"):
        return str(new["fight"]).strip()
    several = fights(prev)
    if not several or "order" in new:
        return None
    last = next((f for f in several if _same(f.get("name"), prev.get("fight"))), several[0])
    if new.get("current") and not _has(last, new["current"]):
        last = next((f for f in several if _has(f, new["current"])), last)
    return last.get("name")


def merge(prev, new):
    """(turn order to keep, the fight before, the fight after) for an update sent by push_stats.py.

    The last two are what moved: the same fight before and after the update.
    """
    if not isinstance(new, dict):
        return None, prev, None
    prev = prev if isinstance(prev, dict) else {}
    name = _target(prev, new)
    if name is None:
        turn = dict(new) if "order" in new else {**prev, **new}
        return turn, prev, turn
    several = [dict(f) for f in fights(prev)]
    before = next((f for f in several if _same(f.get("name"), name)), None)
    if new.get("clear"):
        several = [f for f in several if f is not before]
        after = None
        shown = next((f for f in several if _same(f.get("name"), prev.get("fight"))), several[0] if several else None)
    else:
        sent = {k: new[k] for k in _OWN + ("who",) if k in new}
        after = {"name": name, "who": [], **({} if "order" in new else before or {}), **sent}
        if "who" not in sent and before:
            after["who"] = before.get("who") or []
        several = [after if f is before else f for f in several] if before else several + [after]
        shown = after
    if shown is None:
        return None, before, None
    turn = {k: shown[k] for k in _OWN if k in shown}
    return {**turn, "fight": shown.get("name"), "fights": several}, before, after
