#!/usr/bin/env python3
"""In what order the loose tiles leave a hand full of honors and terminals (personal guide, chapter 60).

Chapter 58 pooled the first six turns. This script takes the same rows (``scripts/mine_early_discards.py you`` and
``luckyj``) and splits the choice by the turn, by whether the guest wind was just drawn, and by the hand's plan:

- the *hands* are closed, at a quiet table, in turns 1 to 6, with five or more outside tiles, three or more away from
  tenpai, holding a loose inside tile;
- a *half-flush hand* has 11 or more of its 14 tiles in one suit and the honors together; every other hand is *ordinary*;
- an *honor pair* is two or more of a value honor;
- each share is a head-to-head: the hand holds both kinds of loose tile, one of the two goes, and the share is how often
  it is the inside one. Mikiri's share is its first choice on the player's own hands.

    .venv/bin/python scripts/mine_outside_order.py YOU.jsonl LUCKYJ.jsonl

writes ``analysis/outside-order-2026-12-22.json``; ``scripts/build_outside_order.py`` draws the chapter from it.
LuckyJ's rows stay local; only these totals are published.
"""

from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import mine_early_discards as early  # noqa: E402

OUT = ROOT / "analysis" / "outside-order-2026-12-22.json"
MIN_OUTSIDE, MIN_AWAY, FLUSH = 5, 3, 11
MIN_POINT = 50  # a line is drawn and fitted over the turns where it has this many decisions
SERIES = (("you", "you", "x"), ("luckyj", "luckyj", "x"), ("mikiri", "you", "y"))

# (game, round, turns): the player's own hands the chapter walks through
EXAMPLES = {
    "ordinary": ("260920-900a", "South 3-1", (1, 2, 3, 4)),
    "pair_after": ("261103-2a23", "East 1-0", (1, 2, 3)),
    "pair_first": ("261026-eda6", "East 4-0", (1,)),
    "pair_seat": ("261119-2b07", "South 2-0", (1,)),
    "flush": ("261117-cfbd", "East 3-0", (1, 2, 3, 4)),
    "drawn": ("261010-1650", "East 3-1", (2, 3, 4)),
    "honors": ("261116-d1d5", "South 2-0", (1, 2, 3, 4, 5)),
}


def group(kind: str) -> str:
    if kind == "guest wind":
        return "guest"
    if kind == "value honor":
        return "value"
    if kind in early.OUTSIDE_KINDS["terminal"]:
        return "terminal"
    return "inside" if kind in early.LOOSE_INSIDE else "other"


def add_features(rows: list[dict]) -> None:
    hands = defaultdict(dict)
    for r in rows:
        counts = [0] * 34
        for t in r["hand"].split():
            counts[early.TILES.index(t)] += 1
        kinds = {t: early.tile_kind(counts, t, r["sw"], r["rw"]) for t in range(34) if counts[t]}
        r["held"] = Counter(group(k) for k in kinds.values())
        r["guests"] = {early.TILES[t] for t, k in kinds.items() if k == "guest wind"}
        r["pair"] = any(counts[t] >= 2 and (t >= 31 or t - 27 in (r["sw"], r["rw"])) for t in range(27, 34))
        r["flush"] = max(sum(counts[a:a + 9]) for a in (0, 9, 18)) + sum(counts[27:]) >= FLUSH
        hands[(r["g"], r["h"])][r["turn"]] = r
    for turns in hands.values():
        for turn, r in turns.items():
            r["drawn"], before = None, turns.get(turn - 1)
            if before:
                old = Counter(before["hand"].split())
                old[before["x"]["t"]] -= 1
                new = [t for t, n in Counter(r["hand"].split()).items() if n > old[t]]
                r["drawn"] = new[0] if len(new) == 1 else None


def slow(r: dict) -> bool:
    return r["quiet"] and r["turn"] <= 6 and r["outside"] >= MIN_OUTSIDE and r["best"][0] >= MIN_AWAY and r["held"]["inside"] > 0


def inside_first(rows: dict, other: str, keep) -> dict:
    """How often the loose inside tile goes when it and a loose tile of the kind ``other`` are held and one goes."""
    out = {}
    for name, who, key in SERIES:
        gone = [group(r[key]["kind"]) for r in rows[who] if slow(r) and r["held"][other] and keep(r)]
        k, n = gone.count("inside"), gone.count("inside") + gone.count(other)
        out[name] = early.per100(k, n)
        out[name + "_k"], out[name + "_n"] = k, n
    return out


def curve(rows: dict, keep) -> dict:
    import mine_safe_tile_timing as timing
    cells = {t: inside_first(rows, "guest", lambda r, t=t: keep(r) and r["turn"] == t) for t in range(1, 7)}
    out = {"turns": {str(t): c for t, c in cells.items()}}
    for name, _, _ in SERIES:  # each line runs as far as its own decisions carry it
        last = max(t for t in cells if all(cells[u][name + "_n"] >= MIN_POINT for u in range(1, t + 1)))
        series = [{"turn": t, "lj_k": cells[t][name + "_k"], "lj_n": cells[t][name + "_n"]} for t in range(1, last + 1)]
        fit = timing.fit_series(series, "lj", 1, last)
        at = {round(t, 1): (p, a, b) for t, p, a, b in fit["grid"]}
        out[name] = {"last": last, "points": [[c["turn"], c["lj_k"], c["lj_n"]] for c in series], "df": fit["df"],
                     "grid": fit["grid"], "at": {str(t): list(at[float(t)]) for t in range(1, last + 1)}}
    return out


