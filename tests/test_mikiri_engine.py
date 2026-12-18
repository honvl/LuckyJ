"""Mikiri as the project's engine: it sees only its own seat's tiles, and its options land in Mortal's 46 actions the
way the scripts read a Mortal reaction (``meta.q_values`` over the set bits of ``meta.mask_bits``)."""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import mikiri_compare as mc  # noqa: E402
import mikiri_engine as me  # noqa: E402


def opt(mjai, prob, label=""):
    return {"mjai": mjai, "prob": prob, "label": label}


class MaskTests(unittest.TestCase):
    def test_other_seats_hands_and_draws_are_hidden(self):
        start = {"type": "start_kyoku", "tehais": [["1m"] * 13, ["2p"] * 13, ["3s"] * 13, ["E"] * 13]}
        seen = me.mask(start, 2)
        self.assertEqual(seen["tehais"][2], ["3s"] * 13)
        self.assertEqual(seen["tehais"][0], ["?"] * 13)
        self.assertEqual(start["tehais"][0], ["1m"] * 13)  # the log itself is untouched
        self.assertEqual(me.mask({"type": "tsumo", "actor": 1, "pai": "5mr"}, 2)["pai"], "?")
        self.assertEqual(me.mask({"type": "tsumo", "actor": 2, "pai": "5mr"}, 2)["pai"], "5mr")

    def test_mortal_meta_is_dropped(self):
        ev = {"type": "dahai", "actor": 0, "pai": "1m", "tsumogiri": True, "meta": {"q_values": [1]}}
        self.assertNotIn("meta", me.mask(ev, 1))


class ActionTests(unittest.TestCase):
    def test_the_46_actions(self):
        self.assertEqual(me.mortal_action(opt({"type": "dahai", "pai": "1m"}, 0)), 0)
        self.assertEqual(me.mortal_action(opt({"type": "dahai", "pai": "C"}, 0)), 33)
        self.assertEqual(me.mortal_action(opt({"type": "dahai", "pai": "5sr"}, 0)), 36)
        self.assertEqual(me.mortal_action(opt({"type": "reach_dahai", "pai": "4p"}, 0)), me.RIICHI)
        self.assertEqual(me.mortal_action(opt({"type": "chi"}, 0, "chi_mid 8p")), me.CHI_MID)
        self.assertEqual(me.mortal_action(opt({"type": "chi"}, 0, "chi_low 3s (red)")), me.CHI_LOW)
        self.assertEqual(me.mortal_action(opt({"type": "kakan"}, 0)), me.KAN)
        self.assertEqual(me.mortal_action(opt({"type": "hora"}, 0)), me.HORA)
        self.assertEqual(me.mortal_action(opt({"type": "none"}, 0)), me.PASS)

    def test_a_reaction_sums_to_mortals_actions(self):
        options = [
            opt({"type": "reach_dahai", "actor": 1, "pai": "N", "tsumogiri": False}, 0.4),
            opt({"type": "reach_dahai", "actor": 1, "pai": "9p", "tsumogiri": False}, 0.1),
            opt({"type": "dahai", "actor": 1, "pai": "2s", "tsumogiri": False}, 0.3),
            opt({"type": "dahai", "actor": 1, "pai": "2s", "tsumogiri": True}, 0.2),
        ]
        r = me._reaction(1, options)
        self.assertEqual(r["type"], "reach")  # the riichi is the move; its discard follows the reach event
        legal = [a for a in range(46) if r["meta"]["mask_bits"] >> a & 1]
        self.assertEqual(legal, [19, me.RIICHI])  # 2s (tedashi and tsumogiri together), riichi
        for got, want in zip(r["meta"]["q_values"], [0.5, 0.5]):
            self.assertAlmostEqual(got, want)

    def test_a_pass_reads_as_none(self):
        r = me._reaction(0, [opt({"type": "none"}, 0.9), opt({"type": "pon", "actor": 0}, 0.1)])
        self.assertEqual(r["type"], "none")
        json.dumps(r)


class PlayedMoveTests(unittest.TestCase):
    def test_draw_call_and_pass(self):
        events = [
            {"type": "tsumo", "actor": 0, "pai": "3m"},
            {"type": "dahai", "actor": 0, "pai": "6p", "tsumogiri": False},
            {"type": "chi", "actor": 1, "target": 0, "pai": "6p", "consumed": ["4p", "5pr"]},
            {"type": "dahai", "actor": 1, "pai": "E", "tsumogiri": False},
            {"type": "tsumo", "actor": 2, "pai": "?"},
        ]
        self.assertEqual(mc.actual_action(events, 0, 0), 14)  # 6p
        self.assertEqual(mc.actual_action(events, 1, 1), me.CHI_HIGH)  # 6p on 4p-5p
        self.assertEqual(mc.actual_action(events, 1, 3), me.PASS)  # seat 3 let the 6p go
        self.assertEqual(mc.actual_action(events, 2, 1), 27)  # E after the call

    def test_passing_the_left_players_tile_then_drawing_is_a_pass(self):
        # seat 1 could chi seat 0's 6p, let it go and drew: the answer is the pass, never the discard after the draw
        events = [{"type": "dahai", "actor": 0, "pai": "6p", "tsumogiri": False},
                  {"type": "tsumo", "actor": 1, "pai": "9m"},
                  {"type": "dahai", "actor": 1, "pai": "9m", "tsumogiri": True}]
        self.assertEqual(mc.actual_action(events, 0, 1), me.PASS)
        self.assertEqual(mc.actual_action(events, 1, 1), 8)  # the draw's own decision is the 9m

    def test_a_pass_under_a_higher_claim_is_unknown(self):
        ron = [{"type": "dahai", "actor": 0, "pai": "6p", "tsumogiri": False},
               {"type": "hora", "actor": 2, "target": 0}]
        pon = [ron[0], {"type": "pon", "actor": 2, "target": 0, "pai": "6p", "consumed": ["6p", "6p"]}]
        draw = [ron[0], {"type": "tsumo", "actor": 1, "pai": "?"}]
        self.assertTrue(mc.overridden(ron, 0, 3, {me.PON: .1, me.PASS: .9}))   # a ron outranks the pon
        self.assertTrue(mc.overridden(pon, 0, 1, {me.CHI_LOW: .1, me.PASS: .9}))  # a pon outranks the chi
        self.assertFalse(mc.overridden(ron, 0, 3, {me.HORA: .9, me.PASS: .1}))  # two can ron: this seat passed
        self.assertFalse(mc.overridden(draw, 0, 3, {me.PON: .1, me.PASS: .9}))

    def test_riichi(self):
        events = [{"type": "tsumo", "actor": 2, "pai": "1s"}, {"type": "reach", "actor": 2},
                  {"type": "dahai", "actor": 2, "pai": "5sr", "tsumogiri": False}]
        self.assertEqual(mc.actual_action(events, 0, 2), me.RIICHI)
        self.assertEqual(mc.actual_action(events, 1, 2), 36)


if __name__ == "__main__":
    unittest.main()
