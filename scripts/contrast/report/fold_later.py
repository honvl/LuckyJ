"""Figures for chapter 16 of the personal guide: the Mikiri disagreements that are Honver's and not LuckyJ's.

usage: fold_later.py REPLAYS_DIR LJ_MANIFEST SELF_MANIFEST

Reads from the working directory ``choices_you.jsonl`` and ``choices_lj.jsonl`` (``choices.py`` over Honver's
games and LuckyJ's) and ``mortal_lj.jsonl`` (``mortal_run.py --hero-only`` over LuckyJ's games, rated by Mikiri; the
file name is the old one). Honver's Mikiri probabilities come from the site's replay files
(``scripts/build_replays.py``), which store them for every one of his decisions. Riichi declarations are left out of
the discard figures. A decision is a discard with two tiles or more to choose from (``cands``); the replay files drop a
tile Mikiri gives under 0.1%, so a sure decision has one entry there and still counts.
"""
import collections
import datetime
import glob
import json
import math
import os
import sys

TILES = ["1m", "2m", "3m", "4m", "5m", "6m", "7m", "8m", "9m", "1p", "2p", "3p", "4p", "5p", "6p", "7p", "8p", "9p",
         "1s", "2s", "3s", "4s", "5s", "6s", "7s", "8s", "9s", "E", "S", "W", "N", "P", "F", "C", "5mr", "5pr", "5sr"]


def code(t):
    t = t[:2] if t.endswith("r") else t
    if t[0].isdigit():
        return {"m": 10, "p": 20, "s": 30}[t[1]] + int(t[0])
    return 41 + "ESWNPFC".index(t)


def tile_probs(pairs):
    out = collections.defaultdict(float)
    for a, p in pairs:
        if isinstance(a, int):
            if a <= 36:
                out[code(TILES[a])] += p
        elif a[0].isdigit() or a in "ESWNPFC":
            out[code(a)] += p
    tot = sum(out.values()) or 1
    return {b: p / tot for b, p in out.items()}


def load_choices(path):
    return {(r["g"], r["li"], r["t"]): r for r in map(json.loads, open(path))}


def honver_rows(replays):
    ch, rows = load_choices("choices_you.jsonl"), []
    for f in sorted(glob.glob(f"{replays}/2*.json")):
        d = json.load(open(f))
        hero = d["hero"]
        for li, h in enumerate(d["hands"]):
            turn, turns = 0, []
            for e in h["ev"]:
                if e[1] == hero and ((e[0] == "t" and len(e) < 4) or e[0] in ("c", "p", "m")):
                    turn += 1
                turns.append(turn)
            for a in h["ai"]:
                e = h["ev"][a["i"]]
                if e[1] != hero or e[0] not in ("t", "c", "p") or a["you"] in ("win", "kan", "riichi"):
                    continue
                r = ch.get((d["id"], li, turns[a["i"]]))
                if r and not r["rd"]:
                    rows.append(dict(r, P=tile_probs(a["p"])))
    return rows


def luckyj_rows(manifest):
    ch, rows = load_choices("choices_lj.jsonl"), []
    hero = {m["uuid"].split("#")[0]: m["hero_seat"] for m in json.load(open(manifest))}
    for r in map(json.loads, open("mortal_lj.jsonl")):
        if r["kind"] != "discard" or r["g"] not in hero or r["s"] != hero[r["g"]] or r["next"] != "dahai":
            continue
        c = ch.get((r["g"], r["li"], r["n"]))
        if c and not c["rd"]:
            rows.append(dict(c, P=tile_probs([(int(a), p) for a, p in r["p"].items()])))
    return rows


def ctx(r):
    return "a riichi" if r["nr"] else "two or more calls" if r["mo"] >= 2 else "one call" if r["mo"] == 1 else "nobody"


def cand(r, b):
    return next(x for x in r["cands"] if x["b"] == b)


def mortal_push_spot(r):
    """Mikiri puts 60% or more on one tile and a safer tile is in hand: (took a safer tile Mikiri gives <10%,
    that safer tile cost shape)."""
    if len(r["cands"]) < 2:
        return None
    M = max(r["P"], key=r["P"].get)
    m = cand(r, M)
    if r["P"][M] < 0.6 or m["safe"] is None or not any(x["safe"] < m["safe"] for x in r["cands"]):
        return None
    h = cand(r, r["cut"])
    over = h["safe"] < m["safe"] and r["P"].get(r["cut"], 0) < 0.1
    return over, over and (h["sh"] > m["sh"] or h["uk"] < m["uk"])


