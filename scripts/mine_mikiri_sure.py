#!/usr/bin/env python3
"""Where Mikiri is sure: every decision it rated, with the table around it, and how often the player follows.

Chapter 58 looked at the early discards. This script covers the rest: each own-turn decision (a discard, a riichi
or a kan on offer) and each call chance of the player's Jade-room games (the site's replays, rated by Mikiri bot C)
and of LuckyJ's own seat in its Tokujou games (rows of ``scripts/contrast/mortal_run.py --hero-only`` under the same
bot). One row per decision carries what the seat can see: the hand's distance from tenpai and its advancing tiles
after each possible cut, how dangerous each tile is against the seats in riichi, whether a seat with two calls has
thrown it, the calls on offer and what each does to the hand.

    .venv/bin/python scripts/mine_mikiri_sure.py you  OUT.jsonl
    .venv/bin/python scripts/mine_mikiri_sure.py luckyj OUT.jsonl LJ_ROWS.jsonl MANIFEST.json
    .venv/bin/python scripts/mine_mikiri_sure.py summary YOU.jsonl LUCKYJ.jsonl

``summary`` writes ``analysis/mikiri-sure-2026-12-19.json``, the numbers of the personal guide's chapter 59
(``scripts/build_mikiri_sure.py`` draws them). Its method: Mikiri is *sure* when it gives one side of a choice over
95%. A difference is kept when LuckyJ sides with Mikiri there and the player does not. Choices that repeat every turn
(staying in a hand, staying dama) are counted once per hand, at the first turn Mikiri is sure.

- a tile is *safe* when every seat in riichi has thrown it or let it pass; a *live* tile is none of: safe, a suji
  terminal, an honor with two copies in view;
- a *push spot*: the seat is not in riichi, another seat is, and every discard that keeps the hand's distance from
  tenpai is a live tile;
- a *value honor* is a dragon, the round wind or the seat's wind.

LuckyJ's logs and rows stay local; only aggregates made from these rows are published, with the player's own example
hands.
"""

from __future__ import annotations

import glob
import gzip
import json
import multiprocessing
import os
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import mine_early_discards as ed  # noqa: E402

TILES, idx, shanten = ed.TILES, ed.idx, ed.shanten
NAMES = {37: "riichi", 38: "chi-low", 39: "chi-mid", 40: "chi-high", 41: "pon", 42: "kan", 43: "win", 44: "draw", 45: "pass"}
IDS = {v: k for k, v in NAMES.items()}


def act_name(a: int) -> str:
    if a < 34:
        return TILES[a]
    if a < 37:
        return list(ed.RED)[a - 34]
    return NAMES[a]


def tile_of(a: int) -> int:
    return a if a < 34 else (4, 13, 22)[a - 34]


