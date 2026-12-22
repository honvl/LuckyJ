#!/usr/bin/env python3
"""Why Mikiri rates early discards low: every discard of turns 1 to 12, with what it does to the hand.

For each discard decision (own turn, no riichi open, not in riichi) of the player's Jade-room games (the site's
replays, rated by Mikiri bot C) and of LuckyJ's own seat in its Tokujou games (rows of
``scripts/contrast/mortal_run.py --hero-only`` under the same bot), this writes one row with:

- the tile played and Mikiri's first choice, with their probabilities;
- for both: the hand's distance from tenpai after the cut (shanten) and the count of unseen tiles that bring it a
  step closer (acceptance), seen from the seat: own hand and calls, every discard, every call, the dora indicators;
- what kind of tile each is in this hand (value honor, guest wind, dora, isolated number, part of a shape, a pair);
- the table: turn, own calls, a riichi or a seat with two calls against it, the seat's place.

    .venv/bin/python scripts/mine_early_discards.py you  OUT.jsonl
    .venv/bin/python scripts/mine_early_discards.py luckyj OUT.jsonl LJ_ROWS.jsonl MANIFEST.json
    .venv/bin/python scripts/mine_early_discards.py summary YOU.jsonl LUCKYJ.jsonl

``summary`` turns the two row files into ``analysis/early-discards-2026-12-22.json``, the numbers of the personal
guide's chapter 58 (``scripts/build_early_discards.py`` draws them):

- an *outside tile* is an honor or a terminal, an *inside tile* a 2 to 8; a tile is *loose* when it is a single
  honor, or a number with no neighbour beside it (a tile two away may be there);
- every hand is sorted once, by the outside tiles among its 14 tiles at the first discard (*dealt* five, six, ...),
  and keeps that label while its honors leave. The count still in the hand at a later turn is always called *left*.
  The first version of the chapter counted afresh at every discard and read the result as a count at the deal;
- a hand dealt 11 or more tiles in one suit and the honors is a *half-flush hand*, every other hand is *ordinary*;
- a *quiet* decision is one with a closed hand, nobody in riichi and no other seat with two calls;
- the *head-to-head* is every quiet decision of turns 1 to 6 where the hand holds a loose outside tile of the kind
  named and a loose inside tile and one of the two goes: how often it is the inside one;
- a discard is *rated low* when Mikiri gives it under 5%.

LuckyJ's logs and rows stay local; only aggregates made from these rows are published.
"""

from __future__ import annotations

import glob
import gzip
import json
import os
import sys
from collections import Counter, defaultdict
from functools import lru_cache
import multiprocessing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

TILES = [f"{n}{s}" for s in "mps" for n in range(1, 10)] + list("ESWNPFC")
RED = {"5mr": 4, "5pr": 13, "5sr": 22}
WINDS = "ESWN"
MJAI_DIR = os.path.expanduser("~/Downloads/mjlog_combined_local_mjai")
MAX_TURN = 12


def idx(pai: str) -> int:
    return RED[pai] if pai in RED else TILES.index(pai)


def dora_of(marker: str) -> int:
    m = idx(marker)
    if m < 27:
        return m // 9 * 9 + (m % 9 + 1) % 9
    if m < 31:
        return 27 + (m - 27 + 1) % 4
    return 31 + (m - 31 + 1) % 3


_SHANTEN = None


@lru_cache(maxsize=400000)
def shanten(counts: tuple, closed: bool) -> int:
    global _SHANTEN
    if _SHANTEN is None:
        from mahjong.shanten import Shanten
        _SHANTEN = Shanten()
    return int(_SHANTEN.calculate_shanten(list(counts), use_chiitoitsu=closed, use_kokushi=closed))


def after_cut(hand: list[int], cut: int, seen: list[int], closed: bool) -> tuple[int, int, int]:
    """(shanten, acceptance in unseen tiles, acceptance in tile kinds) after cutting one copy of ``cut``."""
    h = list(hand)
    h[cut] -= 1
    base = shanten(tuple(h), closed)
    tiles = kinds = 0
    for t in range(34):
        if h[t] >= 4:
            continue
        h[t] += 1
        if shanten(tuple(h), closed) < base:
            left = 4 - seen[t]
            if left > 0:
                tiles += left
                kinds += 1
        h[t] -= 1
    return base, tiles, kinds