def first_row(r):
    """Two or more calls, first six discards of the caller: ('tie', cut the safe one) or ('costly', paid)."""
    c = r["cands"]
    if any(x["safe"] is None for x in c):
        return None
    bs = min(x["sh"] for x in c)
    cut = cand(r, r["cut"])
    best = [x for x in c if x["sh"] == bs]
    top = max(x["uk"] for x in best)
    safe = [x for x in best if x["safe"] <= 1 and x["uk"] >= top - 1]
    live = [x for x in best if x["safe"] >= 3 and x["uk"] >= top - 1]
    if safe and live and cut["sh"] == bs:
        return "tie", cut["safe"] <= 1
    push = max(best, key=lambda x: (x["uk"], -x["safe"]))
    if push["safe"] == min(x["safe"] for x in c):
        return None
    return "costly", cut["safe"] < push["safe"] and (cut["sh"] > bs or cut["uk"] < push["uk"])


def riichi_one_shanten(r):
    """A riichi out, 1-shanten, the safest tile breaks the shanten: 'broke', 'suji' (kept it with suji or a 2-seen
    honor) or 'live' (kept it with a live tile)."""
    c = r["cands"]
    if r["bs"] != 1 or any(x["safe"] is None for x in c):
        return None
    smin = min(x["safe"] for x in c)
    if min(x["sh"] for x in c if x["safe"] == smin) <= 1:
        return None
    cut = cand(r, r["cut"])
    return "broke" if cut["sh"] > 1 else "suji" if cut["safe"] <= 2 else "live"


def pct(k, n):
    return f"{k}/{n} {100 * k / max(n, 1):.1f}%"


def z(k1, n1, k2, n2):
    p1, p2 = k1 / n1, k2 / n2
    return (p1 - p2) / (math.sqrt(p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2) or 1)


def main():
    replays, lj_manifest, self_manifest = sys.argv[1:4]
    D = {"you": honver_rows(replays), "lj": luckyj_rows(lj_manifest)}
    start = {m["uuid"]: m["start_time"] for m in json.load(open(self_manifest))}
    cut24 = datetime.datetime(2026, 9, 24).timestamp()

    print("Mikiri's first choice, and choices it gives under 10% per 100 discards, by threat")
    for who, rows in D.items():
        rows = [r for r in rows if len(r["cands"]) >= 2]
        first = sum(max(r["P"], key=r["P"].get) == r["cut"] for r in rows)
        by = collections.defaultdict(lambda: [0, 0])
        for r in rows:
            by[ctx(r)][0] += 1
            by[ctx(r)][1] += r["P"].get(r["cut"], 0) < 0.1 and max(r["P"], key=r["P"].get) != r["cut"]
        print(f"  {who}: {len(rows)} discards, first choice {100 * first / len(rows):.1f}%; "
              + "; ".join(f"{k} {100 * v[1] / v[0]:.1f} ({v[0]})" for k, v in sorted(by.items())))

    print("Spots where Mikiri pushes with 60%+ and a safer tile is in hand: took a safer tile it gives under 10%")
    for k in ("a riichi", "two or more calls", "one call"):
        cells = {}
        for who, rows in D.items():
            s = [mortal_push_spot(r) for r in rows if ctx(r) == k]
            s = [x for x in s if x]
            cells[who] = (sum(x[0] for x in s), len(s))
        (ky, ny), (kl, nl) = cells["you"], cells["lj"]
        print(f"  {k}: you {pct(ky, ny)}, LuckyJ {pct(kl, nl)} (z {z(ky, ny, kl, nl):+.1f})")
    for label, sel in (("before 24 Sep", lambda r: start[r["g"]] < cut24), ("24 Sep on", lambda r: start[r["g"]] >= cut24)):
        s = [x for x in (mortal_push_spot(r) for r in D["you"] if ctx(r) == "two or more calls" and sel(r)) if x]
        print(f"    two or more calls, you {label}: {pct(sum(x[0] for x in s), len(s))}")
    for who, rows in D.items():
        s = [x for x in (mortal_push_spot(r) for r in rows if ctx(r) == "a riichi" and r["hd"] >= 2) if x]
        costly = [x for x in s if x[0] == x[1]]
        print(f"    a riichi, two dora or more, {who}: paid shape for the safer tile {pct(sum(x[1] for x in s), len(s))}")

    print("Two or more calls, by the caller's pond (behavior only)")
    for kind in ("tie", "costly"):
        for rows_sel, label in ((lambda r: r["pond"] <= 6, "first row (1-6)"), (lambda r: r["pond"] >= 7, "7 and on")):
            cells = {}
            for who, rows in D.items():
                v = [first_row(r) for r in rows if ctx(r) == "two or more calls" and rows_sel(r)]
                v = [x[1] for x in v if x and x[0] == kind]
                cells[who] = (sum(v), len(v))
            (ky, ny), (kl, nl) = cells["you"], cells["lj"]
            print(f"  {kind}, {label}: you {pct(ky, ny)}, LuckyJ {pct(kl, nl)} (z {z(ky, ny, kl, nl):+.1f})")
    for label, sel in (("before 24 Sep", lambda r: start[r["g"]] < cut24), ("24 Sep on", lambda r: start[r["g"]] >= cut24)):
        v = [first_row(r) for r in D["you"] if ctx(r) == "two or more calls" and r["pond"] <= 6 and sel(r)]
        v = [x[1] for x in v if x and x[0] == "costly"]
        print(f"    costly, first row, you {label}: {pct(sum(v), len(v))}")

    print("A riichi out, 1-shanten, the safest tile breaks it (behavior only)")
    for who, rows in D.items():
        cnt = collections.defaultdict(collections.Counter)
        for r in rows:
            if ctx(r) != "a riichi":
                continue
            v = riichi_one_shanten(r)
            if v:
                cnt[("turn 13 on" if r["t"] >= 13 else "before turn 13", "2+ dora" if r["hd"] >= 2 else "0-1 dora")][v] += 1
        for k in sorted(cnt):
            n = sum(cnt[k].values())
            print(f"  {who} {k}: {n}, " + ", ".join(f"{v} {100 * cnt[k][v] / n:.0f}%" for v in ("broke", "suji", "live")))
    shared_kinds(D, replays, lj_manifest)