class Full(ed.Table):
    def start(self, ev):
        super().start(ev)
        self.river = [[] for _ in range(4)]
        self.safe = {}  # riichi seat -> set of tiles that passed it
        self.own_melds = []  # tiles of the seat's own calls
        self.riichi_turn = {}
        self.honba = ev["honba"]
        self.sticks = ev["kyotaku"]
        self.total_discards = 0

    def update(self, ev):
        typ, actor = ev["type"], ev.get("actor")
        super().update(ev)
        if typ == "dahai":
            t = idx(ev["pai"])
            self.river[actor].append(t)
            self.total_discards += 1
            for s in self.safe:
                self.safe[s].add(t)
        elif typ == "reach" and actor != self.hero:
            self.safe[actor] = set(self.river[actor])
            self.riichi_turn[actor] = len(self.river[actor]) + 1
        elif typ in ("chi", "pon", "daiminkan", "ankan") and actor == self.hero:
            self.own_melds.append([idx(p) for p in ev["consumed"]] + ([idx(ev["pai"])] if "pai" in ev else []))

    # --- danger of one tile against the seats in riichi -------------------------------------------------------
    def danger(self, t: int, out: list[int]) -> int:
        """0 safe against every riichi, 1 suji terminal or an honor seen twice, 2 suji middle / live honor /
        terminal with no suji, 3 a 2 to 8 with no suji. -1 when nobody is in riichi."""
        if not self.safe:
            return -1
        worst = 0
        for s, safe in self.safe.items():
            if t in safe:
                continue
            if t >= 27:
                lvl = 1 if out[t] >= 2 else 2
            else:
                n, base = t % 9, t // 9 * 9
                need = [n + d for d in (-3, 3) if 0 <= n + d <= 8]
                suji = all(base + m in safe for m in need)
                if n in (0, 8):
                    lvl = 1 if suji else 2
                else:
                    lvl = 2 if suji else 3
            worst = max(worst, lvl)
        return worst

    def common(self, hand, probs, played):
        own_melds = self.melds[self.hero] + len(self.state.ankans)
        seen = list(self.seen)
        for t in range(34):
            seen[t] += hand[t]
        out = [seen[t] - hand[t] for t in range(34)]
        order = sorted(range(4), key=lambda s: (-self.scores[s], (s - self.oya) % 4))
        sw = (self.hero - self.oya) % 4
        value = lambda t: t >= 31 or t - 27 == sw or t - 27 == self.round_wind  # noqa: E731
        meld_tiles = [t for m in self.own_melds for t in m]
        top = max(probs, key=probs.get)
        outside = sum(hand[t] for t in range(34) if t >= 27 or t % 9 in (0, 8))
        suit = [sum(hand[b:b + 9]) + sum(1 for t in meld_tiles if b <= t < b + 9) for b in (0, 9, 18)]
        honors = sum(hand[27:]) + sum(1 for t in meld_tiles if t >= 27)
        row = {
            "turn": self.discards + 1, "melds": own_melds, "nri": len(self.safe),
            "opp2": int(any(m >= 2 for s, m in enumerate(self.melds) if s != self.hero)),
            "oppm": max(m for s, m in enumerate(self.melds) if s != self.hero),
            "place": order.index(self.hero) + 1, "dealer": int(self.hero == self.oya), "rw": self.round_wind,
            "kyoku": self.kyoku, "sw": sw, "score": self.scores[self.hero],
            "scores": [self.scores[(self.hero + k) % 4] for k in range(4)],
            "ndora": sum(hand[t] for t in set(self.doras)) + sum(self.state.akas_in_hand) + sum(1 for t in meld_tiles if t in self.doras),
            "hand": " ".join(TILES[t] for t in range(34) for _ in range(hand[t])),
            "meldt": " | ".join(" ".join(TILES[t] for t in sorted(m)) for m in self.own_melds),
            "doras": [TILES[t] for t in self.doras], "akas": [int(a) for a in self.state.akas_in_hand],
            "yaku_set": int(any(value(t) and hand[t] >= 3 for t in range(27, 34)) or any(m[0] >= 27 and value(m[0]) for m in self.own_melds)),
            "value_pairs": sum(1 for t in range(27, 34) if value(t) and hand[t] == 2),
            "outside": outside, "meld_out": int(any(t >= 27 or t % 9 in (0, 8) for t in meld_tiles)),
            "flush": max(suit) + honors, "ntiles": sum(hand) + len(self.own_melds) * 3,
            "left": 70 - self.total_discards,  # rough count of the wall left
            "p": round(probs.get(played, 0.0), 4), "ptop": round(probs[top], 4),
            "you": act_name(played), "top": act_name(top),
            "pp": [[act_name(a), round(q, 4)] for a, q in sorted(probs.items(), key=lambda kv: -kv[1])[:6]],
        }
        return row, seen, out, own_melds

    def own_turn(self, played: int, probs: dict[int, float]):
        if self.own_riichi:
            return None
        hand = list(self.state.tehai)
        row, seen, out, own_melds = self.common(hand, probs, played)
        closed = own_melds == 0
        cuts = {}
        for t in range(34):
            if hand[t]:
                sh, uk, _ = ed.after_cut(hand, t, seen, closed)
                callers = [s for s, m in enumerate(self.melds) if s != self.hero and m >= 2]
                cs = -1 if not callers else int(all(t in self.river[s] for s in callers))
                cuts[t] = (sh, uk, self.danger(t, out), cs)
        best_sh = min(v[0] for v in cuts.values())
        row["sh"] = best_sh
        row["uk"] = max(v[1] for v in cuts.values() if v[0] == best_sh)
        row["nsafe"] = sum(1 for v in cuts.values() if v[2] == 0)
        row["cuts"] = {TILES[t]: list(v) for t, v in cuts.items()}
        top = max(probs, key=probs.get)
        if 37 in probs:
            row["cls"] = "riichi"
            row["p_riichi"] = round(probs[37], 4)
        elif played < 37 and top < 37:
            row["cls"] = "discard"
        else:
            row["cls"] = "other"
        sw = row["sw"]
        for name, a in (("x", played), ("y", top)):
            if a < 37:
                t = tile_of(a)
                if t not in cuts:
                    return None
                red = a >= 34
                row[name] = {"t": TILES[t], "sh": cuts[t][0], "uk": cuts[t][1], "dg": cuts[t][2], "cs": cuts[t][3],
                             "kind": ed.tile_kind(hand, t, sw, self.round_wind),
                             "dora": int(t in self.doras) + int(red), "out": out[t]}
        return row

    def call(self, played: int, probs: dict[int, float], pai: str, frm: int):
        hand = list(self.state.tehai)
        row, seen, out, own_melds = self.common(hand, probs, played)
        row["cls"] = "call"
        t = idx(pai)
        closed = own_melds == 0
        row["pai"] = pai
        row["from"] = (frm - self.hero) % 4
        sw = row["sw"]
        row["pai_value"] = int(t >= 31 or t - 27 == sw or t - 27 == self.round_wind)
        row["pai_dora"] = int(t in self.doras) + int(pai in ed.RED)
        row["pai_out"] = out[t]  # copies visible besides the hand, the one just thrown included
        # the hand as it stands
        sh0 = shanten(tuple(hand), closed)
        uk0 = 0
        h = list(hand)
        for u in range(34):
            if h[u] >= 4:
                continue
            h[u] += 1
            if shanten(tuple(h), closed) < sh0 and 4 - seen[u] > 0:
                uk0 += 4 - seen[u]
            h[u] -= 1
        row["sh"], row["uk"] = sh0, uk0
        row["p_pass"] = round(probs.get(45, 0.0), 4)
        opts = {}
        n = t % 9
        for a in probs:
            if a == 38:
                cons = [t + 1, t + 2]
            elif a == 39:
                cons = [t - 1, t + 1]
            elif a == 40:
                cons = [t - 2, t - 1]
            elif a == 41:
                cons = [t, t]
            else:
                continue
            h = list(hand)
            ok = True
            for c in cons:
                h[c] -= 1
                ok = ok and h[c] >= 0
            if not ok:
                continue
            best = (9, -1, 0)
            for d in range(34):
                if h[d] and not (a != 41 and d == t) :
                    sh, uk, _ = ed.after_cut(h, d, seen, False)
                    if (sh, -uk) < (best[0], -best[1]):
                        best = (sh, uk, self.danger(d, out))
            opts[NAMES[a]] = list(best)
        row["opts"] = opts
        return row


