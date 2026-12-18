#!/usr/bin/env python3
"""Ask Mikiri's two bots about the worked hands of chapters 54 and 55.

Bot B prices the places evenly (+45 / +15 / -15 / -45, like Celestial points) and bot C puts a fourth three gaps
under a third (+30 / +15 / 0 / -45, like Saint 3 points). They are one network with two price lists, so a hand where
they answer differently is a hand the prices alone move. Each hand is a game of the user's, a round and the user's
turn number; the game is replayed up to that turn, once for each bot.

    .venv/bin/python scripts/mikiri_worked_hands.py [OUT.json]

Writes ``analysis/mikiri-worked-hands-2026-12-18.json``: per hand and bot, the probability of each action (the top
five, and the user's own action), where a riichi counts as one action as in ``build_replays.py``.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

OUT = ROOT / "analysis" / "mikiri-worked-hands-2026-12-18.json"
MANIFEST = ROOT / "data" / "self_games" / "majsoul" / "index.json"
HANDS = {
    "throne-room": ("261002-b0ec9f2d-52a2-4578-b351-df6475cc8b35", "South 3-0", 14),
    "throne-strategy-push": ("261103-82cf8c27-9a05-4d52-b545-507700652102", "South 3-2", 16),
    "throne-strategy-fold": ("261123-47e5a817-2d01-4e44-bf2a-35cbd556a801", "South 4-0", 15),
}


def hero_turns(hand: dict, hero: int) -> list[int]:
    turns, n = [], 0
    for e in hand["ev"]:
        if e[1] == hero and e[0] in ("t", "c", "p", "m"):
            n += 1
        turns.append(n)
    return turns


def ask(uuid: str, rnd: str, turn: int, bot: str) -> dict:
    import build_replays as br
    import mikiri_engine

    row = next(g for g in json.loads(MANIFEST.read_text(encoding="utf-8")) if g["uuid"] == uuid)
    game = br.build_game(row)
    hero = game["hero"]
    target = next(h for h, hand in enumerate(game["hands"]) if hand["round"] == rnd)
    turns = hero_turns(game["hands"][target], hero)
    player = mikiri_engine.MikiriReviewer(bot).new_bot(hero)
    try:
        for h, i, ev in br.mjai_events(game):
            if h is not None and h > target:
                break
            raw = player.react(json.dumps(ev, ensure_ascii=False), can_act=True)
            if not raw or i is None or h != target or turns[i] != turn:
                continue
            probs = br.decode(json.loads(raw))
            if len(probs) < 2:
                continue
            you = br.actual_action(game["hands"][target], i, hero)
            return {"bot": bot, "you": you, "p_you": round(dict(probs).get(you, 0.0), 4),
                    "top": [[a, round(p, 4)] for a, p in probs[:5]]}
    finally:
        player.close()
    raise SystemExit(f"{uuid} {rnd} turn {turn}: no decision found")


def main() -> None:
    out_path = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    out = {}
    for key, (uuid, rnd, turn) in HANDS.items():
        out[key] = {"game": uuid, "round": rnd, "turn": turn, "bots": {b: ask(uuid, rnd, turn, b) for b in "BC"}}
        print(key, {b: out[key]["bots"][b]["top"][:2] for b in "BC"}, file=sys.stderr)
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(out_path)


if __name__ == "__main__":
    main()