def tile_kind(hand: list[int], t: int, seat_wind: int, round_wind: int) -> str:
    """What the tile is in this hand, before the cut."""
    n = hand[t]
    if t >= 27:
        value = t >= 31 or t - 27 == seat_wind or t - 27 == round_wind
        if n >= 3:
            return "honor triplet"
        if n == 2:
            return "value pair" if value else "guest pair"
        return "value honor" if value else "guest wind"
    if n >= 3:
        return "number triplet"
    if n == 2:
        return "number pair"
    r, base = t % 9, t // 9 * 9
    d1 = any(hand[base + r + d] > 0 for d in (-1, 1) if 0 <= r + d <= 8)
    d2 = any(hand[base + r + d] > 0 for d in (-2, 2) if 0 <= r + d <= 8)
    end = "terminal" if r in (0, 8) else "2/8" if r in (1, 7) else "3-7"
    if d1:
        return f"joined {end}"  # touches a neighbour: part of a run or a side/edge wait
    if d2:
        return f"gapped {end}"  # one apart: a closed wait
    return f"lone {end}"


def describe(hand, akas, melds, seen, doras, seat_wind, round_wind, played, top):
    """Features of one decision. ``played``/``top`` are action ids 0..36."""
    closed = melds == 0
    out = {}
    cache = {}
    best_sh, best_uk = 9, -1
    for t in range(34):
        if hand[t] == 0:
            continue
        cache[t] = after_cut(hand, t, seen, closed)
        sh, uk, _ = cache[t]
        if sh < best_sh or (sh == best_sh and uk > best_uk):
            best_sh, best_uk = sh, uk
    out["best"] = [best_sh, best_uk]
    out["cands"] = {TILES[t]: [v[0], v[1]] for t, v in cache.items()}
    for name, a in (("x", played), ("y", top)):
        t = a if a < 34 else (4, 13, 22)[a - 34]
        if t not in cache:
            return None
        sh, uk, kinds = cache[t]
        red = a >= 34 or (t in (4, 13, 22) and hand[t] == 1 and akas[(4, 13, 22).index(t)])
        out[name] = {"t": TILES[t], "sh": sh, "uk": uk, "kinds": kinds, "kind": tile_kind(hand, t, seat_wind, round_wind),
                     "dora": int(t in doras) + int(bool(red)), "seen": seen[t] - hand[t]}
    return out


class Table:
    """What the seat can see, from the mjai events."""

    def __init__(self, hero: int):
        import libriichi
        self.hero = hero
        self.state = libriichi.state.PlayerState(hero)

    def start(self, ev):
        self.seen = [0] * 34
        self.doras = [dora_of(ev["dora_marker"])]
        self.seen[idx(ev["dora_marker"])] += 1
        self.oya = ev["oya"]
        self.round_wind = WINDS.index(ev["bakaze"])
        self.kyoku = ev["kyoku"]
        self.scores = ev["scores"]
        self.riichi = set()
        self.melds = [0, 0, 0, 0]
        self.discards = 0
        self.own_riichi = False

    def update(self, ev):
        typ, actor = ev["type"], ev.get("actor")
        if typ == "start_kyoku":
            self.start(ev)
        elif typ == "dahai":
            self.seen[idx(ev["pai"])] += 1
        elif typ in ("chi", "pon", "daiminkan"):
            self.melds[actor] += 1
            if actor != self.hero:
                for p in ev["consumed"]:
                    self.seen[idx(p)] += 1
        elif typ == "ankan" and actor != self.hero:
            for p in ev["consumed"]:
                self.seen[idx(p)] += 1
        elif typ == "kakan" and actor != self.hero:
            self.seen[idx(ev["pai"])] += 1
        elif typ == "dora":
            self.doras.append(dora_of(ev["dora_marker"]))
            self.seen[idx(ev["dora_marker"])] += 1
        elif typ == "reach":
            if actor == self.hero:
                self.own_riichi = True
            else:
                self.riichi.add(actor)
        self.state.update(json.dumps(ev, ensure_ascii=False))

    def row(self, played: int, probs: dict[int, float]):
        """The decision the seat faces now (14 tiles in hand, or after a call), or None when out of scope."""
        turn = self.discards + 1
        if turn > MAX_TURN or self.own_riichi or 37 in probs:
            return None
        hand = list(self.state.tehai)
        own_melds = self.melds[self.hero] + len(self.state.ankans)
        seen = list(self.seen)
        for t in range(34):
            seen[t] += hand[t]
        top = max(probs, key=probs.get)
        if top >= 37 or played >= 37:
            return None
        d = describe(hand, list(self.state.akas_in_hand), own_melds, seen, self.doras,
                     (self.hero - self.oya) % 4, self.round_wind, played, top)
        if d is None:
            return None
        order = sorted(range(4), key=lambda s: (-self.scores[s], (s - self.oya) % 4))
        threat = 2 if self.riichi else (1 if any(m >= 2 for s, m in enumerate(self.melds) if s != self.hero) else 0)
        d.update({"turn": turn, "melds": own_melds, "threat": threat, "open_opp": sum(1 for s, m in enumerate(self.melds) if s != self.hero and m),
                  "place": order.index(self.hero) + 1, "dealer": int(self.hero == self.oya), "south": int(self.round_wind >= 1),
                  "p": round(probs.get(played, 0.0), 4), "ptop": round(probs[top], 4), "ndora": sum(hand[t] for t in set(self.doras)) + sum(self.state.akas_in_hand),
                  "hand": "".join(TILES[t] + " " for t in range(34) for _ in range(hand[t])).strip(),
                  "akas": [int(a) for a in self.state.akas_in_hand], "sw": (self.hero - self.oya) % 4, "rw": self.round_wind,
                  "doras": [TILES[t] for t in self.doras], "out": "".join(str(min(seen[t] - hand[t], 4)) for t in range(34)),
                  "pp": [[a, round(q, 4)] for a, q in sorted(probs.items(), key=lambda kv: -kv[1])[:5]]})
        return d