def work_you(path: str) -> list[dict]:
    import build_replays as br
    game = json.loads(Path(path).read_text(encoding="utf-8"))
    if "hands" not in game:
        return []
    hero = game["hero"]
    rated = [{d["i"]: d for d in hand.get("ai", [])} for hand in game["hands"]]
    table = Full(hero)
    out = []
    for h, i, ev in br.mjai_events(game):
        typ, actor = ev["type"], ev.get("actor")
        if typ in ("start_game", "end_game", "hora", "ryukyoku", "end_kyoku"):
            table.state.update(json.dumps(ev, ensure_ascii=False))
            continue
        table.update(ev)
        ed.OwnCalls.apply(table, ev)
        d = rated[h].get(i) if h is not None and i is not None else None
        if d is not None:
            probs = {}
            for name, p in d["p"]:
                a = IDS.get(name, ed.action_id(name))
                if a is not None:
                    probs[a] = p
            played = IDS.get(d["you"], ed.action_id(d["you"]))
            row = None
            if played is not None and probs:
                if actor == hero and typ in ("tsumo", "chi", "pon"):
                    row = table.own_turn(played, probs)
                    if row is not None:
                        row["trig"] = typ
                elif typ == "dahai" and actor != hero:
                    row = table.call(played, probs, ev["pai"], actor)
            if row is not None:
                row.update({"g": game["id"], "h": h, "i": i, "round": game["hands"][h].get("round", ""),
                            "room": "throne" if "Throne" in game["room"] else "jade", "date": game.get("date", ""),
                            "w": d.get("w")})
                out.append(row)
        if typ == "dahai" and actor == hero:
            table.discards += 1
    return out


