#!/usr/bin/env python3
"""Mortal-S42 and Mikiri on the same recorded decisions: how often each names the move the player made.

For every decision of the chosen seat with two or more legal actions, both models' reactions are read in Mortal's
46-action space (``mikiri_engine.MikiriBot`` reports Mikiri there) and set against the move that followed in the
log. One JSON row per decision goes to OUT.jsonl; ``--report`` sums them.

    .venv/bin/python scripts/mikiri_compare.py OUT.jsonl --luckyj [--limit 70]   # LuckyJ's Tenhou games
    .venv/bin/python scripts/mikiri_compare.py OUT.jsonl --mjai A.jsonl:SEAT ... # any MJAI logs
    .venv/bin/python scripts/mikiri_compare.py OUT.jsonl --report
"""

from __future__ import annotations

import gzip
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import mikiri_engine as me  # noqa: E402

CALLS = {"chi", "pon", "daiminkan"}


def chi_kind(ev: dict) -> int:
    nums = sorted(int(t[0]) for t in ev["consumed"])
    called = int(ev["pai"][0])
    return me.CHI_LOW if called < nums[0] else me.CHI_HIGH if called > nums[1] else me.CHI_MID


def actual_action(events: list[dict], i: int, seat: int) -> int | None:
    """The Mortal action the seat took at the decision raised by ``events[i]``."""
    ev = events[i]
    own_turn = (ev["type"] == "tsumo" and ev.get("actor") == seat) or \
        (ev.get("actor") == seat and ev["type"] in CALLS | {"reach"})
    for nxt in events[i + 1:]:
        t, actor = nxt["type"], nxt.get("actor")
        if t in ("hora",) and actor == seat:
            return me.HORA
        if t == "ryukyoku" and own_turn:
            return me.RYUKYOKU
        if t in ("end_kyoku", "hora", "ryukyoku", "start_kyoku"):
            return None if own_turn else me.PASS
        if actor != seat:
            if own_turn:
                return None
            return me.PASS  # another seat moved first: the seat let the tile go
        if t == "tsumo" and not own_turn:
            return me.PASS  # the seat drew its own tile: it passed the chi (or pon) the last discard offered
        if t == "dahai":
            return me.mortal_action({"mjai": nxt, "label": ""})
        if t == "reach":
            return me.RIICHI
        if t in ("ankan", "kakan", "daiminkan"):
            return me.KAN
        if t == "pon":
            return me.PON
        if t == "chi":
            return chi_kind(nxt)
    return None


_CLAIM = {"hora": 3, "pon": 2, "daiminkan": 2, "chi": 1}


def overridden(events: list[dict], i: int, seat: int, legal) -> bool:
    """A pass that cannot be read from the log: another seat took the tile with a claim that outranks one the seat
    could have made (a ron over its pon, a pon over its chi), so the seat may have asked and lost. The Miai viewer
    leaves these out the same way."""
    nxt = events[i + 1] if i + 1 < len(events) else None
    if nxt is None or nxt.get("actor") == seat or nxt["type"] not in _CLAIM:
        return False
    mine = [3 if a == me.HORA else 2 if a in (me.PON, me.KAN) else 1
            for a in legal if a in (me.HORA, me.PON, me.KAN, me.CHI_LOW, me.CHI_MID, me.CHI_HIGH)]
    return any(c < _CLAIM[nxt["type"]] for c in mine)


def decode(raw: str | None):
    if not raw:
        return None
    r = json.loads(raw)
    meta = r.get("meta") or {}
    mask = int(meta.get("mask_bits") or 0)
    legal = [a for a in range(46) if mask >> a & 1]
    q = meta.get("q_values") or []
    return dict(zip(legal, map(float, q))) if len(legal) == len(q) else None


def entropy(p: dict) -> float:
    return -sum(x * math.log(x) for x in p.values() if x > 0)


def compare(events: list[dict], seat: int, log_id: str, engine, out):
    from libriichi.mjai import Bot
    mortal, mikiri = Bot(engine, seat), me.MikiriBot(seat)
    n = 0
    try:
        for i, ev in enumerate(events):
            line = json.dumps(ev, ensure_ascii=False)
            pm, pk = decode(mortal.react(line, can_act=True)), decode(mikiri.react(line, can_act=True))
            if not pm or not pk or len(pm) < 2:
                continue
            if set(pm) != set(pk):
                raise RuntimeError(f"{log_id} event {i}: legal actions differ {sorted(pm)} vs {sorted(pk)}")
            played = actual_action(events, i, seat)
            if played is None or played not in pm:
                continue
            if played == me.PASS and overridden(events, i, seat, pm):
                continue
            out.write(json.dumps({
                "log": log_id, "i": i, "seat": seat, "kind": "draw" if ev["type"] == "tsumo" else
                "riichi_discard" if ev["type"] == "reach" else "after_call" if ev["type"] in CALLS else "call",
                "played": played, "mortal": max(pm, key=pm.get), "mikiri": max(pk, key=pk.get),
                "p_mortal": round(pm[played], 5), "p_mikiri": round(pk[played], 5),
                "tv": round(0.5 * sum(abs(pm[a] - pk[a]) for a in pm), 5),
                "top_mortal": round(max(pm.values()), 5), "top_mikiri": round(max(pk.values()), 5),
                "ent_mortal": round(entropy(pm), 5), "ent_mikiri": round(entropy(pk), 5),
            }) + "\n")
            n += 1
    finally:
        mikiri.close()
    return n