class OwnCalls:
    """Adds the seat's own called tiles to what it sees (libriichi's state does not expose them as tiles)."""

    @staticmethod
    def apply(table: Table, ev):
        if ev["type"] in ("chi", "pon", "daiminkan") and ev.get("actor") == table.hero:
            for p in ev["consumed"]:
                table.seen[idx(p)] += 1
        elif ev["type"] == "ankan" and ev.get("actor") == table.hero:
            for p in ev["consumed"]:
                table.seen[idx(p)] += 1
        elif ev["type"] == "kakan" and ev.get("actor") == table.hero:
            table.seen[idx(ev["pai"])] += 1


def action_id(name: str) -> int | None:
    if name in RED:
        return 34 + list(RED).index(name)
    return TILES.index(name) if name in TILES else None


def work_you(path: str) -> list[dict]:
    import build_replays as br
    game = json.loads(Path(path).read_text(encoding="utf-8"))
    if "Throne" in game["room"]:
        return []
    hero = game["hero"]
    rated = [{d["i"]: d for d in hand.get("ai", [])} for hand in game["hands"]]
    table = Table(hero)
    out = []
    for h, i, ev in br.mjai_events(game):
        typ, actor = ev["type"], ev.get("actor")
        if typ in ("start_game", "end_game"):
            table.state.update(json.dumps(ev))
            continue
        if typ in ("hora", "ryukyoku", "end_kyoku"):
            table.state.update(json.dumps(ev, ensure_ascii=False))
            continue
        table.update(ev)
        OwnCalls.apply(table, ev)
        d = rated[h].get(i) if h is not None and i is not None else None
        if d is not None and actor == hero and typ in ("tsumo", "chi", "pon"):
            probs = {}
            for name, p in d["p"]:
                a = 37 if name == "riichi" else action_id(name)
                if a is not None:
                    probs[a] = p
            played = action_id(d["you"])
            if played is not None and probs:
                row = table.row(played, probs)
                if row is not None:
                    row.update({"g": game["id"], "h": h, "i": i, "round": game["hands"][h].get("round", "")})
                    out.append(row)
        if typ == "dahai" and actor == hero:
            table.discards += 1
    return out


LJ_ROWS: dict[str, list[dict]] = {}


def work_luckyj(g: dict) -> tuple[list[dict], int, int]:
    uuid = g["uuid"].split("#")[0]
    rows = LJ_ROWS.get(uuid, [])
    log_id = json.load(open(ROOT / g["file"]))["title"][1]
    path = os.path.join(MJAI_DIR, log_id + ".json.gz")
    if not rows or not os.path.exists(path):
        return [], 0, len(rows)
    events = [json.loads(line) for line in gzip.open(path, "rt") if line.strip()]
    seat = g["hero_seat"]
    by_hand = defaultdict(list)
    for r in rows:
        if r["kind"] in ("discard", "draw_other", "reach_discard"):
            by_hand[r["li"]].append(r)
    table = Table(seat)
    out, li, matched = [], -1, 0
    for k, ev in enumerate(events):
        typ, actor = ev["type"], ev.get("actor")
        if typ in ("start_game", "end_game", "hora", "ryukyoku", "end_kyoku"):
            table.state.update(json.dumps(ev, ensure_ascii=False))
            continue
        if typ == "start_kyoku":
            li += 1
        table.update(ev)
        OwnCalls.apply(table, ev)
        if actor == seat and typ in ("tsumo", "chi", "pon", "reach"):
            nxt = next((e for e in events[k + 1:] if e.get("actor") == seat), None)
            queue = by_hand.get(li, [])
            if queue and nxt is not None:
                r = queue[0]
                if r["trig"] == typ and r["next"] == nxt["type"] and r["next_pai"] == nxt.get("pai"):
                    queue.pop(0)
                    matched += 1
                    if r["kind"] == "discard" and r["next"] == "dahai":
                        probs = {int(a): p for a, p in r["p"].items()}
                        played = action_id(r["next_pai"])
                        if played is not None and played in probs:
                            row = table.row(played, probs)
                            if row is not None:
                                row.update({"g": uuid, "h": li, "n": r["n"]})
                                out.append(row)
        if typ == "dahai" and actor == seat:
            table.discards += 1
    total = sum(1 for r in rows if r["kind"] in ("discard", "draw_other", "reach_discard"))
    return out, matched, total