LJ_ROWS: dict[str, list[dict]] = {}


def work_luckyj(g: dict):
    uuid = g["uuid"].split("#")[0]
    rows = LJ_ROWS.get(uuid, [])
    log_id = json.load(open(ROOT / g["file"]))["title"][1]
    path = os.path.join(ed.MJAI_DIR, log_id + ".json.gz")
    if not rows or not os.path.exists(path):
        return [], 0, len(rows)
    events = [json.loads(line) for line in gzip.open(path, "rt") if line.strip()]
    seat = g["hero_seat"]
    own, calls = defaultdict(list), defaultdict(list)
    for r in rows:
        (calls if r["kind"] == "call" else own)[r["li"]].append(r)
    table = Full(seat)
    out, li, matched = [], -1, 0
    for k, ev in enumerate(events):
        typ, actor = ev["type"], ev.get("actor")
        if typ in ("start_game", "end_game", "hora", "ryukyoku", "end_kyoku"):
            table.state.update(json.dumps(ev, ensure_ascii=False))
            continue
        if typ == "start_kyoku":
            li += 1
        table.update(ev)
        ed.OwnCalls.apply(table, ev)
        row = None
        if actor == seat and typ in ("tsumo", "chi", "pon", "reach"):
            nxt = next((e for e in events[k + 1:] if e.get("actor") == seat), None)
            queue = own.get(li, [])
            if queue and nxt is not None:
                r = queue[0]
                if r["trig"] == typ and r["next"] == nxt["type"] and r["next_pai"] == nxt.get("pai"):
                    queue.pop(0)
                    matched += 1
                    if typ != "reach":
                        probs = {int(a): p for a, p in r["p"].items()}
                        nt = r["next"]
                        played = (ed.action_id(r["next_pai"]) if nt == "dahai" else 37 if nt == "reach" else
                                  42 if nt in ("ankan", "kakan") else 43 if nt == "hora" else 44 if nt == "ryukyoku" else None)
                        if played is not None and played in probs:
                            row = table.own_turn(played, probs)
                            if row is not None:
                                row["trig"] = typ
        elif typ == "dahai" and actor != seat:
            queue = calls.get(li, [])
            if queue:
                r = queue[0]
                if r["from"] == actor and r["pai"] == ev["pai"]:
                    queue.pop(0)
                    matched += 1
                    probs = {int(a): p for a, p in r["p"].items()}
                    took = r["took"]
                    if took is None:
                        played = 45
                    elif took == "pon":
                        played = 41
                    elif took == "daiminkan":
                        played = 42
                    elif took == "hora":
                        played = 43
                    else:
                        cons = sorted(int(c[0]) for c in r["consumed"])
                        n = int(ev["pai"][0])
                        played = 38 if n < cons[0] else 40 if n > cons[1] else 39
                    if played in probs:
                        row = table.call(played, probs, ev["pai"], actor)
        if row is not None:
            row.update({"g": uuid, "h": li, "room": "tokujou"})
            out.append(row)
        if typ == "dahai" and actor == seat:
            table.discards += 1
    return out, matched, len(rows)


