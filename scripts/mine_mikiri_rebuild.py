#!/usr/bin/env python3
"""What changed when Mikiri replaced Mortal as the book's reviewer (guide chapter 57).

Three measurements, all of "how often does the reviewer rate the played move low":

- ``reviewers``: Mortal-S42 and Mikiri (bot B) on the same decisions of four groups of players, from the comparison of
  17 December (``analysis/mikiri-vs-s42-*.jsonl``, written by ``scripts/mikiri_compare.py``): LuckyJ, the player,
  the Tokujou players at LuckyJ's tables and the player's Jade-room opponents. Discards only (own turn, a tile
  thrown).
- ``kinds``: the player's 370 Jade-room games as the replays rate them now (Mikiri bot C) and as they rated them
  until 17 December (Mortal), by kind of decision, beside LuckyJ's own seat in its Tokujou games under the same
  Mikiri bot (rows of ``scripts/contrast/mortal_run.py --hero-only``; LuckyJ's logs and these rows stay local).
- ``early``: the discards of turns 1 to 6 and 7 to 12 that Mikiri rates under 5%, by what was thrown and what Mikiri
  wanted thrown (an outside tile: honor or terminal; an inside tile: 2 to 8), per 100 discards, for both.

    .venv/bin/python scripts/mine_mikiri_rebuild.py OLD_REPLAYS LJ_ROWS.jsonl [OUT.json]

OLD_REPLAYS is site/replays as it was before the rebuild:
    mkdir old && git archive 23cc7b6 site/replays | tar -x -C old     (then pass old/site/replays)
"""

from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "analysis" / "mikiri-rebuild-2026-12-18.json"
TILES = [f"{n}{s}" for s in "mps" for n in range(1, 10)] + list("ESWNPFC") + ["5mr", "5pr", "5sr"]
CALLS = ("pon", "chi-low", "chi-mid", "chi-high", "kan")
RIICHI, PASS = 37, 45
LOW = 0.05
GROUPS = {"luckyj": "LuckyJ", "honver": "You", "tokujou-opponents": "Tokujou players at LuckyJ's tables",
          "majsoul-opponents": "Your Jade-room opponents"}


def pct(a: int, b: int) -> float:
    return round(100 * a / b, 1) if b else 0.0


def side(tile: str) -> str:
    """outside: an honor or a terminal; inside: a 2 to 8."""
    if tile in "ESWNPFC":
        return "outside"
    return "outside" if tile[0] in "19" else "inside"


def stage(turn: int) -> str:
    return "1-6" if turn <= 6 else "7-12" if turn <= 12 else "13+"


def reviewers() -> dict:
    out = {}
    for key, label in GROUPS.items():
        rows = [json.loads(l) for l in open(ROOT / "analysis" / f"mikiri-vs-s42-{key}-2026-12-17.jsonl")]
        d = [r for r in rows if r["kind"] == "draw" and r["played"] < RIICHI]
        n = len(d)
        out[key] = {
            "label": label, "discards": n, "seat_games": len({(r["log"], r["seat"]) for r in rows}),
            "mortal_first": pct(sum(r["mortal"] == r["played"] for r in d), n),
            "mikiri_first": pct(sum(r["mikiri"] == r["played"] for r in d), n),
            "mortal_low": pct(sum(r["p_mortal"] < LOW for r in d), n),
            "mikiri_low": pct(sum(r["p_mikiri"] < LOW for r in d), n),
        }
    return out


def kind_of(hand: dict, d: dict, hero: int) -> str | None:
    ev, you = hand["ev"][d["i"]], d["you"]
    opts = [a for a, _ in d["p"]]
    if ev[1] != hero:
        if you == "win" or d["p"][0][0] == "win":
            return None
        return "call_taken" if you in CALLS else "call_passed"
    if you == "riichi":
        return "riichi_declared"
    if you not in TILES:
        return None
    if "riichi" in opts:
        return "riichi_not_declared"
    return "discard_" + stage(d["w"][1])


def player(old_dir: Path) -> tuple[dict, dict, int]:
    kinds: dict[str, Counter] = defaultdict(Counter)
    early: dict[str, Counter] = defaultdict(Counter)
    games = 0
    for path in sorted((ROOT / "site" / "replays").glob("2*.json")):
        new = json.loads(path.read_text())
        if new["room"] != "Jade South":
            continue
        old = json.loads((old_dir / path.name).read_text())
        games += 1
        for ho, hn in zip(old["hands"], new["hands"]):
            od = {d["i"]: d for d in ho.get("ai", [])}
            for d in hn.get("ai", []):
                k = kind_of(hn, d, new["hero"])
                m = od.get(d["i"])
                if k is None or m is None:
                    continue
                pn = dict(d["p"]).get(d["you"], 0.0)
                po = dict(m["p"]).get(m["you"], 0.0)
                c = kinds[k]
                c["n"] += 1
                c["mikiri_first"] += d["p"][0][0] == d["you"]
                c["mortal_first"] += m["p"][0][0] == m["you"]
                c["mikiri_low"] += pn < LOW
                c["mortal_low"] += po < LOW
                top = d["p"][0][0]
                if k in ("discard_1-6", "discard_7-12") and pn < LOW and top in TILES:
                    early[k[8:]][f"{side(d['you'])}>{side(top)}"] += 1
    return kinds, early, games