SUMMARY = ROOT / "analysis" / "early-discards-2026-12-22.json"
LOW = 0.05
BANDS = {"1-6": (1, 6), "7-12": (7, 12)}
OUTSIDE_KINDS = {"guest": ("guest wind",), "value": ("value honor",), "terminal": ("lone terminal", "gapped terminal")}
LOOSE_OUTSIDE = tuple(k for kinds in OUTSIDE_KINDS.values() for k in kinds)
LOOSE_INSIDE = ("lone 2/8", "gapped 2/8", "lone 3-7", "gapped 3-7")
MIN_POINT = 150  # a count of outside tiles is drawn and fitted when the player has this many decisions there
MIN_TURN_POINT = 50  # a line over the turns runs as far as it has this many decisions
FLUSH = 11
WHO = ("you", "luckyj")
SERIES = (("you", "you", "x"), ("luckyj", "luckyj", "x"), ("mikiri", "you", "y"))  # Mikiri: its first choice on the player's hands


def is_outside(tile: str) -> bool:
    t = TILES.index(tile)
    return t >= 27 or t % 9 in (0, 8)


def load_rows(path: str) -> list[dict]:
    rows = []
    for line in open(path, encoding="utf-8"):
        r = json.loads(line)
        hand = [0] * 34
        for t in r["hand"].split():
            hand[TILES.index(t)] += 1
        r["kinds"] = {tile_kind(hand, t, r["sw"], r["rw"]) for t in range(34) if hand[t]}
        r["outside"] = sum(hand[t] for t in range(34) if t >= 27 or t % 9 in (0, 8))
        r["low"] = r["p"] < LOW
        r["quiet"] = not r["melds"] and not r["threat"]
        r["band"] = "1-6" if r["turn"] <= 6 else "7-12"
        r["xo"], r["yo"] = is_outside(r["x"]["t"]), is_outside(r["y"]["t"])
        rows.append(r)
    return rows


def per100(k: int, n: int) -> float:
    return round(100 * k / n, 2) if n else 0.0


def efficiency(r: dict) -> str:
    """The played tile against Mikiri's first choice, by what each leaves the hand."""
    x, y = r["x"], r["y"]
    if x["sh"] > y["sh"]:
        return "slower"
    if x["sh"] < y["sh"]:
        return "mikiri_steps_back"
    if x["uk"] < y["uk"]:
        return "narrower"
    return "wider" if x["uk"] > y["uk"] else "level"


def direction(r: dict) -> str:
    if r["xo"] and not r["yo"]:
        return "threw_outside"
    if r["yo"] and not r["xo"]:
        return "kept_outside"
    return "both_outside" if r["xo"] else "both_inside"


def group(kind: str) -> str:
    """The loose tile's kind: guest, value, terminal or inside; anything in a pair or a shape is ``other``."""
    for name, kinds in OUTSIDE_KINDS.items():
        if kind in kinds:
            return name
    return "inside" if kind in LOOSE_INSIDE else "other"


def follow_hands(rows: list[dict]) -> dict:
    """Give every row its hand's labels from the first discard, and what the hand holds now."""
    hands = defaultdict(dict)
    for r in rows:
        counts = [0] * 34
        for t in r["hand"].split():
            counts[TILES.index(t)] += 1
        kinds = {t: tile_kind(counts, t, r["sw"], r["rw"]) for t in range(34) if counts[t]}
        r["held"] = Counter(group(k) for k in kinds.values())
        r["guests"] = {TILES[t] for t, k in kinds.items() if k == "guest wind"}
        r["pair"] = any(counts[t] >= 2 and (t >= 31 or t - 27 in (r["sw"], r["rw"])) for t in range(27, 34))
        r["one_suit"] = max(sum(counts[a:a + 9]) for a in (0, 9, 18)) + sum(counts[27:]) >= FLUSH
        hands[(r["g"], r["h"])][r["turn"]] = r
    for turns in hands.values():
        first = turns.get(1)
        for turn, r in turns.items():
            r["dealt"] = first["outside"] if first else None
            r["flush"] = first["one_suit"] if first else None
            r["drawn"], before = None, turns.get(turn - 1)
            if before:
                old = Counter(before["hand"].split())
                old[before["x"]["t"]] -= 1
                new = [t for t, n in Counter(r["hand"].split()).items() if n > old[t]]
                r["drawn"] = new[0] if len(new) == 1 else None
    return hands