SUMMARY = ROOT / "analysis" / "mikiri-sure-2026-12-19.json"
SURE = 0.95
LOW = 0.05
SPLIT = "2026-10-01"  # the player's games before and since
MIN_HANDS = 5  # a count of safe tiles is drawn when the player has this many hands there
WHO = ("you", "luckyj")
HONORS = "ESWNPFC"
EXAMPLES = {  # the player's own hands shown in the chapter: (start of the game id, round, turn[, the tile offered])
    "push": [("261118-138a", "East 1-0", 9), ("261120-e396", "East 1-0", 10), ("261031-f8b5", "East 1-1", 13),
             ("261105-acf2", "East 1-0", 6)],
    "pon": [("261107-1359", "South 2-3", 5, "5m"), ("261107-1359", "South 2-3", 6, "1m"), ("261114-1c4f", "East 4-0", 2, "1s"),
            ("261113-7087", "East 1-0", 5, "W")],
    "pass": [("261104-5cff", "East 1-0", 2, "P"), ("261110-0b24", "East 3-2", 9, "E"), ("261110-f6b2", "East 1-0", 1, "S")],
}


def load(path: str, jade_only: bool) -> list[dict]:
    rows = []
    for line in open(path, encoding="utf-8"):
        r = json.loads(line)
        if not jade_only or r["room"] == "jade":
            rows.append(r)
    return rows


def base(tile: str) -> str:
    return tile[:2] if tile.endswith("r") else tile


def stays(r: dict, action: str):
    """Does this action keep the hand's distance from tenpai? None for a win, a kan or a drawn game."""
    if action == "riichi":
        return True
    if action in ("win", "kan", "draw"):
        return None
    cut = r["cuts"].get(base(action))
    return None if cut is None else cut[0] == r["sh"]


def push_spots(rows: list[dict], sh: int) -> list[dict]:
    out = []
    for r in rows:
        if r["cls"] not in ("discard", "riichi") or not r["nri"] or r["sh"] != sh:
            continue
        stay = stays(r, r["you"])
        if stay is None or min(v[2] for v in r["cuts"].values() if v[0] == sh) < 2:
            continue
        r["_stay"] = stay
        r["_pm"] = sum(q for a, q in r["pp"] if stays(r, a))
        out.append(r)
    return out


def first_per_hand(rows: list[dict]) -> list[dict]:
    seen, out = set(), []
    for r in sorted(rows, key=lambda r: (r["g"], r["h"], r["turn"])):
        if (r["g"], r["h"]) not in seen:
            seen.add((r["g"], r["h"]))
            out.append(r)
    return out


def kn(rows, hit) -> list[int]:
    rows = list(rows)
    return [sum(1 for r in rows if hit(r)), len(rows)]


def pct(pair: list[int]) -> float:
    return round(100 * pair[0] / pair[1], 1) if pair[1] else 0.0


def push_summary(rows: dict[str, list[dict]]) -> dict:
    out = {}
    stay = lambda r: r["_stay"]  # noqa: E731
    for name, sh in (("one_away", 1), ("tenpai", 0)):
        part = {}
        spots = {who: push_spots(rows[who], sh) for who in WHO}
        for who in WHO:
            sure = first_per_hand([r for r in spots[who] if r["_pm"] > SURE])
            fold = first_per_hand([r for r in spots[who] if r["_pm"] < 1 - SURE])
            d = {"turns": len(spots[who]), "sure_share": pct(kn(spots[who], lambda r: r["_pm"] > SURE)),
                 "fold_share": pct(kn(spots[who], lambda r: r["_pm"] < 1 - SURE)),
                 "sure_stay": kn(sure, stay), "sure_fold": kn(fold, stay),
                 "closed": kn([r for r in sure if not r["melds"]], stay), "open": kn([r for r in sure if r["melds"]], stay),
                 "no_suji": kn([r for r in sure if min(v[2] for v in r["cuts"].values() if v[0] == sh) == 3], stay)}
            by = defaultdict(lambda: [0, 0])
            for r in sure:
                by[r["nsafe"]][0] += int(r["_stay"])
                by[r["nsafe"]][1] += 1
            d["by_safe"] = [[c, by[c][0], by[c][1]] for c in sorted(by)]
            d["safe_2plus"] = kn([r for r in sure if r["nsafe"] >= 2], stay)
            if who == "you":
                d["before"] = kn([r for r in sure if r["date"] < SPLIT], stay)
                d["since"] = kn([r for r in sure if r["date"] >= SPLIT], stay)
            part[who] = d
        if name == "one_away":
            thick = [c for c, _, n in part["you"]["by_safe"] if n >= MIN_HANDS]
            lo, hi = thick[0], thick[-1]
            assert thick == list(range(lo, hi + 1))
            part["range"] = [lo, hi]
            for who in WHO:
                points = {c: [k, n] for c, k, n in part[who]["by_safe"] if lo <= c <= hi}
                part[who]["fit"] = ed.fit_counts(points, lo, hi)
                part[who]["points"] = [[c, k, n] for c, (k, n) in sorted(points.items())]
            pooled = spots["you"] + spots["luckyj"]
            band = lambda r: "8 or fewer" if r["uk"] <= 8 else "9 to 16" if r["uk"] <= 16 else "17 or more"  # noqa: E731
            part["mikiri_sure_by_acceptance"] = {b: pct(kn([r for r in pooled if band(r) == b], lambda r: r["_pm"] > SURE))
                                                 for b in ("8 or fewer", "9 to 16", "17 or more")}
            part["mikiri_sure_by_turn"] = {b: pct(kn([r for r in pooled if t(r)], lambda r: r["_pm"] > SURE))
                                           for b, t in (("8 or earlier", lambda r: r["turn"] <= 8),
                                                        ("9 to 12", lambda r: 9 <= r["turn"] <= 12),
                                                        ("13 or later", lambda r: r["turn"] >= 13))}
        out[name] = part
    return out


