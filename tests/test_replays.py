"""The site's own replays (site/replays/, scripts/build_replays.py, site/replay.js) hold together.

Each event stream must replay tile by tile, the scores must carry from hand to hand, every Mortal
decision must include the choice you made, and every "Replay this hand" link in the guide must land
on the turn its card discusses, with the tile the card says you cut.
"""

import json
import re
import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_replays as br  # noqa: E402
import tenhou_replay as tr  # noqa: E402

SITE = ROOT / "site"
REPLAYS = SITE / "replays"
FIXTURES = ROOT / "tests" / "fixtures"
MANIFEST = ROOT / "data/self_games/majsoul/index.json"


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def games():
    index = load(REPLAYS / "index.json")
    return [(entry, load(REPLAYS / f"{entry['id']}.json")) for entry in index["games"]]


def fixture_hand(name):
    log = load(FIXTURES / f"{name}.json")["log"]
    return log[0] if isinstance(log[0][0], list) else log


def hero_turns(hand, hero):
    """Your turn number at each event, counted as replay.js and the guide count it."""
    turns, turn = [], 0
    for e in hand["ev"]:
        if e[1] == hero and ((e[0] == "t" and len(e) < 4) or e[0] in ("c", "p", "m")):
            turn += 1
        turns.append(turn)
    return turns


class ConverterTests(unittest.TestCase):
    def test_open_kan_turns_its_dora_after_the_discard(self):
        log = fixture_hand("daiminkan-hand")
        events = br.linearise(log)
        kan = next(i for i, e in enumerate(events) if e[0] == "m")
        self.assertEqual(events[kan][1:4], [0, 1, "P"])
        self.assertEqual(events[kan + 1][:2], ["t", 0])
        self.assertEqual(events[kan + 1][3], 1)  # the replacement draw
        self.assertEqual(events[kan + 2][:2], ["d", 0])
        self.assertEqual(events[kan + 3], ["dora", br.site_tile(log[2][1])])

    def test_pon_takes_the_tile_over_a_pending_chi(self):
        events = br.linearise(fixture_hand("pon-over-chi-hand"))
        calls = [e for e in events if e[0] in ("c", "p")]
        self.assertEqual(calls[0], ["p", 3, 0, "5m", ["5mr", "5m"]])
        self.assertEqual(calls[1][:4], ["c", 1, 0, "5m"])

    def test_ronned_declaration_puts_no_stick_down(self):
        log = fixture_hand("riichi_ronned-hand")
        events = br.linearise(log)
        end = br.hand_end(log, events)
        br.drop_ronned_declaration(events, end)
        self.assertIn(["r", 2], events)
        self.assertNotIn(["ra", 2], events)
        self.assertIn(["ra", 0], events)

    def test_mjai_announces_an_open_kan_dora_before_the_discard(self):
        # Mahjong Soul turns it with the discard and libriichi's arena announces it before the dahai: the kan
        # caller chose the discard on the tsumo, and the other seats see the new dora when they decide to call.
        hands = br.build_hands({"log": [fixture_hand("daiminkan-hand")]})
        events = [ev for _, _, ev in br.mjai_events({"hands": hands})]
        kan = next(i for i, e in enumerate(events) if e["type"] == "daiminkan")
        self.assertEqual([e["type"] for e in events[kan:kan + 4]], ["daiminkan", "tsumo", "dora", "dahai"])

    def test_second_added_kan_turns_the_first_kans_dora_after_it(self):
        # Tenhou (and Mahjong Soul, which turns kan dora the same way): the first kan's dora waits until no one
        # robs the second, and the second kan's dora comes with the discard.
        hands = br.build_hands({"log": [fixture_hand("kakan-after-kakan-hand")]})
        events = [ev for _, _, ev in br.mjai_events({"hands": hands})]
        first = next(i for i, e in enumerate(events) if e["type"] == "kakan")
        self.assertEqual([e["type"] for e in events[first:first + 7]],
                         ["kakan", "tsumo", "kakan", "dora", "tsumo", "dora", "dahai"])

    def test_mortal_review_reads_the_games_like_the_replays(self):
        from tenhou6_to_mjai import convert

        events = convert({"log": [fixture_hand("riichi_ronned-hand")]})
        self.assertIn({"type": "reach", "actor": 2}, events)
        self.assertNotIn({"type": "reach_accepted", "actor": 2}, events)
        calls = [e for e in convert({"log": [fixture_hand("pon-over-chi-hand")]}) if e["type"] in ("chi", "pon")]
        self.assertEqual(calls[0], {"type": "pon", "actor": 3, "target": 0, "pai": "5m", "consumed": ["5mr", "5m"]})
        self.assertEqual([calls[1]["type"], calls[1]["actor"], calls[1]["target"]], ["chi", 1, 0])

    def test_point_text(self):
        self.assertEqual(br.points_text("30符3飜3900点∀"), "30 fu 3 han, 3,900 all")
        self.assertEqual(br.points_text("満貫2000-4000点"), "mangan, 2,000/4,000")
        self.assertEqual(br.points_text("跳満18000点"), "haneman, 18,000")

    def test_chi_kind(self):
        self.assertEqual(br.chi_kind("3m", ["4m", "5m"]), "chi-low")
        self.assertEqual(br.chi_kind("5pr", ["4p", "6p"]), "chi-mid")
        self.assertEqual(br.chi_kind("7s", ["5s", "6s"]), "chi-high")


