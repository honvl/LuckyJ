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

``summary`` turns the two row files into ``analysis/early-discards-2026-12-18.json``, the numbers of the personal
guide's chapter 58 (``scripts/build_early_discards.py`` draws them):

- an *outside tile* is an honor or a terminal, an *inside tile* a 2 to 8; a tile is *loose* when it is a single
  honor, or a number with no neighbour beside it (a tile two away may be there);
- a discard is *rated low* when Mikiri gives it under 5%;
- a *quiet* decision is one with a closed hand, nobody in riichi and no other seat with two calls;
- the *head-to-head* is every quiet decision of turns 1 to 6 where the hand holds both a loose outside tile and a
  loose inside tile and one of the two goes: the share of times the outside one goes, one point per count of
  outside tiles in the hand, with a fitted curve (``fit_series`` of ``mine_safe_tile_timing.py``).

LuckyJ's logs and rows stay local; only aggregates made from these rows are published.
"""

from __future__ import annotations

import glob
import gzip
import json
import os
import sys
from collections import defaultdict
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


SUMMARY = ROOT / "analysis" / "early-discards-2026-12-18.json"
LOW = 0.05
BANDS = {"1-6": (1, 6), "7-12": (7, 12)}
OUTSIDE_KINDS = {"guest": ("guest wind",), "value": ("value honor",), "terminal": ("lone terminal", "gapped terminal")}
LOOSE_OUTSIDE = tuple(k for kinds in OUTSIDE_KINDS.values() for k in kinds)
LOOSE_INSIDE = ("lone 2/8", "gapped 2/8", "lone 3-7", "gapped 3-7")
MIN_POINT = 150  # a count of outside tiles is drawn and fitted when the player has this many decisions there
WHO = ("you", "luckyj")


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


def head_to_head(rows: list[dict], key: str, outside: tuple) -> list[tuple[dict, int]]:
    """Quiet decisions holding a loose outside tile of these kinds and a loose inside tile, where one of the two goes."""
    out = []
    for r in rows:
        if not r["quiet"] or not (r["kinds"] & set(outside)) or not (r["kinds"] & set(LOOSE_INSIDE)):
            continue
        kind = r[key]["kind"]
        if kind in outside or kind in LOOSE_INSIDE:
            out.append((r, int(kind in outside)))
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


EXAMPLES = {
    "full": [("261116-4203", "South 1-0", 1), ("261119-c7d6", "East 3-0", 4), ("261104-f483", "East 2-0", 5)],
    "clean_before": [("261119-c7d6", "South 3-0", 2), ("261119-c7d6", "South 3-0", 3)],
    "clean": [("261119-c7d6", "South 3-0", t) for t in (4, 5, 6)],
    "clean_more": [("261119-2b07", "South 1-0", 5)],
    "late": [("261118-ce3b", "East 4-0", 9), ("261118-ce3b", "East 4-0", 10), ("261116-132d", "East 4-1", 10)],
}


def summary(you_path: str, lj_path: str) -> dict:
    rows = {"you": load_rows(you_path), "luckyj": load_rows(lj_path)}
    out = {"generated": "2026-12-18", "reviewer": "Mikiri, bot C (+30 / +15 / 0 / -45)", "low_means_under": LOW,
           "min_decisions_per_point": MIN_POINT,
           "samples": {w: {"games": len({r["g"] for r in rows[w]}), "discards": len(rows[w]),
                           "low": per100(sum(r["low"] for r in rows[w]), len(rows[w]))} for w in WHO},
           "bands": {}}
    for band in BANDS:
        sel = {w: [r for r in rows[w] if r["band"] == band] for w in WHO}
        quiet = {w: [r for r in sel[w] if r["quiet"]] for w in WHO}
        b = {"discards": {w: len(sel[w]) for w in WHO}, "quiet": {w: len(quiet[w]) for w in WHO},
             "low": {w: per100(sum(r["low"] for r in sel[w]), len(sel[w])) for w in WHO}}
        # speed: does the discard leave the most tiles at the fewest steps from tenpai?
        widest = lambda r, key: [r[key]["sh"], r[key]["uk"]] == r["best"]
        b["widest"] = {"you": per100(sum(widest(r, "x") for r in sel["you"]), len(sel["you"])),
                       "luckyj": per100(sum(widest(r, "x") for r in sel["luckyj"]), len(sel["luckyj"])),
                       "mikiri": per100(sum(widest(r, "y") for r in sel["you"]), len(sel["you"]))}
        b["a_step_slower"] = {"you": per100(sum(r["x"]["sh"] > r["best"][0] for r in sel["you"]), len(sel["you"])),
                              "luckyj": per100(sum(r["x"]["sh"] > r["best"][0] for r in sel["luckyj"]), len(sel["luckyj"])),
                              "mikiri": per100(sum(r["y"]["sh"] > r["best"][0] for r in sel["you"]), len(sel["you"]))}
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
        # the head-to-head, pooled over every count, by which outside tile
        b["head_to_head"] = {}
        for name, kinds in {"any": LOOSE_OUTSIDE, **OUTSIDE_KINDS}.items():
            mine, theirs = head_to_head(quiet["you"], "x", kinds), head_to_head(quiet["luckyj"], "x", kinds)
            model = head_to_head(quiet["you"], "y", kinds)
            b["head_to_head"][name] = {"you": per100(sum(h for _, h in mine), len(mine)), "you_n": len(mine),
                                       "luckyj": per100(sum(h for _, h in theirs), len(theirs)), "luckyj_n": len(theirs),
                                       "mikiri": per100(sum(h for _, h in model), len(model)), "mikiri_n": len(model)}
        out["bands"][band] = b

    early = {w: [r for r in rows[w] if r["band"] == "1-6" and r["quiet"]] for w in WHO}
    # one point per count of outside tiles: which of the two loose tiles goes
    out["by_count"] = {}
    for name, kinds in {"any": LOOSE_OUTSIDE, **OUTSIDE_KINDS}.items():
        out["by_count"][name] = count_curves({
            "you": [(r["outside"], h) for r, h in head_to_head(early["you"], "x", kinds)],
            "luckyj": [(r["outside"], h) for r, h in head_to_head(early["luckyj"], "x", kinds)],
            "mikiri": [(r["outside"], h) for r, h in head_to_head(early["you"], "y", kinds)],
        }, "you")
    # one point per count: the low-rated discards of each direction, per 100 quiet discards
    # (a hand with no outside tile can go neither way, so the counts start at one)
    out["low_by_count"] = {d: count_curves({w: [(r["outside"], int(r["low"] and direction(r) == d)) for r in early[w] if r["outside"]]
                                            for w in WHO}, "you") for d in ("threw_outside", "kept_outside")}
    # the same head-to-head by how far the hand is from tenpai, in hands with six or more outside tiles
    full = {w: [r for r in early[w] if r["outside"] >= 6] for w in WHO}
    out["full_hands_by_distance"] = []
    for away in range(1, 6):
        cell = {"away": away}
        for name, pairs in (("you", head_to_head([r for r in full["you"] if r["best"][0] == away], "x", LOOSE_OUTSIDE)),
                            ("luckyj", head_to_head([r for r in full["luckyj"] if r["best"][0] == away], "x", LOOSE_OUTSIDE)),
                            ("mikiri", head_to_head([r for r in full["you"] if r["best"][0] == away], "y", LOOSE_OUTSIDE))):
            cell[name] = per100(sum(h for _, h in pairs), len(pairs))
            cell[name + "_n"] = len(pairs)
        out["full_hands_by_distance"].append(cell)
    # what the low-rated discards at the two ends were
    group = lambda k: ("value honor" if k == "value honor" else "guest wind" if k == "guest wind" else
                       "lone terminal" if k == "lone terminal" else "terminal in a shape" if k.endswith("terminal") else "other")
    clean = {w: [r for r in early[w] if r["outside"] <= 2] for w in WHO}
    out["ends"] = {
        "full": {"min_outside": 6, "decisions": {w: len(full[w]) for w in WHO},
                 "threw_outside_low": {w: per100(sum(r["low"] and direction(r) == "threw_outside" for r in full[w]), len(full[w])) for w in WHO},
                 "your_tile": {g: {w: per100(sum(r["low"] and direction(r) == "threw_outside" and group(r["x"]["kind"]) == g for r in full[w]), len(full[w]))
                                   for w in WHO} for g in ("value honor", "guest wind", "lone terminal", "terminal in a shape")},
                 "wider_or_level_share": {w: per100(sum(efficiency(r) in ("wider", "level") for r in full[w] if r["low"] and direction(r) == "threw_outside"),
                                                    sum(1 for r in full[w] if r["low"] and direction(r) == "threw_outside")) for w in WHO}},
        "clean": {"max_outside": 2, "decisions": {w: len(clean[w]) for w in WHO},
                  "kept_outside_low": {w: per100(sum(r["low"] and direction(r) == "kept_outside" for r in clean[w]), len(clean[w])) for w in WHO},
                  "mikiri_tile": {g: {w: per100(sum(r["low"] and direction(r) == "kept_outside" and group(r["y"]["kind"]) == g for r in clean[w]), len(clean[w]))
                                      for w in WHO} for g in ("value honor", "guest wind", "lone terminal", "terminal in a shape")}},
    }
    # a loose dora: how often it is the tile thrown when the hand holds one (quiet decisions; red fives left out)
    loose = set(LOOSE_OUTSIDE + LOOSE_INSIDE)

    def loose_doras(r: dict) -> set[str]:
        hand = r["hand"].split()
        counts = [hand.count(t) for t in TILES]
        return {d for d in r["doras"] if counts[TILES.index(d)] == 1 and tile_kind(counts, TILES.index(d), r["sw"], r["rw"]) in loose}

    out["loose_dora"] = {}
    for band in BANDS:
        cell = {}
        for name, w, key in (("you", "you", "x"), ("luckyj", "luckyj", "x"), ("mikiri", "you", "y")):
            held = [(r, loose_doras(r)) for r in rows[w] if r["band"] == band and r["quiet"]]
            held = [(r, d) for r, d in held if d]
            cell[name] = per100(sum(1 for r, d in held if r[key]["t"] in d), len(held))
            cell[name + "_n"] = len(held)
        out["loose_dora"][band] = cell
    out["examples"] = {name: [example(rows["you"], *spot) for spot in spots] for name, spots in EXAMPLES.items()}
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