def call_chances(rows: list[dict]) -> list[dict]:
    """Call chances from a closed hand with nobody in riichi, a win on the tile left out."""
    return [r for r in rows if r["cls"] == "call" and r["opts"] and not r["melds"] and not r["nri"]
            and all(a != "win" for a, _ in r["pp"])]


def nearer(r: dict, option: str | None = None) -> bool:
    opts = [r["opts"][option]] if option else list(r["opts"].values())
    return min(o[0] for o in opts) < r["sh"]


def call_summary(rows: dict[str, list[dict]]) -> dict:
    out = {"pon_pair": {}, "honor_pon": {}, "any_call": {}}
    called = lambda r: r["you"] != "pass"  # noqa: E731
    ponned = lambda r: r["you"] == "pon"  # noqa: E731
    pooled = []
    for who in WHO:
        chances = call_chances(rows[who])
        # a pair of value honors in the hand, and a pon of another tile that brings the hand nearer
        pair = [r for r in chances if "pon" in r["opts"] and not r["pai_value"] and r["value_pairs"] and not r["yaku_set"]
                and nearer(r, "pon")]
        d = {"all": kn(pair, ponned), "mikiri": round(100 * sum(dict(r["pp"]).get("pon", 0.0) for r in pair) / len(pair), 1),
             "sure_call": kn([r for r in pair if dict(r["pp"]).get("pon", 0.0) > SURE], ponned)}
        if who == "you":
            d["before"] = kn([r for r in pair if r["date"] < SPLIT], ponned)
            d["since"] = kn([r for r in pair if r["date"] >= SPLIT], ponned)
        out["pon_pair"][who] = d
        # a pon of a value honor
        honor = [r for r in chances if "pon" in r["opts"] and r["pai_value"]]
        pooled += honor
        d = {"all": kn(honor, ponned), "mikiri": round(100 * (1 - sum(r["p_pass"] for r in honor) / len(honor)), 1),
             "sure_pass": kn([r for r in honor if r["p_pass"] > SURE], ponned),
             "sure_pass_share": pct(kn(honor, lambda r: r["p_pass"] > SURE)),
             "nearer": kn([r for r in honor if nearer(r, "pon")], ponned),
             "not_nearer": kn([r for r in honor if not nearer(r, "pon")], ponned)}
        if who == "you":
            d["sure_pass_before"] = kn([r for r in honor if r["p_pass"] > SURE and r["date"] < SPLIT], ponned)
            d["sure_pass_since"] = kn([r for r in honor if r["p_pass"] > SURE and r["date"] >= SPLIT], ponned)
        out["honor_pon"][who] = d
        # every call that brings the hand nearer
        adv = [r for r in chances if nearer(r)]
        out["any_call"][who] = {"sure_call": kn([r for r in adv if r["p_pass"] < 1 - SURE], called),
                                "sure_pass": kn([r for r in adv if r["p_pass"] > SURE], called)}
    share = lambda rs: pct(kn(rs, lambda r: r["p_pass"] > SURE))  # noqa: E731
    out["honor_pon"]["mikiri_sure_pass_share"] = {
        "nearer": share([r for r in pooled if nearer(r, "pon")]),
        "not_nearer": share([r for r in pooled if not nearer(r, "pon")]),
        "one_away": share([r for r in pooled if r["sh"] == 1]),
        "two_or_more_away": share([r for r in pooled if r["sh"] >= 2]),
        "turn_9_on": share([r for r in pooled if r["turn"] >= 9]),
        "turn_1_to_8": share([r for r in pooled if r["turn"] <= 8]),
        "south_fourth": share([r for r in pooled if r["rw"] == 1 and r["place"] == 4]),
        "two_dora": share([r for r in pooled if r["ndora"] >= 2]),
        "no_dora": share([r for r in pooled if r["ndora"] == 0]),
    }
    out["honor_pon"]["mikiri_calls"] = {
        "nearer": round(100 * (1 - sum(r["p_pass"] for r in pooled if nearer(r, "pon")) / sum(1 for r in pooled if nearer(r, "pon"))), 1),
        "not_nearer": round(100 * (1 - sum(r["p_pass"] for r in pooled if not nearer(r, "pon")) / sum(1 for r in pooled if not nearer(r, "pon"))), 1),
    }
    return out


