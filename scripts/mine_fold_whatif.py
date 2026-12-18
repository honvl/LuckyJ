#!/usr/bin/env python3
"""Guide chapter 37: chapter 35's 15 folds played out both ways by ``mortal_whatif.py``.

Each fold of a big hand on a thin wait against a riichi (``analysis/thin-pushes-2026-10-12.json``, ``your_folds``) was
run with ``mortal_whatif.py run``: the recorded fold and the push (the tenpai-keeping tile Mortal liked best), Mortal
playing all four seats from there and the rest of the game, 500 samples each (sample 0 on the real wall, the others on
reshuffles of the unseen tiles, the real hands kept), the two lines paired by wall. This script reads the runs and
writes, for each fold and over all 15:

- the rank points (Saint 3 Jade values) of each line and the push's gain over the fold, with its standard error;
- the chance of finishing fourth on each line;
- how the hand itself ended on each line: the user deals in, wins, someone else wins, or a draw.

The real hands are kept, so when the push tile was a riichi's winning tile the push deals in on every sample. Over
many folds that is fair, since the real hands are one draw of what the user could not see; for one fold it is
hindsight. The mean over the 15 is given with two errors: the reshuffles' alone, and the spread across the folds.

The play-outs were played by Mortal-S42 at every seat, as a simulator, and were not repeated when Mikiri became the
reviewer (15,000 rest-of-game play-outs would take about 200 CPU-hours). ``reread`` keeps every play-out result as it
was and replaces the reviewer's read of each fold: ``mikiri_keep`` is Mikiri's weight on keeping the tenpai from the
rebuilt replays (``mine_thin_pushes.py report``), ``mikiri_tile`` the tenpai-keeping tile it weights highest and
``same_push_tile`` whether that is the tile pushed in the play-out (chosen by Mortal's weights). The split of the folds
into those the reviewer would have kept and those it folds too, and how well each reader sorts the folds by the
play-outs' gain, are recomputed with Mikiri's read next to Mortal's (``mortal_keep``, as it was).

usage: mine_fold_whatif.py CASES.json RUNS_DIR OUT.json
  CASES.json: the folds with the discard number, the fold tile and the push tile (one per line of ``your_folds``).
       mine_fold_whatif.py reread PLAYOUTS.json THIN.json OUT.json
  PLAYOUTS.json: the file ``main`` wrote (``analysis/fold-whatif-2026-10-12.json`` as it was); THIN.json: the report of
  ``mine_thin_pushes.py`` with Mikiri's weights.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from mortal_whatif import rank_points  # noqa: E402


def pct(k: float, n: int) -> float:
    return round(100 * k / n, 1)


def mean_se(xs: list[float]) -> tuple[float, float]:
    n = len(xs)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return round(m, 1), round(sd / math.sqrt(n), 1)


def hand_kind(h: dict, hero: int) -> str:
    if h["kind"] in ("ron", "tsumo"):
        if hero in h["winners"]:
            return "won"
        if h["kind"] == "ron" and h["loser"] == hero:
            return "dealt in"
        return "someone else won"
    return "draw"


def line(rows: list[dict], tile: str, hero: int) -> dict:
    n = len(rows)
    pts = [rank_points(r[tile]["scores"][hero], r[tile]["places"][hero]) for r in rows]
    kinds = [hand_kind(r[tile]["hand"], hero) for r in rows]
    m, se = mean_se(pts)
    return {"rank_points": m, "se": se, "fourth": pct(sum(r[tile]["places"][hero] == 3 for r in rows), n),
            "hand": {k: pct(kinds.count(k), n) for k in ("won", "dealt in", "someone else won", "draw")},
            "real_wall": {"hand": hand_kind(rows[0][tile]["hand"], hero), "place": rows[0][tile]["places"][hero] + 1,
                          "rank_points": rank_points(rows[0][tile]["scores"][hero], rows[0][tile]["places"][hero])}}


def main() -> None:
    cases_path, runs_dir, out = sys.argv[1:4]
    cases = json.load(open(cases_path))
    folds, gains, fourths = [], [], []
    for c in cases:
        path = Path(runs_dir) / f"{c['uuid15']}-{c['code']}.json"
        d = json.loads(path.read_text())
        hero, rows = d["hero"], d["samples"]
        fold, push = line(rows, d["played"], hero), line(rows, d["other"], hero)
        diff = [rank_points(r[d["other"]]["scores"][hero], r[d["other"]]["places"][hero])
                - rank_points(r[d["played"]]["scores"][hero], r[d["played"]]["places"][hero]) for r in rows]
        gain, se = mean_se(diff)
        gains.append(gain)
        fourths.append(push["fourth"] - fold["fourth"])
        folds.append({"game": c["game"], "round": c["round"], "turn": c["turn"], "fold": d["played"], "push": d["other"],
                      "samples": len(rows), "errors": d.get("errors", 0), "mortal_keep": c["mortal_keep"],
                      "options": c["options"], "real_hand_points": c["delta"],
                      "fold_line": fold, "push_line": push, "push_gain": gain, "push_gain_se": se,
                      "fourth_change": round(push["fourth"] - fold["fourth"], 1)})
    n = len(folds)
    se_all = math.sqrt(sum(f["push_gain_se"] ** 2 for f in folds)) / n
    data = {"folds": folds, "count": n,
            "mean_push_gain": round(sum(gains) / n, 1), "mean_push_gain_se": round(se_all, 1),
            # the reshuffles' error alone understates it: the real hands differ from fold to fold
            "mean_push_gain_se_across_folds": mean_se(gains)[1],
            "push_deals_in_every_time": sum(f["push_line"]["hand"]["dealt in"] == 100.0 for f in folds),
            "mean_fourth_change": round(sum(fourths) / n, 1),
            "push_better": sum(f["push_gain"] - 2 * f["push_gain_se"] > 0 for f in folds),
            "fold_better": sum(f["push_gain"] + 2 * f["push_gain_se"] < 0 for f in folds),
            "mortal_kept": {"folds": sum(1 for f in folds if f["mortal_keep"] > 0.5),
                            "mean_push_gain": round(sum(f["push_gain"] for f in folds if f["mortal_keep"] > 0.5)
                                                    / max(1, sum(1 for f in folds if f["mortal_keep"] > 0.5)), 1)},
            "mortal_folded": {"folds": sum(1 for f in folds if f["mortal_keep"] <= 0.5),
                              "mean_push_gain": round(sum(f["push_gain"] for f in folds if f["mortal_keep"] <= 0.5)
                                                      / max(1, sum(1 for f in folds if f["mortal_keep"] <= 0.5)), 1)}}
    Path(out).write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")
    print(f"wrote {out}: {n} folds, push gain {data['mean_push_gain']:+.1f} (± {data['mean_push_gain_se']:.1f}) rank points a fold")


def raw_tiles(r: dict) -> dict[str, float]:
    """Mikiri's unrounded weights on the tiles that keep the tenpai at a fold, from the engine: the replay keeps only
    weights of 0.0005 or more, and a tie at zero hides which tile it prefers."""
    import mine_thin_pushes as mt
    from build_replays import decode, mjai_events
    from mortal_engines import default_engine, new_bot

    hi, a = mt.locate(r)
    game = json.loads((ROOT / "site/replays" / f"{r['game']}.json").read_text(encoding="utf-8"))
    bot = new_bot(default_engine(), game["hero"])
    for h, i, ev in mjai_events(game):
        raw = bot.react(json.dumps(ev, ensure_ascii=False), can_act=True)
        if raw and h == hi and i == a["i"]:
            probs = dict(decode(json.loads(raw)))
            return {o["tile"]: probs[o["tile"]] for o in r["options"]}
    raise RuntimeError(f"no decision at {r['game']} {r['round']}")


def ranks(xs: list[float]) -> list[float]:
    order = sorted(range(len(xs)), key=lambda k: xs[k])
    out, k = [0.0] * len(xs), 0
    while k < len(order):
        j = k
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[k]]:
            j += 1
        for m in range(k, j + 1):
            out[order[m]] = (k + j) / 2 + 1
        k = j + 1
    return out


def spearman(xs: list[float], ys: list[float]) -> float:
    a, b = ranks(xs), ranks(ys)
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    return num / math.sqrt(sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b))


def side(folds: list[dict], key: str) -> dict:
    kept = [f for f in folds if f[key] > 0.5]
    folded = [f for f in folds if f[key] <= 0.5]
    mean = lambda fs: round(sum(f["push_gain"] for f in fs) / len(fs), 1) if fs else None
    better = [f for f in folds if f["push_gain"] - 2 * f["push_gain_se"] > 0]
    worse = [f for f in folds if f["push_gain"] + 2 * f["push_gain_se"] < 0]
    return {"kept": {"folds": len(kept), "mean_push_gain": mean(kept)}, "folded": {"folds": len(folded), "mean_push_gain": mean(folded)},
            "gap": round(mean(kept) - mean(folded), 1) if kept and folded else None,
            "push_better_kept": sum(f[key] > 0.5 for f in better), "push_better": len(better),
            "fold_better_folded": sum(f[key] <= 0.5 for f in worse), "fold_better": len(worse),
            "spearman": round(spearman([f[key] for f in folds], [f["push_gain"] for f in folds]), 2)}


def reread(plays_path: str, thin_path: str, out: str) -> None:
    data = json.load(open(plays_path))
    thin = {(r["game"], r["round"], r["turn"]): r for r in json.load(open(thin_path))["your_folds"]}
    for f in data["folds"]:
        r = thin[(f["game"], f["round"], f["turn"])]
        m = r["mortal"]
        tiles = {k: v for k, v in m["tiles"].items() if k != "riichi"}
        if len(tiles) > 1 and max(tiles.values()) < 0.001:
            tiles = raw_tiles(r)
        f["mikiri_keep"] = m["keep_tenpai"]
        f["mikiri_tile"] = max(tiles, key=tiles.get)
        f["mikiri_tiles"] = {k: round(v, 6) for k, v in tiles.items()}
        f["same_push_tile"] = f["mikiri_tile"] == f["push"]
    folds = data["folds"]
    data["reviewer"] = {"mikiri": side(folds, "mikiri_keep"), "mortal": side(folds, "mortal_keep"),
                        "mikiri_keeps": [f"{f['game'][:15]} {f['round']}" for f in folds if f["mikiri_keep"] > 0.5],
                        "tile_choices": sum(len(f["mikiri_tiles"]) > 1 for f in folds),
                        "same_push_tile": sum(f["same_push_tile"] for f in folds),
                        "differs": [f"{f['game'][:15]} {f['round']}" for f in folds if not f["same_push_tile"]]}
    Path(out).write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")
    print(f"wrote {out}")


if __name__ == "__main__":
    reread(*sys.argv[2:5]) if sys.argv[1] == "reread" else main()