CALLS = ("pon", "kan", "chi-low", "chi-mid", "chi-high")


def honver_calls(replays):
    """(probabilities, what you did) at every chance to call another seat's discard, from the replay files."""
    out = []
    for f in sorted(glob.glob(f"{replays}/2*.json")):
        d = json.load(open(f))
        for h in d["hands"]:
            for a in h["ai"]:
                e = h["ev"][a["i"]]
                if e[0] == "d" and e[1] != d["hero"]:
                    out.append((dict(a["p"]), a["you"]))
    return out


def luckyj_calls(lj_manifest):
    hero = {m["uuid"].split("#")[0]: m["hero_seat"] for m in json.load(open(lj_manifest))}
    out = []
    for r in map(json.loads, open("mortal_lj.jsonl")):
        if r["kind"] != "call" or r["g"] not in hero or r["s"] != hero[r["g"]]:
            continue
        p = {int(a): v for a, v in r["p"].items()}
        out.append(({"pass": p.get(45, 0.0), "call": sum(v for a, v in p.items() if a in (38, 39, 40, 41, 42))},
                    "call" if r["took"] in ("chi", "pon", "daiminkan") else "pass"))
    return out


def call_shares(rows):
    """Called on 90%-sure passes, passed on 90%-sure calls."""
    sp = [(p, y) for p, y in rows if p.get("pass", 0) >= 0.9]
    sc = [(p, y) for p, y in rows if sum(p.get(c, 0) for c in CALLS) + p.get("call", 0) >= 0.9]
    return (sum(y in CALLS or y == "call" for p, y in sp), len(sp)), (sum(y == "pass" for p, y in sc), len(sc))


def push_into_riichi(r):
    """Facing a riichi, a live tile cut (danger label 3 or worse) where the reviewer puts 60% or more on a safe tile
    (genbutsu or suji, label 1 or better): returns whether the cut was such a push, None for a spot without a safe tile."""
    top = max(r["P"], key=r["P"].get)
    m, h = cand(r, top), cand(r, r["cut"])
    if r["P"][top] < 0.6 or m["safe"] is None or h["safe"] is None or m["safe"] > 1:
        return None
    return h["safe"] >= 3