def other_summary(rows: dict[str, list[dict]]) -> dict:
    out = {"callers": {}, "riichi": {}, "kan": {}, "open": {}}
    for who in WHO:
        rs = rows[who]
        # a seat with two calls, nobody in riichi, the hand closed
        quiet = [r for r in rs if r["cls"] == "discard" and not r["nri"] and r["opp2"] and not r["melds"]]
        gave = lambda r: r["p"] < LOW and r["x"]["cs"] == 1 and r["y"]["cs"] == 0  # noqa: E731
        d = {"discards": len(quiet), "low": pct(kn(quiet, lambda r: r["p"] < LOW)), "safe_for_live": kn(quiet, gave)}
        if who == "you":
            d["before"] = kn([r for r in quiet if r["date"] < SPLIT], gave)
            d["since"] = kn([r for r in quiet if r["date"] >= SPLIT], gave)
        out["callers"][who] = d
        # riichi or dama, once per hand
        hands = defaultdict(list)
        for r in rs:
            if r["cls"] == "riichi" and r["you"] not in ("win", "kan") and r["sh"] == 0:
                hands[(r["g"], r["h"])].append(r)
        sure = [v for v in hands.values() if any(r["p_riichi"] > SURE for r in v)]
        turns = [r for v in hands.values() for r in v if r["p_riichi"] > SURE]
        out["riichi"][who] = {"hands": kn(sure, lambda v: any(r["you"] == "riichi" for r in v)),
                              "turns": kn(turns, lambda r: r["you"] == "riichi")}
        # kans
        kans = []
        for r in rs:
            if r["cls"] in ("other", "riichi", "discard"):
                pk = dict(r["pp"]).get("kan")
                if pk is None and r["you"] != "kan":
                    continue
                hand = r["hand"].split()
                kans.append((r, r["p"] if pk is None else pk, any(hand.count(t) == 4 for t in set(hand))))
        out["kan"][who] = {
            "closed_sure": kn([r for r, pk, closed in kans if closed and pk > SURE], lambda r: r["you"] == "kan"),
            "added_made_low": kn([(r, pk) for r, pk, closed in kans if not closed and r["you"] == "kan"], lambda x: x[1] < LOW),
        }
        opened = [r for r in rs if r["cls"] == "discard" and r["melds"] and not r["nri"]]
        out["open"][who] = {"discards": len(opened), "low": pct(kn(opened, lambda r: r["p"] < LOW))}
    return out


def with_reds(hand: str, akas: list[int]) -> list[str]:
    tiles = hand.split()
    for red, flag in zip(("5m", "5p", "5s"), akas):
        if flag and red in tiles:
            tiles[tiles.index(red)] = red + "r"
    return tiles