def luckyj(rows_path: Path) -> tuple[dict, dict, int]:
    kinds: dict[str, Counter] = defaultdict(Counter)
    early: dict[str, Counter] = defaultdict(Counter)
    games = set()
    for line in open(rows_path):
        r = json.loads(line)
        p = {int(a): v for a, v in r["p"].items()}
        if len(p) < 2:
            continue
        games.add(r["g"])
        if r["kind"] == "call":
            took = r.get("took")
            if took == "hora" or max(p, key=p.get) == 43:
                continue
            if took == "pon":
                a = 41
            elif took == "daiminkan":
                a = 42
            elif took == "chi":
                n, o = int(r["pai"][0]), sorted(int(x[0]) for x in r["consumed"])
                a = 38 if o[0] > n else 40 if o[1] < n else 39
            else:
                a = PASS
            k = "call_taken" if took else "call_passed"
        elif r["kind"] == "discard" and r["next"] == "reach":
            a, k = RIICHI, "riichi_declared"
        elif r["kind"] == "discard" and r["next"] == "dahai" and r["next_pai"] in TILES:
            a = TILES.index(r["next_pai"])
            k = "riichi_not_declared" if RIICHI in p else "discard_" + stage(r["n"])
        else:
            continue
        if a not in p:
            continue
        top = max(p, key=p.get)
        c = kinds[k]
        c["n"] += 1
        c["mikiri_first"] += p[a] == p[top]
        c["mikiri_low"] += p[a] < LOW
        if k in ("discard_1-6", "discard_7-12") and p[a] < LOW and top < RIICHI:
            early[k[8:]][f"{side(r['next_pai'])}>{side(TILES[top])}"] += 1
    return kinds, early, len(games)


def main() -> None:
    old_dir, lj_rows = Path(sys.argv[1]), Path(sys.argv[2])
    out_path = Path(sys.argv[3]) if len(sys.argv) > 3 else OUT
    you, you_early, you_games = player(old_dir)
    lj, lj_early, lj_games = luckyj(lj_rows)
    order = ["discard_1-6", "discard_7-12", "discard_13+", "riichi_declared", "riichi_not_declared",
             "call_taken", "call_passed"]
    kinds = {}
    for k in order:
        y, l = you[k], lj[k]
        kinds[k] = {
            "you_n": y["n"], "you_mortal_first": pct(y["mortal_first"], y["n"]),
            "you_mikiri_first": pct(y["mikiri_first"], y["n"]),
            "you_mortal_low": pct(y["mortal_low"], y["n"]), "you_mikiri_low": pct(y["mikiri_low"], y["n"]),
            "luckyj_n": l["n"], "luckyj_mikiri_first": pct(l["mikiri_first"], l["n"]),
            "luckyj_mikiri_low": pct(l["mikiri_low"], l["n"]),
        }
    disc = [k for k in order if k.startswith("discard_")]
    yn, ln = sum(you[k]["n"] for k in disc), sum(lj[k]["n"] for k in disc)
    kinds["discard_all"] = {
        "you_n": yn, "you_mortal_first": pct(sum(you[k]["mortal_first"] for k in disc), yn),
        "you_mikiri_first": pct(sum(you[k]["mikiri_first"] for k in disc), yn),
        "you_mortal_low": pct(sum(you[k]["mortal_low"] for k in disc), yn),
        "you_mikiri_low": pct(sum(you[k]["mikiri_low"] for k in disc), yn),
        "luckyj_n": ln, "luckyj_mikiri_first": pct(sum(lj[k]["mikiri_first"] for k in disc), ln),
        "luckyj_mikiri_low": pct(sum(lj[k]["mikiri_low"] for k in disc), ln),
    }
    early = {}
    for st in ("1-6", "7-12"):
        yn, ln = you["discard_" + st]["n"], lj["discard_" + st]["n"]
        early[st] = {
            way: {"you": you_early[st][way], "you_per_100": round(100 * you_early[st][way] / yn, 2),
                  "luckyj": lj_early[st][way], "luckyj_per_100": round(100 * lj_early[st][way] / ln, 2)}
            for way in ("outside>inside", "inside>outside", "inside>inside", "outside>outside")
        }
    report = {
        "low_means_under": LOW,
        "reviewers": reviewers(),
        "you_games": you_games, "luckyj_games": lj_games,
        "kinds": kinds, "early": early,
    }
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n")
    print(out_path)
    for k, v in report["reviewers"].items():
        print(k, v)
    for k, v in kinds.items():
        print(k, v)
    for st, v in early.items():
        print(st, v)


if __name__ == "__main__":
    main()