def honor_order(r):
    """First six turns, nobody threatening, a closed hand with an isolated honor and an isolated number tile that both
    keep the best shanten within one tile of acceptance: the kind cut ('honor' or 'number') or None."""
    if r["nr"] or r["mo"] or r["t"] > 6 or not r["closed"]:
        return None
    best = min(x["sh"] for x in r["cands"])
    iso = [x for x in r["cands"] if x["iso"] and x["sh"] == best]
    hon = [x for x in iso if x["tc"] in ("value", "guest")]
    num = [x for x in iso if x["tc"] not in ("value", "guest")]
    if not hon or not num or abs(max(x["uk"] for x in hon) - max(x["uk"] for x in num)) > 1:
        return None
    return "honor" if cand(r, r["cut"]) in hon else "number" if cand(r, r["cut"]) in num else None


def dama_where_declared(rows, tenpai, key):
    """Tenpais with nobody in riichi where the reviewer declares 90% or more: (kept dama, all). ``rows`` maps
    (g, li, t) to the probability of declaring."""
    n = k = 0
    for r in map(json.loads, open(tenpai)):
        if r["nr"] or not r["lj"] or key(r) not in rows:
            continue
        if rows[key(r)] >= 0.9:
            n += 1
            k += not r["riichi"]
    return k, n


def shared_kinds(D, replays, lj_manifest):
    """The kinds of disagreement that are not Honver's alone (and the one note)."""
    print("Pushes into a riichi where the reviewer folds, per 100 discards facing a riichi")
    for who, rows in D.items():
        rs = [r for r in rows if r["nr"] and len(r["cands"]) >= 2]
        v = [x for x in map(push_into_riichi, rs)]
        print(f"  {who}: {sum(bool(x) for x in v)} of {len(rs)} ({100 * sum(bool(x) for x in v) / len(rs):.1f} per 100)")
    print("Calls against a confident reviewer (90% or more): called on sure passes, passed on sure calls")
    for who, rows in (("you", honver_calls(replays)), ("lj", luckyj_calls(lj_manifest))):
        (a, na), (b, nb) = call_shares(rows)
        print(f"  {who}: called {pct(a, na)}, passed {pct(b, nb)}")
    print("First-row honor order (isolated honor and isolated number tie): share cut the kind the reviewer gives under 10%")
    for who, rows in D.items():
        cnt = collections.Counter()
        for r in rows:
            kind = honor_order(r)
            if kind is None or len(r["cands"]) < 2:
                continue
            ph = sum(p for b, p in r["P"].items() if b >= 41)
            pk = ph if kind == "honor" else 1 - ph
            cnt["n"] += 1
            cnt["low"] += pk < 0.1
            cnt["honor"] += kind == "honor"
        print(f"  {who}: {cnt['n']} spots, honor cut {100 * cnt['honor'] / max(cnt['n'], 1):.1f}%, "
              f"cut the kind it gives under 10%: {pct(cnt['low'], cnt['n'])}")
    if os.path.exists("tenpai_you.jsonl") and os.path.exists("tenpai_lj.jsonl"):
        print("Dama where the reviewer declares 90% or more with nobody in riichi")
        you = {}
        for f in sorted(glob.glob(f"{replays}/2*.json")):
            d = json.load(open(f))
            for li, h in enumerate(d["hands"]):
                turn, turns = 0, []
                for e in h["ev"]:
                    if e[1] == d["hero"] and ((e[0] == "t" and len(e) < 4) or e[0] in ("c", "p", "m")):
                        turn += 1
                    turns.append(turn)
                for a in h["ai"]:
                    e = h["ev"][a["i"]]
                    if e[1] == d["hero"] and e[0] in ("t", "c", "p"):
                        you[(d["id"], li, turns[a["i"]])] = dict(a["p"]).get("riichi", 0.0)
        lj = {}
        hero = {m["uuid"].split("#")[0]: m["hero_seat"] for m in json.load(open(lj_manifest))}
        for r in map(json.loads, open("mortal_lj.jsonl")):
            if r["kind"] == "discard" and r["g"] in hero and r["s"] == hero[r["g"]]:
                lj[(r["g"], r["li"], r["n"])] = r["p"].get("37", 0.0)
        for who, rows, path in (("you", you, "tenpai_you.jsonl"), ("lj", lj, "tenpai_lj.jsonl")):
            k, n = dama_where_declared(rows, path, lambda r: (r["g"], r["li"], r["t"]))
            print(f"  {who}: {pct(k, n)}")


if __name__ == "__main__":
    main()