def examples(you: list[dict]) -> dict:
    out = {}
    index = defaultdict(list)
    for r in you:
        index[(r["round"], r["turn"])].append(r)

    def find(prefix, rnd, turn, pai=None):
        hits = [r for r in index[(rnd, turn)] if r["g"].startswith(prefix) and (r["cls"] == "call") == (pai is not None)
                and (pai is None or r["pai"] == pai)]
        assert len(hits) == 1, (prefix, rnd, turn, pai, len(hits))
        return hits[0]

    for kind, picks in EXAMPLES.items():
        out[kind] = []
        for prefix, rnd, turn, *pai in picks:
            r = find(prefix, rnd, turn, *pai)
            e = {"game": r["g"], "round": rnd, "turn": turn, "date": r["date"], "hand": with_reds(r["hand"], r["akas"]),
                 "dealer": r["dealer"], "place": r["place"], "dora": r["doras"], "ndora": r["ndora"]}
            if kind == "push":
                assert r["sh"] == 1 and r["nri"] and not stays(r, r["you"]) and r["x"]["dg"] == 0
                top = r["pp"][0]
                assert stays(r, top[0]) and r["y"]["dg"] >= 2
                e.update({"you": r["you"], "mikiri": top[0], "mikiri_pct": round(100 * top[1], 1), "mikiri_tiles": r["y"]["uk"],
                          "you_away": r["x"]["sh"], "safe": r["nsafe"], "riichis": r["nri"]})
            else:
                pon = dict(r["pp"]).get("pon", 0.0)
                tiles = r["hand"].split()
                sw, rw = r["sw"], r["rw"]
                value = [t for t in HONORS if tiles.count(t) == 2 and (t in "PFC" or t == "ESWN"[sw] or t == "ESWN"[rw])]
                e.update({"event": r["i"], "pai": r["pai"], "you": r["you"], "pon_pct": round(100 * pon, 1),
                          "pass_pct": round(100 * r["p_pass"], 1), "away": r["sh"], "away_after": r["opts"]["pon"][0],
                          "value_pairs": value, "pairs": sum(1 for t in set(tiles) if tiles.count(t) == 2)})
                assert (kind == "pon") == (r["you"] == "pass")
            out[kind].append(e)
    return out


def summary(you_path: str, lj_path: str) -> dict:
    rows = {"you": load(you_path, True), "luckyj": load(lj_path, False)}
    data = {
        "note": "Chapter 59 of the personal guide. Mikiri is sure when it gives one side of a choice over 95%. "
                "[k, n] pairs are counts: k of n.",
        "sure": SURE, "low": LOW, "split": SPLIT,
        "samples": {who: {"games": len({r["g"] for r in rows[who]}), "decisions": len(rows[who])} for who in WHO},
        "push": push_summary(rows),
    }
    data.update(call_summary(rows))
    data.update(other_summary(rows))
    data["examples"] = examples(rows["you"])
    p, c = data["push"], data
    data["follow"] = [
        {"key": "push_one_away", "you": p["one_away"]["you"]["sure_stay"], "luckyj": p["one_away"]["luckyj"]["sure_stay"]},
        {"key": "push_tenpai", "you": p["tenpai"]["you"]["sure_stay"], "luckyj": p["tenpai"]["luckyj"]["sure_stay"]},
        {"key": "pon_pair", "you": c["pon_pair"]["you"]["sure_call"], "luckyj": c["pon_pair"]["luckyj"]["sure_call"]},
        {"key": "honor_pass", "you": [c["honor_pon"]["you"]["sure_pass"][1] - c["honor_pon"]["you"]["sure_pass"][0], c["honor_pon"]["you"]["sure_pass"][1]],
         "luckyj": [c["honor_pon"]["luckyj"]["sure_pass"][1] - c["honor_pon"]["luckyj"]["sure_pass"][0], c["honor_pon"]["luckyj"]["sure_pass"][1]]},
        {"key": "riichi", "you": c["riichi"]["you"]["hands"], "luckyj": c["riichi"]["luckyj"]["hands"]},
    ]
    return data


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
            print(f"matched {matched} of {total} of LuckyJ's rows")
    print(outp, n)


if __name__ == "__main__":
    main()