def head_to_head(rows: list[dict], key: str, outside: tuple = tuple(OUTSIDE_KINDS), keep=lambda r: True) -> list[tuple[dict, int]]:
    """Quiet decisions of turns 1 to 6 holding a loose tile of the kinds ``outside`` and a loose inside tile, where one of
    the two goes, with 1 when it is the inside one."""
    out = []
    for r in rows:
        if r["turn"] <= 6 and r["quiet"] and r["dealt"] is not None and r["held"]["inside"] and any(r["held"][o] for o in outside) and keep(r):
            gone = group(r[key]["kind"])
            if gone == "inside" or gone in outside:
                out.append((r, int(gone == "inside")))
    return out


def inside_first(rows: dict, outside: tuple = tuple(OUTSIDE_KINDS), keep=lambda r: True) -> dict:
    out = {}
    for name, who, key in SERIES:
        pairs = head_to_head(rows[who], key, outside, keep)
        out[name], out[name + "_k"], out[name + "_n"] = per100(sum(h for _, h in pairs), len(pairs)), sum(h for _, h in pairs), len(pairs)
    return out


def fit_counts(points: dict[int, list[int]], lo: int, hi: int) -> dict:
    import mine_safe_tile_timing as timing
    series = [{"turn": c, "lj_k": points[c][0], "lj_n": points[c][1]} for c in range(lo, hi + 1) if c in points]
    fit = timing.fit_series(series, "lj", lo, hi)
    at = {round(t, 1): (p, a, b) for t, p, a, b in fit["grid"]}
    return {"df": fit["df"], "grid": fit["grid"], "at": {str(c): list(at[float(c)]) for c in range(lo, hi + 1)}}


def count_curves(series: dict[str, list[tuple[int, int]]], anchor: str) -> dict:
    """One point per count of outside tiles for each series ((count, hit) pairs), fitted over the counts where the
    anchor series is thick enough."""
    tallies = {}
    for name, pairs in series.items():
        t = defaultdict(lambda: [0, 0])
        for count, hit in pairs:
            t[count][0] += hit
            t[count][1] += 1
        tallies[name] = t
    thick = sorted(c for c, (_, n) in tallies[anchor].items() if n >= MIN_POINT)
    lo, hi = thick[0], thick[-1]
    assert thick == list(range(lo, hi + 1))
    out = {"range": [lo, hi]}
    for name, t in tallies.items():
        out[name] = {"points": [[c, t[c][0], t[c][1]] for c in range(lo, hi + 1)], **fit_counts(t, lo, hi)}
    return out


def example(rows: list[dict], game: str, rnd: str, turn: int) -> dict:
    r = next(r for r in rows if r["g"].startswith(game) and r["round"] == rnd and r["turn"] == turn)
    acts = TILES + list(RED) + ["riichi"]
    hand = r["hand"].split()
    for suit, red in zip("mps", r["akas"]):  # the red five is shown as the red five
        if red:
            hand[hand.index("5" + suit)] = f"5{suit}r"
    pick = lambda key: (lambda t: t + "r" if t in ("5m", "5p", "5s") and hand.count(t) == 0 else t)(r[key]["t"])
    return {"game": r["g"], "round": rnd, "turn": turn, "hand": hand, "outside": r["outside"],
            "away": r["best"][0], "dora": r["doras"], "seat_wind": WINDS[r["sw"]], "round_wind": WINDS[r["rw"]],
            "you": pick("x"), "you_pct": round(100 * r["p"], 1), "you_tiles": r["x"]["uk"], "you_away": r["x"]["sh"],
            "mikiri": pick("y"), "mikiri_pct": round(100 * r["ptop"], 1), "mikiri_tiles": r["y"]["uk"], "mikiri_away": r["y"]["sh"],
            "top": [[acts[int(a)], round(100 * q, 1)] for a, q in r["pp"][:3]]}


