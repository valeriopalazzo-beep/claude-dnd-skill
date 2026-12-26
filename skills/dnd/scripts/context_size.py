#!/usr/bin/env python3
"""How long the conversation is now, and whether a checkpoint is due.

Every tool call reads the whole conversation again, so a session that has grown
to 600k tokens costs four times one at 150k for the same turn. At a natural
break the DM runs this and, when it says `due`, runs `/dm:dnd checkpoint`
(SKILL.md -> *Long sessions*).

A resume with long campaign files can load 170k by itself: a fixed 200k would
ask for a checkpoint again a few turns later, and each one costs a save and
another resume. So the limit is 200k or 100k over what the game started from,
whichever is more. The start is the first `autorun_wait.py` of the conversation
(or the first call after a compaction); without one only the 200k count.

The size is the last model call's input (fresh + cache read + cache write),
taken from Claude Code's own transcript of this session: the file named by
CLAUDE_CODE_SESSION_ID under ~/.claude/projects (or CLAUDE_CONFIG_DIR), or the
newest transcript when that variable is missing.

Usage:
    context_size.py [--limit TOKENS] [--transcript FILE]
--limit sets a fixed limit instead.
Prints one line, e.g.  `context: 212k tokens — checkpoint due (limit 200k)`.
Exit code 0 always; 2 only when no transcript is found.
"""
import argparse
import json
import os
import pathlib
import re
import sys

DEFAULT_LIMIT = 200_000
GROWTH = 100_000            # room for play over what load/resume brought in
_WAIT_RE = re.compile(r"python3?\s+\S*autorun_wait\.py(?!\S*\s+--stop)")
TAIL_BYTES = 4 * 1024 * 1024


def find_transcript():
    base = pathlib.Path(os.environ.get("CLAUDE_CONFIG_DIR") or pathlib.Path.home() / ".claude") / "projects"
    sid = os.environ.get("CLAUDE_CODE_SESSION_ID", "").strip()
    if sid:
        hits = sorted(base.glob(f"*/{sid}.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True)
        if hits:
            return hits[0]
    files = sorted(base.glob("*/*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True)
    return files[0] if files else None


def _tokens(d):
    u = (d.get("message") or {}).get("usage") or {}
    return (u.get("input_tokens", 0) + u.get("cache_read_input_tokens", 0)
            + u.get("cache_creation_input_tokens", 0))


def start_context(path):
    """Input tokens when play began in this conversation, or None when it cannot be told."""
    start, compacted = None, False
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            if '"isCompactSummary"' in line:
                start, compacted = None, True
                continue
            if start is not None or '"usage"' not in line or not (compacted or "autorun_wait" in line):
                continue
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if d.get("type") != "assistant" or not _tokens(d):
                continue
            blocks = (d.get("message") or {}).get("content")
            commands = [str((b.get("input") or {}).get("command", "")) for b in blocks if isinstance(b, dict)] \
                if isinstance(blocks, list) else []
            if compacted or any(_WAIT_RE.search(c) for c in commands):
                start = _tokens(d)
    return start


def last_context(path):
    """Input tokens of the newest model call in the transcript, or None."""
    with open(path, "rb") as f:
        f.seek(0, os.SEEK_END)
        size = f.tell()
        f.seek(max(0, size - TAIL_BYTES))
        lines = f.read().decode("utf-8", errors="replace").splitlines()
    for line in reversed(lines):
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if d.get("type") != "assistant":
            continue
        total = _tokens(d)
        if total:
            return total
    return None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--limit", type=int,
                    help="tokens above which a checkpoint is due (default: 200000, or 100000 over the start of play)")
    ap.add_argument("--transcript", help="transcript file (default: this session's)")
    a = ap.parse_args(argv)
    path = pathlib.Path(a.transcript) if a.transcript else find_transcript()
    if not path or not path.exists():
        print("context: unknown — no transcript found")
        return 2
    n = last_context(path)
    if n is None:
        print("context: unknown — no model call in the transcript yet")
        return 0
    limit = a.limit if a.limit is not None else max(DEFAULT_LIMIT, (start_context(path) or 0) + GROWTH)
    verdict = "checkpoint due" if n > limit else "fine"
    print(f"context: {n // 1000}k tokens — {verdict} (limit {limit // 1000}k)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