def report(path: str):
    rows = [json.loads(l) for l in open(path) if l.strip()]
    groups = defaultdict(list)
    for r in rows:
        groups["all"].append(r)
        groups[r["kind"]].append(r)
    for name, rs in groups.items():
        n = len(rs)
        top_m = sum(r["mortal"] == r["played"] for r in rs) / n
        top_k = sum(r["mikiri"] == r["played"] for r in rs) / n
        same = sum(r["mortal"] == r["mikiri"] for r in rs) / n
        ll_m = sum(math.log(max(r["p_mortal"], 1e-6)) for r in rs) / n
        ll_k = sum(math.log(max(r["p_mikiri"], 1e-6)) for r in rs) / n
        # where the two disagree, which one names the played move
        dis = [r for r in rs if r["mortal"] != r["mikiri"]]
        dm = sum(r["mortal"] == r["played"] for r in dis)
        dk = sum(r["mikiri"] == r["played"] for r in dis)
        print(f"{name:15s} n={n:6d}  played move first: Mortal {top_m:.3f}  Mikiri {top_k:.3f}  "
              f"models agree {same:.3f}  mean ln p(played): Mortal {ll_m:.3f} Mikiri {ll_k:.3f}  "
              f"disagreements {len(dis)}: Mortal right {dm}, Mikiri right {dk}")
        spread = [r for r in rs if "top_mortal" in r]
        if spread and name == "all":
            m = len(spread)
            for who in ("mortal", "mikiri"):
                print(f"{'':15s} {who:6s}: mean top probability {sum(r['top_' + who] for r in spread) / m:.3f}  "
                      f"mean entropy {sum(r['ent_' + who] for r in spread) / m:.3f}  played move under 10% "
                      f"{sum(r['p_' + who] < 0.10 for r in spread) / m:.3f}  under 25% "
                      f"{sum(r['p_' + who] < 0.25 for r in spread) / m:.3f}")
            print(f"{'':15s} mean total variation between the models {sum(r['tv'] for r in spread) / m:.3f}")
    print("games", len({r['log'] for r in rows}))


if __name__ == "__main__":
    args = sys.argv[1:]
    out_path = args.pop(0)
    if "--report" in args:
        report(out_path)
        sys.exit()
    import mortal_engines
    # Mortal-S42 by name: the project's default reviewer is Mikiri itself since 17 December 2026
    mortal_engines.install_libriichi_aliases()
    engine = mortal_engines.with_probabilities(mortal_engines.q_engine(mortal_engines.S42_WEIGHTS, "s42", False))
    jobs = []
    if "--luckyj" in args:
        import build_mortal_analysis as bma
        raw = json.load(open(bma.DEFAULT_EXAMPLES))
        seen = {}
        for rows in raw.values():
            for ex in rows if isinstance(rows, list) else [rows]:
                if isinstance(ex, dict) and ex.get("paifu"):
                    seen.setdefault(bma.log_id_from_paifu(ex["paifu"]), bma.tw_from_paifu(ex["paifu"]))
        limit = int(args[args.index("--limit") + 1]) if "--limit" in args else len(seen)
        for log_id, tw in sorted(seen.items())[:limit]:
            events = bma.load_log(bma.DEFAULT_LOG_DIR / f"{log_id}.json.gz")
            jobs.append((log_id, events, bma.actor_for_luckyj(events, tw)))
    if "--mjai" in args:
        for spec in args[args.index("--mjai") + 1:]:
            if spec.startswith("--"):
                break
            path, seat = spec.rsplit(":", 1)
            opener = gzip.open if path.endswith(".gz") else open
            with opener(path, "rt") as fh:
                jobs.append((Path(path).name, [json.loads(l) for l in fh if l.strip()], int(seat)))
    done = set()
    if Path(out_path).exists():
        done = {(r["log"], r["seat"]) for r in map(json.loads, filter(str.strip, open(out_path)))}
    with open(out_path, "a") as out:
        for k, (log_id, events, seat) in enumerate(jobs, 1):
            if (log_id, seat) in done:
                continue
            n = compare(events, seat, log_id, engine, out)
            out.flush()
            print(k, "of", len(jobs), log_id, n, "decisions", flush=True)