EXAMPLES = {  # (game, round, turns): the player's own hands the chapter walks through
    "still_full": ("260921-4ddf", "East 4-0", (1, 2, 3, 4)),
    "down_to_five": ("260930-f511", "East 1-1", (1, 2, 3, 4)),
    "drawn": ("261010-1650", "East 3-1", (2, 3, 4)),
    "honors": ("261116-d1d5", "South 2-0", (1, 2, 3, 4, 5)),
    "pair_after": ("261103-2a23", "East 1-0", (1, 2, 3)),
    "pair_first": ("261026-eda6", "East 4-0", (1,)),
    "pair_seat": ("261119-2b07", "South 2-0", (1,)),
    "flush": ("261117-cfbd", "East 3-0", (1, 2, 3, 4)),
    "clean": ("261119-c7d6", "South 3-0", (4, 5, 6)),
    "clean_more": ("261119-2b07", "South 1-0", (5,)),
    "late": ("261116-132d", "East 4-1", (10,)),
    "late_dora": ("261118-ce3b", "East 4-0", (9, 10)),
}
DEALT = {"five": lambda r: r["dealt"] <= 5, "six": lambda r: r["dealt"] >= 6}  # five or fewer, six or more


def turn_curve(cells: dict[str, dict]) -> dict:
    """One point per turn for each series, fitted as far as the series has enough decisions."""
    import mine_safe_tile_timing as timing
    out = {}
    for name, _, _ in SERIES:
        last = max(t for t in range(1, 7) if all(cells[str(u)][name + "_n"] >= MIN_TURN_POINT for u in range(1, t + 1)))
        series = [{"turn": t, "lj_k": cells[str(t)][name + "_k"], "lj_n": cells[str(t)][name + "_n"]} for t in range(1, last + 1)]
        fit = timing.fit_series(series, "lj", 1, last)
        at = {round(t, 1): (p, a, b) for t, p, a, b in fit["grid"]}
        out[name] = {"last": last, "points": [[c["turn"], c["lj_k"], c["lj_n"]] for c in series], "df": fit["df"],
                     "grid": fit["grid"], "at": {str(t): list(at[float(t)]) for t in range(1, last + 1)}}
    return out


def left_or_dealt(rows: list[dict], key: str) -> dict:
    """Which count tells turns 2 to 4 apart better: the outside tiles left in the hand, or the ones dealt. The gain in
    log-likelihood of a logistic model over one that knows only the turn."""
    import numpy as np
    pairs = head_to_head(rows, key, keep=lambda r: 2 <= r["turn"] <= 4)
    y = np.array([h for _, h in pairs], float)

    def loglik(cols: tuple) -> float:
        x = np.array([[1, r["turn"] == 3, r["turn"] == 4, *(r[c] for c in cols)] for r, _ in pairs], float)
        b = np.zeros(x.shape[1])
        for _ in range(30):
            p = 1 / (1 + np.exp(-x @ b))
            b += np.linalg.solve((x * (p * (1 - p))[:, None]).T @ x, x.T @ (y - p))
        p = 1 / (1 + np.exp(-x @ b))
        return float((y * np.log(p) + (1 - y) * np.log(1 - p)).sum())

    base = loglik(())
    return {"n": len(pairs), "left": round(loglik(("outside",)) - base, 1), "dealt": round(loglik(("dealt",)) - base, 1),
            "both": round(loglik(("outside", "dealt")) - base, 1)}


