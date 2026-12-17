#!/usr/bin/env python3
"""Mikiri (Miai Mahjong by nanomena, https://riichi.miai.moe/) as an engine for the project's scripts.

Mikiri is a C++ inference engine for a transformer trained from scratch by self-play (github.com/nanomena/mikiri,
MIT; weights under the Miai Model License 1.0, which allows analysis and reports of any kind). It reads MJAI events
from one seat and returns a move with a ranked list of options and their probabilities.

The install lives in ``MIKIRI_DIR`` (default ``~/Downloads/mikiri``): the built ``libmikiri_c`` with ``mikiri.json``
beside it, the ``mikiri`` Python package from ``bindings/python`` and the ``.safetensors`` weights.

The bot ID picks the placement payoff the model plays for (``mikiri.json``; four players, in pt):

    A  +45 / 0 / -15 / -30      first-chasing
    B  +45 / +15 / -15 / -45    symmetric, like Celestial points (+50 / +20 / -20 / -50)
    C  +30 / +15 / 0 / -45      fourth-avoiding, like Jade and Tenhou
    H  same payoff as C, meant for the separate ``riichi-4p-H`` weights

Two uses:

* ``MikiriArenaEngine`` plays in libriichi's arena (``engine_type = "mjai-log"``), so ``mortal_duel.py`` can seat it
  against Mortal. The arena's log shows every hand; the engine hides the other seats' tiles before Mikiri sees them.
* ``review(events, seat)`` replays one seat of a recorded game and returns Mikiri's ranked options at each of that
  seat's decisions, the way ``mortal_engines.default_engine()`` is used through libriichi's ``Bot``.
"""

from __future__ import annotations

import json
import os
import sys
import threading

MIKIRI_DIR = os.path.expanduser(os.environ.get("MIKIRI_DIR", "~/Downloads/mikiri"))
WEIGHTS = {
    "main": "riichi-4p-2612.safetensors",
    "H": "riichi-4p-H-2612.safetensors",
}
DEFAULT_BOT = "B"
_LIB = None
_MODELS: dict[str, object] = {}
_LOCK = threading.Lock()


def library():
    global _LIB
    with _LOCK:
        if _LIB is None:
            if MIKIRI_DIR not in sys.path:
                sys.path.insert(0, MIKIRI_DIR)
            from mikiri import MikiriLibrary
            name = {"darwin": "libmikiri_c.dylib", "win32": "mikiri_c.dll"}.get(sys.platform, "libmikiri_c.so")
            _LIB = MikiriLibrary(os.path.join(MIKIRI_DIR, name))
        return _LIB


def weights_for(bot: str) -> str:
    """The H bot reads the H weights; every other bot reads the main four-player model."""
    return "H" if bot == "H" else "main"


def model(weights: str = "main"):
    lib = library()
    with _LOCK:
        if weights not in _MODELS:
            path = WEIGHTS.get(weights, weights)
            _MODELS[weights] = lib.load_file(os.path.join(MIKIRI_DIR, path) if not os.path.isabs(path) else path)
        return _MODELS[weights]


def label(bot: str = DEFAULT_BOT) -> str:
    return f"Mikiri 2612 bot {bot} ({WEIGHTS[weights_for(bot)]})"


def mask(event: dict, seat: int) -> dict:
    """The event as ``seat`` sees it: the other seats' starting hands and draws hidden, Mortal's meta dropped."""
    ev = {k: v for k, v in event.items() if k != "meta"}
    t = ev.get("type")
    if t == "start_kyoku":
        ev["tehais"] = [h if i == seat else ["?"] * len(h) for i, h in enumerate(ev["tehais"])]
    elif t == "tsumo" and ev.get("actor") != seat:
        ev["pai"] = "?"
    return ev


class MikiriArenaEngine:
    """A libriichi ``mjai-log`` engine: one Mikiri session per game, fed the new events of the kyoku at each ask."""

    engine_type = "mjai-log"

    def __init__(self, bot: str = DEFAULT_BOT, weights: str | None = None, name: str | None = None):
        self.bot = bot
        self.model = model(weights or weights_for(bot))
        self.name = name or f"mikiri-{bot}"
        self.player_ids: list[int] = []
        self.sessions: dict[int, object] = {}
        self.fed: dict[int, int] = {}  # events of the current kyoku already fed, per game index
        self.decisions = 0

    def set_player_ids(self, player_ids):
        self.player_ids = list(player_ids)

    def _session(self, index: int):
        s = self.sessions.get(index)
        if s is None:
            s = self.model.new_mjai_session(seat=self.player_ids[index], bot=self.bot, top_k=1)
            s.feed({"type": "start_game"})
            self.sessions[index] = s
            self.fed[index] = 0
        return s

    def start_game(self, index):
        old = self.sessions.pop(index, None)
        if old is not None:
            old.close()
        self._session(index)

    def end_kyoku(self, index):
        self.fed[index] = 0

    def end_game(self, index, scores):
        old = self.sessions.pop(index, None)
        if old is not None:
            old.close()

    def react_batch(self, game_states):
        out = []
        for gs in game_states:
            index = gs.game_index
            seat = self.player_ids[index]
            session = self._session(index)
            log = json.loads(gs.events_json)
            if self.fed[index] > len(log):  # a new kyoku the engine was not told about
                self.fed[index] = 0
            new = [mask(ev, seat) for ev in log[self.fed[index]:]]
            self.fed[index] = len(log)
            result = session.feed(new) if len(new) > 1 else session.feed(new[0])
            reply = result.get("reply") if result.get("acted") else None
            if reply is None:
                raise RuntimeError(f"mikiri gave no move for seat {seat} after {new[-1]}: {result}")
            self.decisions += 1
            out.append(json.dumps(reply))
        return out


def review(events: list[dict], seat: int, bot: str = DEFAULT_BOT, top_k: int = 8, weights: str | None = None):
    """Mikiri's options at each decision of ``seat`` in a recorded game (full MJAI log, any seat's view).

    Yields ``(i, options)`` where ``i`` is the index in ``events`` of the event that gave the decision and
    ``options`` is the ranked list ``[{"mjai": ..., "prob": ..., "label": ...}, ...]``. A riichi appears as one
    ``reach_dahai`` option whose ``mjai`` is a list (the reach and its discard).
    """
    m = model(weights or weights_for(bot))
    session = m.new_mjai_session(seat=seat, bot=bot, top_k=top_k)
    try:
        for i, ev in enumerate(events):
            t = ev.get("type")
            if t in ("end_kyoku", "end_game", "hora", "ryukyoku"):
                continue
            result = session.feed(mask(ev, seat))
            if result.get("acted") and result.get("top_k"):
                yield i, result["top_k"]
    finally:
        session.close()
