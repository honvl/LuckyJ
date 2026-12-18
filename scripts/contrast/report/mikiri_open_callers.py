"""Mikiri on LuckyJ's own seat at the spots of "When to fold to open callers" (the figures that were Mortal's).

Run from the directory that holds the vs_callers.py output for LuckyJ's games (callers_lj.*), choices_lj.jsonl
(choices.py --callers on man/lj_all.json), mikiri_spots.jsonl (mortal_spots.py on LuckyJ's half-wait and riichi
dilemmas, which asks the reviewer Mikiri through mortal_engines) and the hero-only rows of mortal_run.py
(``--hero-only``, one row per decision of LuckyJ's seat; the reviewer is Mikiri), with riichi_open_lj.jsonl
(riichi_danger.py) beside them:

    python mikiri_open_callers.py HERO.jsonl OUT.json

The earlier figures (analysis/open-callers-2026-09-27.json) rated every seat of LuckyJ's games with Mortal, humans
included; this file rates LuckyJ's seat only, so each Mikiri figure sits beside LuckyJ's own on the same spots.
It needs pandas, which the project venv does not carry: run it in a scratch venv with pandas, numpy, pyarrow and
mahjong. The caller's chance of being tenpai (``odds``) is the published one, by melds and discard band
(fold_line.caller_tenpai_pct in that file), since it was measured over the Tokujou and Houou games together.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))
import export_open_callers as E  # noqa: E402

PUBLISHED = REPO / "analysis" / "open-callers-2026-09-27.json"
E.CHOICE_FILES = ("choices_lj.jsonl",)
TILES = ["1m", "2m", "3m", "4m", "5m", "6m", "7m", "8m", "9m", "1p", "2p", "3p", "4p", "5p", "6p", "7p", "8p", "9p",
         "1s", "2s", "3s", "4s", "5s", "6s", "7s", "8s", "9s", "E", "S", "W", "N", "P", "F", "C", "5mr", "5pr", "5sr"]


def base_code(a):
    t = TILES[a].rstrip("r")
    return {"m": 10, "p": 20, "s": 30}[t[1]] + int(t[0]) if t[0].isdigit() else 41 + "ESWNPFC".index(t)


def hero_dists(path):
    """(g, li, s, t) -> {base tile code: probability} for every discard decision of LuckyJ's seat."""
    out = {}
    for line in open(path):
        r = json.loads(line)
        if r["kind"] != "discard":
            continue
        dist = {}
        for a, v in r["p"].items():
            a = int(a)
            if a <= 36:
                dist[base_code(a)] = dist.get(base_code(a), 0) + v
        out[(r["g"], r["li"], r["s"], r["n"])] = dist
    return out