def summary(you_path: str, lj_path: str) -> dict:
    rows = {"you": load_rows(you_path), "luckyj": load_rows(lj_path)}
    hands = {w: follow_hands(rows[w]) for w in WHO}
    out = {"generated": "2026-12-22", "reviewer": "Mikiri, bot C (+30 / +15 / 0 / -45)", "low_means_under": LOW,
           "min_decisions_per_point": MIN_POINT, "min_decisions_per_turn": MIN_TURN_POINT, "flush_from": FLUSH,
           "samples": {w: {"games": len({r["g"] for r in rows[w]}), "discards": len(rows[w]),
                           "low": per100(sum(r["low"] for r in rows[w]), len(rows[w]))} for w in WHO},
           "bands": {}}
    for band in BANDS:
        sel = {w: [r for r in rows[w] if r["band"] == band] for w in WHO}
        b = {"discards": {w: len(sel[w]) for w in WHO}, "quiet": {w: sum(r["quiet"] for r in sel[w]) for w in WHO},
             "low": {w: per100(sum(r["low"] for r in sel[w]), len(sel[w])) for w in WHO}}
        # speed: does the discard leave the most tiles at the fewest steps from tenpai?
        share = lambda test: {name: per100(sum(test(r, key) for r in sel[w]), len(sel[w])) for name, w, key in SERIES}
        b["widest"] = share(lambda r, key: [r[key]["sh"], r[key]["uk"]] == r["best"])
        b["a_step_slower"] = share(lambda r, key: r[key]["sh"] > r["best"][0])
        b["low_by_speed"] = {c: {w: per100(sum(r["low"] and efficiency(r) == c for r in sel[w]), len(sel[w])) for w in WHO}
                             for c in ("wider", "level", "narrower", "slower", "mikiri_steps_back")}
        b["low_by_tile"] = {d: {w: per100(sum(r["low"] and direction(r) == d for r in sel[w]), len(sel[w])) for w in WHO}
                            for d in ("threw_outside", "kept_outside", "both_outside", "both_inside")}
        gap = b["low"]["you"] - b["low"]["luckyj"]
        b["gap"] = round(gap, 2)
        b["gap_share_with_an_outside_tile"] = round(100 * sum(b["low_by_tile"][d]["you"] - b["low_by_tile"][d]["luckyj"]
                                                             for d in ("threw_outside", "kept_outside", "both_outside")) / gap, 1)
        b["gap_share_not_narrower"] = round(100 * sum(b["low_by_speed"][c]["you"] - b["low_by_speed"][c]["luckyj"]
                                                     for c in ("wider", "level")) / gap, 1)
        # which of a loose outside and a loose inside tile goes, over every hand: how often the outside one
        cell = {}
        for name, w, key in SERIES:
            gone = [group(r[key]["kind"]) for r in sel[w] if r["quiet"] and r["held"]["inside"] and any(r["held"][o] for o in OUTSIDE_KINDS)]
            gone = [g for g in gone if g != "other"]
            cell[name], cell[name + "_n"] = per100(sum(g != "inside" for g in gone), len(gone)), len(gone)
        b["outside_goes"] = cell
        out["bands"][band] = b

    # one point per count of outside tiles at the first discard, turns 1 to 6 together
    out["by_dealt"] = count_curves({name: [(r["dealt"], h) for r, h in head_to_head(rows[w], key)] for name, w, key in SERIES}, "you")
    # how the count falls: the mean left at each turn, and the share of hands that still have the number they need
    out["left"] = {w: {str(d): {str(t): round(sum(c) / len(c), 2) for t in range(1, 7)
                                if (c := [r["outside"] for r in rows[w] if r["dealt"] == d and r["turn"] == t and r["quiet"]])}
                       for d in range(4, 9)} for w in WHO}
    out["dealt_hands"] = {w: {k: sum(1 for ts in hands[w].values() if 1 in ts and test(ts[1])) for k, test in DEALT.items()} for w in WHO}
    out["by_left"] = {name: {str(t): inside_first(rows, keep=lambda r: r["turn"] == t and test(r["outside"])) for t in (2, 3, 4)}
                      for name, test in (("four", lambda n: n <= 4), ("five", lambda n: n == 5), ("six", lambda n: n >= 6))}
    out["left_or_dealt"] = {name: left_or_dealt(rows[w], key) for name, w, key in SERIES}
    # the order, in ordinary hands: what goes first, and the inside tile against each kind by turn
    out["first_discard"] = {}
    for deal, test in DEALT.items():
        out["first_discard"][deal] = {}
        for name, w, key in SERIES:
            gone = Counter(group(r[key]["kind"]) for r in rows[w] if r["turn"] == 1 and r["quiet"] and test(r) and not r["flush"]
                           and r["held"]["guest"] and r["held"]["inside"])
            n = sum(gone.values())
            out["first_discard"][deal][name] = {g: per100(gone[g], n) for g in ("guest", "terminal", "value", "inside", "other")} | {"n": n}
    out["by_turn"] = {deal: {kind: {str(t): inside_first(rows, (kind,), lambda r: test(r) and not r["flush"] and r["turn"] == t)
                                    for t in range(1, 7)} for kind in OUTSIDE_KINDS} for deal, test in DEALT.items()}
    out["wind_curve"] = turn_curve(out["by_turn"]["six"]["guest"])
    out["wind_by_left"] = {name: {str(t): inside_first(rows, ("guest",), lambda r: r["dealt"] >= 6 and not r["flush"] and r["turn"] == t and test(r["outside"]))
                                  for t in (3, 4)} for name, test in (("five", lambda n: n == 5), ("six", lambda n: n >= 6))}
    one = lambda r, t: r["dealt"] >= 6 and not r["flush"] and len(r["guests"]) == 1 and r["turn"] == t and r["drawn"] is not None
    out["wind_drawn_or_held"] = {str(t): {"drawn": inside_first(rows, ("guest",), lambda r: one(r, t) and r["drawn"] in r["guests"]),
                                          "held": inside_first(rows, ("guest",), lambda r: one(r, t) and r["drawn"] not in r["guests"])} for t in (2, 3)}
    # with no loose guest wind left: the inside tile against the lone value honors, by how many and whether one is paired
    lone = lambda pair, n, test: inside_first(rows, ("value",), lambda r: test(r) and not r["flush"] and not r["guests"]
                                              and r["pair"] == pair and r["held"]["value"] == n)
    out["value_no_wind"] = {"no_pair": {str(n): lone(False, n, DEALT["six"]) for n in (1, 2, 3)},
                            "pair_six": {str(n): lone(True, n, DEALT["six"]) for n in (1, 2)},
                            "pair_five": {str(n): lone(True, n, DEALT["five"]) for n in (1, 2)}}
    first = lambda keep: inside_first(rows, ("guest",), lambda r: r["turn"] == 1 and keep(r))
    out["wind_on_turn_1"] = {"no_pair": first(lambda r: not r["flush"] and not r["pair"]), "pair": first(lambda r: not r["flush"] and r["pair"]),
                             "flush": first(lambda r: r["flush"])}
    # hands dealt six or more, by how far they are from tenpai at the discard
    out["by_distance"] = [{"away": a} | inside_first(rows, keep=lambda r: r["dealt"] >= 6 and r["best"][0] == a) for a in range(1, 6)]
    # the low-rated discards of a hand with at most two outside tiles left
    clean = {w: [r for r in rows[w] if r["band"] == "1-6" and r["quiet"] and r["outside"] <= 2] for w in WHO}
    tile = lambda k: ("value honor" if k == "value honor" else "guest wind" if k == "guest wind" else
                      "lone terminal" if k == "lone terminal" else "terminal in a shape" if k.endswith("terminal") else "other")
    out["clean"] = {"max_left": 2, "decisions": {w: len(clean[w]) for w in WHO},
                    "kept_outside_low": {w: per100(sum(r["low"] and direction(r) == "kept_outside" for r in clean[w]), len(clean[w])) for w in WHO},
                    "mikiri_tile": {g: {w: per100(sum(r["low"] and direction(r) == "kept_outside" and tile(r["y"]["kind"]) == g for r in clean[w]), len(clean[w]))
                                        for w in WHO} for g in ("value honor", "guest wind", "lone terminal", "terminal in a shape")}}
    # a loose dora: how often it is the tile thrown when the hand holds one (quiet decisions; red fives left out)
    loose = set(LOOSE_OUTSIDE + LOOSE_INSIDE)

    def loose_doras(r: dict) -> set[str]:
        hand = r["hand"].split()
        counts = [hand.count(t) for t in TILES]
        return {d for d in r["doras"] if counts[TILES.index(d)] == 1 and tile_kind(counts, TILES.index(d), r["sw"], r["rw"]) in loose}

    out["loose_dora"] = {}
    for band in BANDS:
        cell = {}
        for name, w, key in SERIES:
            held = [(r, loose_doras(r)) for r in rows[w] if r["band"] == band and r["quiet"]]
            held = [(r, d) for r, d in held if d]
            cell[name] = per100(sum(1 for r, d in held if r[key]["t"] in d), len(held))
            cell[name + "_n"] = len(held)
        out["loose_dora"][band] = cell
    out["examples"] = {}
    for name, (game, rnd, turns) in EXAMPLES.items():
        spots = [r for r in rows["you"] if r["g"].startswith(game) and r["round"] == rnd]
        by_turn = {r["turn"]: r for r in spots}
        out["examples"][name] = [example(rows["you"], game, rnd, t) | {"dealt": by_turn[t]["dealt"], "drawn": by_turn[t]["drawn"],
                                 "same": by_turn[t]["x"]["t"] == by_turn[t]["y"]["t"]} for t in turns]
    return out