class ReplayFileTests(unittest.TestCase):
    def test_index_lists_every_file(self):
        listed = {entry["id"] for entry in load(REPLAYS / "index.json")["games"]}
        files = {p.stem for p in REPLAYS.glob("*.json") if p.name != "index.json"}
        self.assertEqual(listed, files)
        self.assertGreater(len(files), 100)

    def test_opponents_are_unnamed(self):
        for entry, game in games():
            with self.subTest(game=entry["id"]):
                names = [p["name"] for p in game["players"]]
                self.assertEqual(names[game["hero"]], "Honver")
                self.assertEqual([n for s, n in enumerate(names) if s != game["hero"]], [None, None, None])

    def test_events_replay_tile_by_tile(self):
        # The same bookkeeping as replay.js's apply(): every tile that leaves a hand must be in it.
        for entry, game in games():
            for hand in game["hands"]:
                with self.subTest(game=entry["id"], hand=hand["round"]):
                    tiles = [Counter(h) for h in hand["haipai"]]
                    melds = [0, 0, 0, 0]

                    def take(seat, tile):
                        self.assertGreater(tiles[seat][tile], 0, f"{tile} not in seat {seat}'s hand")
                        tiles[seat][tile] -= 1

                    for e in hand["ev"]:
                        kind, seat = e[0], e[1]
                        if kind == "t":
                            tiles[seat][e[2]] += 1
                        elif kind == "d":
                            take(seat, e[2])
                        elif kind in ("c", "p", "m"):
                            for t in e[4]:
                                take(seat, t)
                            melds[seat] += 1
                        elif kind == "a":
                            for t in e[2]:
                                take(seat, t)
                            melds[seat] += 1
                        elif kind == "k":
                            take(seat, e[2])
                    for seat in range(4):
                        self.assertIn(sum(tiles[seat].values()) + 3 * melds[seat], (13, 14))

    def test_scores_carry_from_hand_to_hand(self):
        for entry, game in games():
            with self.subTest(game=entry["id"]):
                for a, b in zip(game["hands"], game["hands"][1:]):
                    self.assertEqual(a["after"], b["scores"], a["round"])
                # Riichi sticks left on the table at the end go to first place.
                last = game["hands"][-1]
                left = last["sticks"] + sum(1 for e in last["ev"] if e[0] == "ra")
                if last["end"]["kind"] == "win":
                    left = 0
                self.assertEqual(sum(game["final"]), sum(last["after"]) + 1000 * left)

    def test_decisions_include_your_choice(self):
        for entry, game in games():
            for hand in game["hands"]:
                for d in hand["ai"]:
                    with self.subTest(game=entry["id"], hand=hand["round"], event=d["i"]):
                        actions = [a for a, _ in d["p"]]
                        self.assertIn(d["you"], actions)
                        probs = [p for _, p in d["p"]]
                        self.assertEqual(probs, sorted(probs, reverse=True))
                        self.assertTrue(0 <= d["i"] < len(hand["ev"]))

    def test_index_counts_match_the_files(self):
        for entry, game in games():
            with self.subTest(game=entry["id"]):
                # "model" names the reviewer that rated the game; the builder adds it beside the counts and in the
                # game file. Since the rebuild of 17 December 2026 it is Mikiri, whose bot prices the places as the
                # room does: B (even gaps) in the Throne room, C (a costly fourth) in the Jade room.
                self.assertEqual({k: v for k, v in entry.items() if k != "model"}, br.summarise(game))
                bot = "B" if game["room"] == "Throne South" else "C"
                self.assertEqual(entry["model"], f"Mikiri 2612 bot {bot} (riichi-4p-2612.safetensors)")
                self.assertEqual(game["model"], entry["model"])

    def test_flag_threshold_matches_the_viewer(self):
        script = (SITE / "replay.js").read_text(encoding="utf-8")
        match = re.search(r"const FLAG_BELOW = ([0-9.]+);", script)
        self.assertEqual(float(match.group(1)), br.FLAG_BELOW)

    def test_every_choice_carries_the_weight_of_its_moment(self):
        """``w`` = [weight, your discard number, shanten, threat], with the table read again from the events."""
        for entry, game in games():
            hero = game["hero"]
            for hand in game["hands"]:
                for d in hand["ai"]:
                    with self.subTest(game=entry["id"], hand=hand["round"], event=d["i"]):
                        weight, discard, shanten, threat = d["w"]
                        seen = hand["ev"][:d["i"] + 1]
                        self.assertEqual(discard, 1 + sum(1 for e in seen[:-1] if e[0] == "d" and e[1] == hero))
                        self.assertIn(shanten, (0, 1, 2, 3))
                        calls = Counter(e[1] for e in seen if e[0] in ("c", "p", "m") and e[1] != hero)
                        riichi = any(e[0] == "r" and e[1] != hero for e in seen)
                        self.assertEqual(threat, 2 if riichi else 1 if calls and max(calls.values()) >= 2 else 0)
                        self.assertEqual(weight, round(br.importance_weight(discard, shanten, threat), 1))

    def test_weight_grows_with_the_turn_the_hand_and_the_threat(self):
        self.assertLess(br.importance_weight(3, 2, 0), br.importance_weight(12, 2, 0))
        self.assertLess(br.importance_weight(8, 3, 0), br.importance_weight(8, 2, 0))
        self.assertLess(br.importance_weight(8, 1, 0), br.importance_weight(8, 0, 0))
        self.assertLess(br.importance_weight(8, 1, 0), br.importance_weight(8, 1, 1))
        self.assertLess(br.importance_weight(8, 1, 1), br.importance_weight(8, 1, 2))
        self.assertEqual(br.importance_weight(8, 7, 0), br.importance_weight(8, 3, 0))

    def test_weight_is_the_formula_the_analysis_tested(self):
        import fit_importance as fi
        self.assertEqual(br.IMPORTANCE_TURN, fi.WUB_THREAT["turn"])
        self.assertEqual(br.IMPORTANCE_SHANTEN[:3],
                         (fi.WUB_THREAT["tenpai"], fi.WUB_THREAT["1 away"], fi.WUB_THREAT["2 away"]))
        self.assertEqual(br.IMPORTANCE_SHANTEN[3], 0.0)
        self.assertEqual(br.IMPORTANCE_TENPAI_READ, fi.WUB_TENPAI_READ)
        self.assertEqual(br.IMPORTANCE_THREAT, tuple(fi.ASSUMED_TENPAI[k] for k in (0, 1, 2)))

    def test_weights_come_out_the_same_when_computed_again(self):
        try:
            import libriichi  # noqa: F401
        except ImportError:
            self.skipTest("needs libriichi")
        every = games()
        for entry, game in every[::max(1, len(every) // 12)]:
            with self.subTest(game=entry["id"]):
                stored = [d.pop("w") for hand in game["hands"] for d in hand["ai"]]
                self.assertEqual(br.add_importance(game), len(stored))
                self.assertEqual([d["w"] for hand in game["hands"] for d in hand["ai"]], stored)

    def test_viewer_lists_the_costliest_flagged_choice_first(self):
        script = (SITE / "replay.js").read_text(encoding="utf-8")
        self.assertIn("flagged.sort((a, b) => b.cost - a.cost)", script)
        shanten = re.search(r"const SHANTEN_WORDS = \[(.*?)\];", script).group(1)
        threat = re.search(r"const THREAT_WORDS = \[(.*?)\];", script).group(1)
        self.assertEqual(len(re.findall(r'"[^"]*"', shanten)), len(br.IMPORTANCE_SHANTEN))
        self.assertEqual(len(re.findall(r'"[^"]*"', threat)), len(br.IMPORTANCE_THREAT))


class TurnCountTests(unittest.TestCase):
    """replay.js labels every player's turn (labelTurns): a draw from the wall or a call adds one."""

    @unittest.skipUnless(MANIFEST.exists(), "needs the Mahjong Soul records in data/self_games/majsoul")
    def test_every_players_turn_matches_the_guides_count(self):
        rows = {row["uuid"]: row for row in load(MANIFEST)}
        for entry, game in games():
            logs = load(ROOT / rows[entry["id"]]["file"])["log"]
            self.assertEqual(len(logs), len(game["hands"]))
            for log, hand in zip(logs, game["hands"]):
                with self.subTest(game=entry["id"], hand=hand["round"]):
                    turns, cut, ours = [0, 0, 0, 0], [0, 0, 0, 0], []
                    for e in hand["ev"]:
                        if (e[0] == "t" and len(e) < 4) or e[0] in ("c", "p", "m"):
                            turns[e[1]] += 1
                        elif e[0] == "d":
                            cut[e[1]] += 1
                            ours.append((e[1], turns[e[1]], e[2]))
                            # After a cut, the turn is the tiles cut: the pond plus tiles called out of it.
                            self.assertEqual(cut[e[1]], turns[e[1]])
                    theirs = [(ev["seat"], ev["turn"], br.site_tile(ev["tile"])) for ev in tr.replay(log)["events"]]
                    self.assertEqual(ours, theirs)


class GuideLinkTests(unittest.TestCase):
    """Every guide card links to replay.html?g=<uuid>&r=<round>&t=<turn>, plus at=call for a call frame
    (site/honver.js replayHref)."""

    def test_guide_links_land_on_the_turn_they_discuss(self):
        guide = load(SITE / "honver-guide.json")
        for chapter, examples in guide["chapters"].items():
            for example in examples:
                path = REPLAYS / f"{example['game']['uuid']}.json"
                self.assertTrue(path.exists(), example["id"])
                game = load(path)
                hero = game["hero"]
                hand = next((h for h in game["hands"] if h["round"] == example["round"]), None)
                self.assertIsNotNone(hand, f"{example['id']}: no {example['round']}")
                turns = hero_turns(hand, hero)
                for frame in example["frames"]:
                    with self.subTest(example=example["id"], turn=frame["turn"]):
                        start = next(i for i, e in enumerate(hand["ev"])
                                     if turns[i] == frame["turn"] and e[1] == hero and e[0] in ("t", "c", "p", "m"))
                        start_kind = hand["ev"][start][0]
                        if frame["kind"] == "call":
                            self.assertIn(start_kind, ("c", "p", "m"))
                            self.assertEqual(hand["ev"][start][3].replace("r", ""), frame["you"]["tile"].replace("r", ""))
                            continue
                        # A turn opens on your draw, or on your call when the cut after it is the question.
                        self.assertIn(start_kind, ("t", "c", "p"))
                        cut = next(e for e in hand["ev"][start:] if e[0] == "d" and e[1] == hero)
                        self.assertEqual(cut[2], frame["you"]["tile"])

    def test_chapter_links_land_on_the_turn_they_name(self):
        """Links in the guide's prose: t= opens your turn (at=call on the discard you called), e= opens one
        event, and data-you is what you played there."""
        from html.parser import HTMLParser
        from urllib.parse import parse_qs, urlsplit

        class Links(HTMLParser):
            def __init__(self):
                super().__init__(convert_charrefs=True)
                self.found = []

            def handle_starttag(self, tag, attrs):
                attrs = dict(attrs)
                if tag == "a" and attrs.get("href", "").startswith("replay.html?"):
                    self.found.append(attrs)

        parser = Links()
        for name in ("honver.html", "honver-ja.html"):
            parser.feed((SITE / name).read_text(encoding="utf-8"))
        self.assertGreater(len(parser.found), 40)
        for attrs in parser.found:
            href = attrs["href"]
            with self.subTest(href=href):
                q = {k: v[0] for k, v in parse_qs(urlsplit(href).query).items()}
                path = REPLAYS / f"{q['g']}.json"
                self.assertTrue(path.exists())
                game = load(path)
                hero = game["hero"]
                hand = next((h for h in game["hands"] if h["round"] == q["r"]), None)
                self.assertIsNotNone(hand)
                you = attrs.get("data-you")
                if "e" in q:
                    self.assertEqual(hand["ev"][int(q["e"])][0], "d")
                    continue
                if "t" not in q:
                    continue
                turns = hero_turns(hand, hero)
                start = next(i for i, e in enumerate(hand["ev"])
                             if turns[i] == int(q["t"]) and e[1] == hero and e[0] in ("t", "c", "p", "m"))
                if q.get("at") == "call":
                    self.assertIn(hand["ev"][start][0], ("c", "p", "m"))
                    if you:
                        self.assertEqual(hand["ev"][start][3].replace("r", ""), you)
                elif you:
                    cut = next(e for e in hand["ev"][start:] if e[0] == "d" and e[1] == hero)
                    self.assertEqual(cut[2], you)

    def test_guide_cards_link_to_the_replays(self):
        script = (SITE / "honver.js").read_text(encoding="utf-8")
        self.assertIn("replay.html?", script)
        self.assertNotIn("Open the game in Mahjong Soul", script)


if __name__ == "__main__":
    unittest.main()