def main(hero_path, out_path):
    pub = json.load(open(PUBLISHED))
    dists = hero_dists(hero_path) if hero_path != "-" else {}  # "-" skips the figures that need every discard of the hero
    games = {k[0] for k in dists}
    c = E.load("callers_lj.cuts.jsonl", drop=("scores",))
    c = c[c.who == "LuckyJ"].copy()
    tab = pub["fold_line"]["caller_tenpai_pct"]
    c["qt"] = pd.cut(c.q_turn, [0, 6, 9, 12, 30], labels=list(E.BANDS))
    # a caller with four melds (a handful of spots) is taken as 90% likely: the published table stops at three
    c["odds"] = [tab[str(min(m, 3))][E.BANDS.index(b)] / 100 if m < 4 and isinstance(b, str) else 0.9 if m >= 4 else np.nan
                 for m, b in zip(c.n_melds, c.qt)]
    c["live"] = c.danger >= 2
    c["in_hero"] = [(g in games) for g in c.g]
    out = {"source": "scripts/contrast/report/mikiri_open_callers.py", "reviewer": "Mikiri, bot C, LuckyJ's own seat",
           "games_rated": len(games), "luckyj_cuts": int(len(c)), "cuts_rated": int(c.in_hero.sum())}

    def attach(x):
        x = x[x.in_hero].copy()
        x["m_dist"] = [dists.get((g, li, s, t)) for g, li, s, t in zip(x.g, x.li, x.s, x.t)]
        miss = x.m_dist.isna()
        out.setdefault("unmatched", 0)
        out["unmatched"] += int(miss.sum())
        x = x[~miss].copy()

        def top(r, flag):
            return max(r.opts, key=lambda o: r.m_dist.get(o[0], 0))[flag]
        x["m_live"] = [top(r, 1) >= 2 for r in x.itertuples()]
        x["m_passed_live"] = [(lambda o: bool(o[3] and o[1] >= 2))(max(r.opts, key=lambda o: r.m_dist.get(o[0], 0))) for r in x.itertuples()]
        return x

    pct, r1 = E.pct, E.r1
    if dists:
        one = c[c.main & (c.n_callers == 1)]
        # the free holds, every kind, as export_open_callers.mortal_free took them (LuckyJ's seat only)
        free_all = one[one.keep_safe <= 1]
        f = attach(free_all)
        # (1) the caller's chance of tenpai against the live-cut share, free holds
        def band_line(z):
            z = z.assign(ob=pd.cut(z.odds, [0, 0.15, 0.75, 1.01], labels=["under 15%", "middle", "over 75%"]))
            res = {}
            for key, sel in (("far", z.best_sh >= 2), ("one_shanten", z.best_sh == 1)):
                x = z[sel]
                res[key] = {b: {"Mikiri": pct(x[x.ob == b].m_live), "LuckyJ": pct(x[x.ob == b].live), "n": int((x.ob == b).sum())}
                            for b in ("under 15%", "over 75%")}
            return res
        out["mikiri_fold_line"] = band_line(f)
        # (2) real choices only
        free = E.with_kinds(c)
        f_real = f.merge(free[["g", "li", "s", "t", "kind"]], on=["g", "li", "s", "t"], how="left")
        f_real = f_real[f_real.kind.isin(E.COUNTS["real"])]
        out["real_choices_mikiri"] = band_line(f_real)
        # (3) the dora pon
        m = f[(f.q_turn <= 9) & (f.best_sh >= 1)]
        d3 = m.q_meld_dora >= 3
        out["dora_pon"] = {"mikiri_live_cut_pct": [pct(m[~d3].m_live), pct(m[d3].m_live)],
                           "luckyj_live_cut_pct": [pct(m[~d3].live), pct(m[d3].live)],
                           "n": [int((~d3).sum()), int(d3.sum())]}
        # (4) the tile the caller passed
        p = one[(one.best_sh >= 1) & (one.odds > 0.3)].copy()
        p["window"] = [any(pp and d >= 2 and sh == b for _, d, sh, pp in o) for o, b in zip(p.opts, p.best_sh)]
        pp = attach(p[p.window])
        out["passed"] = {"mikiri_cut_pct": pct(pp.m_passed_live), "luckyj_cut_pct": pct(pp.passed),
                         "n": int(len(pp)), "n_luckyj_all_games": int(p.window.sum())}

    # (5) the half-wait dilemmas and (6) the riichi dilemmas, from mikiri_spots.jsonl
    if Path("mikiri_spots.jsonl").exists() and Path("mikiri_spots.jsonl").stat().st_size:
        t = E.load("callers_lj.tenpai.jsonl")
        t = t[t.who == "LuckyJ"]
        d = t[t.dilemma].copy()
        d["row"] = np.select([d.t <= 6, d.t <= 12], ["first", "second"], "third")
        d["safe"] = d.chose == "safe"
        d["value"] = np.select([d.wide_han >= 3, d.wide_han >= 1], ["three han or more", "one or two han", "no yaku"][:2], "no yaku")
        mh = pd.DataFrame([json.loads(line) for line in open("mikiri_spots.jsonl")])

        def top_tile(r):
            tiles = {int(k): v for k, v in r.act.items() if k != "reach"}
            top = max(tiles, key=tiles.get)
            if r.act.get("reach", 0) > tiles[top] and isinstance(r.reach_tile, dict):
                declare = {int(k): v for k, v in r.reach_tile.items()}
                top = max(declare, key=declare.get)
            return top
        hw = d.merge(mh, on=["g", "li", "s", "t"], how="inner")
        hw["m_tile"] = hw.apply(top_tile, axis=1)
        hw["m_safe"] = [tt in tiles for tt, tiles in zip(hw.m_tile, hw.safe_tiles)]
        hw["m_class"] = np.select([hw.m_safe, [tt in tiles for tt, tiles in zip(hw.m_tile, hw.wide_tiles)]], ["safe", "wide"], "other")
        ROWS = E.ROWS
        out["half_wait"] = {
            "dilemmas": int(len(d)), "answered": int(len(hw)),
            "mikiri_safe_pct_by_row": [pct(hw[hw.row == r].m_safe) for r in ROWS],
            "luckyj_safe_pct_by_row": [pct(d[d.row == r].safe) for r in ROWS],
            "n_by_row": [int((hw.row == r).sum()) for r in ROWS],
        }
        late = hw[hw.row != "first"]
        lc = late[late.closed & (late.value != "no yaku")]
        out["half_wait"]["mikiri_closed_with_yaku_safe_pct"] = pct(lc.m_safe)
        out["half_wait"]["closed_with_yaku_n"] = int(len(lc))
        out["half_wait"]["luckyj_closed_with_yaku_safe_pct"] = pct(lc.safe)
        out["half_wait"]["mikiri_agrees_with_luckyj_pct"] = pct(hw.m_class == np.where(hw.chose.isin(["wide", "safe"]), hw.chose, "other"))
        # the riichi dilemmas (riichi_open, LuckyJ's seat)
        rows = [json.loads(line) for line in open("riichi_open_lj.jsonl")]
        spots = []
        for r in rows:
            if r["who"] != "LuckyJ" or r["nr"] or not r["nc"] or not r["riichi_ok"] or r["was_tenpai"]:
                continue
            ok = [o for o in r["opts"] if not o["fur"]]
            widest = max((o["live"] for o in ok), default=0)
            if widest == 0:
                continue
            wide = [o for o in ok if o["live"] == widest]
            if not all(o["dc"] >= 2 for o in wide):
                continue
            safe = [o for o in ok if o["dc"] <= 1 and 1 <= o["live"] < widest]
            if not safe:
                continue
            wb, sb = {o["b"] for o in wide}, {o["b"] for o in safe}
            chose = "wide" if r["cut"] in wb else "safe" if r["cut"] in sb else "other"
            spots.append({"g": r["g"], "li": r["li"], "s": r["s"], "t": r["t"], "chose": chose, "riichi": r["riichi"],
                          "keep": max(o["live"] for o in safe) / widest, "wide_tiles": wb, "safe_tiles": sb})
        ds = pd.DataFrame(spots)
        mr = ds.merge(mh, on=["g", "li", "s", "t"], how="inner")

        def choice(r):
            tiles = {int(k): v for k, v in r.act.items() if k != "reach"}
            top = max(tiles, key=tiles.get)
            declares = r.act.get("reach", 0) > tiles[top]
            if declares and isinstance(r.reach_tile, dict):
                declare = {int(k): v for k, v in r.reach_tile.items()}
                top = max(declare, key=declare.get)
            return declares, "wide" if top in r.wide_tiles else "safe" if top in r.safe_tiles else "other"
        mr[["m_riichi", "m_chose"]] = mr.apply(choice, axis=1, result_type="expand")
        md = mr[mr.m_riichi & mr.m_chose.isin(["wide", "safe"])]
        keep = np.select([md.keep <= 0.34, md.keep <= 0.67], ["a third or less", "about half"], "two thirds or more")
        out["riichi_open"] = {"spots": int(len(ds)), "answered": int(len(mr)),
                              "mikiri_declared_pct": pct(mr.m_riichi), "luckyj_declared_pct": pct(ds.riichi),
                              "mikiri_declared_wide_pct": pct(md.m_chose == "wide"), "mikiri_declared_n": int(len(md)),
                              "luckyj_declared_wide_pct": pct(ds[ds.riichi & ds.chose.isin(["wide", "safe"])].chose == "wide"),
                              "mikiri_declared_safe_pct_by_keep": [pct(md[keep == k].m_chose == "safe") for k in ("a third or less", "about half", "two thirds or more")],
                              "n_by_keep": [int((keep == k).sum()) for k in ("a third or less", "about half", "two thirds or more")]}
    Path(out_path).write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