def first_discard(rows: dict) -> dict:
    """What the very first discard is, in ordinary hands that hold a guest wind and a loose inside tile."""
    out = {}
    for name, who, key in SERIES:
        gone = Counter(group(r[key]["kind"]) for r in rows[who] if slow(r) and r["turn"] == 1 and r["held"]["guest"] and not r["flush"])
        n = sum(gone.values())
        out[name] = {g: early.per100(gone[g], n) for g in ("guest", "terminal", "value", "inside", "other")} | {"n": n}
    return out


def followed(rows: dict) -> dict:
    """The ordinary hands of ``first_discard``, followed until the first loose inside tile goes (or turn 6, a call or a threat)."""
    out = {}
    for who in ("you", "luckyj"):
        hands = defaultdict(dict)
        for r in rows[who]:
            hands[(r["g"], r["h"])][r["turn"]] = r
        n, turn_of, winds, held = 0, Counter(), Counter(), 0
        for turns in hands.values():
            r = turns.get(1)
            if not (r and slow(r) and r["held"]["guest"] and not r["flush"]):
                continue
            n += 1
            thrown = 0
            for t in range(1, 7):
                r = turns.get(t)
                if not r or not r["quiet"]:
                    break
                gone = group(r["x"]["kind"])
                thrown += gone == "guest"
                if gone == "inside":
                    turn_of[t] += 1
                    winds[thrown] += 1
                    held += r["held"]["guest"] > 0
                    break
        went = sum(turn_of.values())
        out[who] = {"hands": n, "inside_went": went, "turn": {str(t): turn_of[t] for t in range(1, 7)},
                    "winds_before": {str(w): winds[w] for w in sorted(winds)}, "a_wind_still_held": held}
    return out


def example(rows: list[dict], game: str, rnd: str, turn: int) -> dict:
    e = early.example(rows, game, rnd, turn)
    r = next(r for r in rows if r["g"] == e["game"] and r["round"] == rnd and r["turn"] == turn)
    return e | {"drawn": r["drawn"], "pair": r["pair"], "flush": r["flush"], "quiet": r["quiet"],
                "same": r["x"]["t"] == r["y"]["t"]}


def summary(you_path: str, lj_path: str) -> dict:
    rows = {"you": early.load_rows(you_path), "luckyj": early.load_rows(lj_path)}
    for who in rows:
        add_features(rows[who])
    ordinary = lambda r: not r["flush"]
    just_drawn = lambda r: r["drawn"] in r["guests"]
    one = lambda r, t: ordinary(r) and len(r["guests"]) == 1 and r["turn"] == t and r["drawn"] is not None
    no_wind = lambda r: ordinary(r) and not r["guests"]
    return {
        "generated": "2026-12-22", "reviewer": "Mikiri, bot C (+30 / +15 / 0 / -45)",
        "hands": {"min_outside": MIN_OUTSIDE, "min_away": MIN_AWAY, "flush_from": FLUSH, "min_decisions_per_point": MIN_POINT},
        "samples": {w: {"games": len({r["g"] for r in rows[w]}), "decisions": sum(map(slow, rows[w]))} for w in rows},
        "first_discard": first_discard(rows),
        "followed": followed(rows),
        "wind_by_turn": curve(rows, ordinary),
        "wind_on_turn_1": {
            "no_pair": inside_first(rows, "guest", lambda r: ordinary(r) and not r["pair"] and r["turn"] == 1),
            "pair": inside_first(rows, "guest", lambda r: ordinary(r) and r["pair"] and r["turn"] == 1),
            "flush": inside_first(rows, "guest", lambda r: r["flush"] and r["turn"] == 1)},
        "wind_drawn_or_held": {str(t): {"drawn": inside_first(rows, "guest", lambda r: one(r, t) and just_drawn(r)),
                                        "held": inside_first(rows, "guest", lambda r: one(r, t) and not just_drawn(r))} for t in (2, 3, 4)},
        "terminal_no_wind": {str(t): inside_first(rows, "terminal", lambda r: no_wind(r) and r["turn"] == t) for t in range(1, 5)},
        "value_no_wind": {name: {str(v): inside_first(rows, "value", lambda r: no_wind(r) and r["pair"] == pair and r["held"]["value"] == v)
                                 for v in (1, 2, 3)} for name, pair in (("no_pair", False), ("pair", True))},
        "examples": {name: [example(rows["you"], game, rnd, t) for t in turns] for name, (game, rnd, turns) in EXAMPLES.items()},
    }


if __name__ == "__main__":
    data = summary(sys.argv[1], sys.argv[2])
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(OUT.relative_to(ROOT))