def main() -> None:
    if sys.argv[1] == "summary":
        data = summary(sys.argv[2], sys.argv[3])
        SUMMARY.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(SUMMARY.relative_to(ROOT))
        return
    who, outp = sys.argv[1], sys.argv[2]
    n = 0
    with open(outp, "w", encoding="utf-8") as f:
        if who == "you":
            paths = sorted(glob.glob(str(ROOT / "site" / "replays" / "2*.json")))
            with multiprocessing.get_context("fork").Pool(8) as pool:
                for rows in pool.imap_unordered(work_you, paths, chunksize=4):
                    for r in rows:
                        f.write(json.dumps(r, ensure_ascii=False) + "\n")
                        n += 1
        else:
            for line in open(sys.argv[3]):
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                LJ_ROWS.setdefault(r["g"], []).append(r)
            manifest = json.load(open(sys.argv[4]))
            matched = total = 0
            with multiprocessing.get_context("fork").Pool(8) as pool:  # forked workers share LJ_ROWS
                for rows, m, t in pool.imap_unordered(work_luckyj, manifest, chunksize=4):
                    matched += m
                    total += t
                    for r in rows:
                        f.write(json.dumps(r, ensure_ascii=False) + "\n")
                        n += 1
            print(f"matched {matched} of {total} of LuckyJ's own-turn rows")
    print(outp, n)


if __name__ == "__main__":
    main()
