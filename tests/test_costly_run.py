"""Chapter 29 of the personal guide: the ten newest games, their deal-ins sorted by Mikiri, and the riichis.

Every figure the chapter cites comes from ``analysis/costly-run-2026-10-07.json``
(``scripts/mine_costly_run.py``). The cards come from ``data/personal_guide_spots.json``.
"""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / "analysis" / "costly-run-2026-10-07.json").read_text())
SPOTS = json.loads((ROOT / "data" / "personal_guide_spots.json").read_text(encoding="utf-8"))["spots"]
PAGES = {"en": ROOT / "site" / "honver.html", "ja": ROOT / "site" / "honver-ja.html"}


def pct(v: float, digits: int = 1) -> str:
    return f"{100 * v:.{digits}f}%"


def section(lang: str) -> str:
    page = PAGES[lang].read_text(encoding="utf-8")
    start = page.index('<section class="point" id="costly-run">')
    return page[start:page.index("</section>", start)]


class TheRunTests(unittest.TestCase):
    def test_the_games(self):
        self.assertEqual((DATA["window"]["first"], DATA["window"]["last"]), ("2026-10-03 14:11", "2026-10-07 15:27"))
        recent, before = DATA["places"]["recent"], DATA["places"]["before"]
        self.assertEqual((recent["games"], recent["places"], round(recent["average"], 2)), (10, [3, 1, 1, 5], 2.8))
        self.assertEqual((before["games"], round(before["average"], 2)), (163, 2.34))

    def test_the_hands(self):
        before, recent, lj = (DATA["hands"][k] for k in ("before", "recent", "luckyj"))
        self.assertEqual((before["hands"], recent["hands"], lj["hands"]), (1690, 110, 11272))
        self.assertEqual([pct(h["won_rate"]) for h in (before, recent, lj)], ["22.5%", "23.6%", "22.9%"])
        self.assertEqual([round(h["avg_win"]) for h in (before, recent, lj)], [6420, 5777, 7317])
        self.assertEqual([pct(h["deal_in_rate"]) for h in (before, recent, lj)], ["10.9%", "17.3%", "10.3%"])
        self.assertEqual([round(h["avg_deal_in"]) for h in (before, recent, lj)], [-4769, -6921, -5308])
        self.assertEqual([round(100 * h["big_deal_in_rate"], 1) for h in (before, recent, lj)], [2.6, 9.1, 3.4])
        self.assertEqual([round(h["points_a_hand"]) for h in (before, recent, lj)], [176, -511, 363])
        # 19 deal-ins in 110 hands where the earlier rate gives about 12
        self.assertEqual((recent["dealt_in"], round(recent["hands"] * before["deal_in_rate"])), (19, 12))

    def test_mikiri_agreed_as_ever(self):
        before, recent = DATA["mortal"]["before"], DATA["mortal"]["recent"]
        self.assertEqual((recent["discards"], recent["matched"], before["discards"], before["matched"]),
                         (1241, 834, 19486, 12477))
        self.assertEqual((pct(recent["matched"] / recent["discards"]), pct(before["matched"] / before["discards"])),
                         ("67.2%", "64.0%"))
        self.assertEqual((recent["calls"], recent["calls_matched"], before["calls"], before["calls_matched"]),
                         (345, 325, 5431, 4970))
        riichis = DATA["riichis"]
        self.assertEqual((riichis["count"], riichis["mortal_low"]), (24, 4))
        self.assertGreater(riichis["lowest_agreed"], 0.94)

    def test_the_deal_ins(self):
        s = DATA["deal_in_summary"]
        self.assertEqual((s["total"], s["mortal_half"], s["mortal_low"]), (19, 10, 9))
        self.assertEqual((s["big"], s["big_mortal_half"], s["big_mortal_low"], s["big_low_paid"]), (10, 3, 7, 75900))
        self.assertEqual(round(100 * s["big_mortal_half"] / DATA["hands"]["recent"]["hands"], 1), 2.7)
        low_big = sorted(d["paid"] for d in DATA["deal_ins"] if d["paid"] >= 7000 and d["mortal"] < 0.25)
        self.assertEqual(low_big, [7700, 7700, 11600, 12000, 12300, 12300, 12300])
        # the two small ones: a 1,000 4s and a riichi for 2,900; the 5 October live chun (2,900) is Mikiri's own play now
        small = sorted((d["round"], d["tile"], d["paid"]) for d in DATA["deal_ins"] if d["mortal"] < 0.25 and d["paid"] < 7000)
        self.assertEqual(small, [("East 2-0", "4s", 1000), ("South 1-1", "6p", 2900)])
        chun = [d for d in DATA["deal_ins"] if (d["round"], d["tile"]) == ("East 4-1", "C") and d["paid"] == 2900][0]
        self.assertGreater(chun["mortal"], 0.99)

    def test_the_riichis_mortal_would_not_declare(self):
        low, agreed = (DATA["riichi_outcomes_since_january"][k] for k in ("mortal_low", "mortal_agreed"))
        self.assertEqual((low["riichis"], low["won"], low["dealt"], low["into_a_riichi"]), (90, 32, 17, 25))
        self.assertEqual((agreed["riichis"], agreed["won"], agreed["dealt"], agreed["into_a_riichi"]), (264, 136, 27, 35))
        self.assertEqual((round(low["average_turn"], 1), round(agreed["average_turn"], 1)), (9.3, 8.3))
        self.assertEqual(low["riichis"] + agreed["riichis"], 354)


class TheCardsTests(unittest.TestCase):
    cards = [s for s in SPOTS if s["chapter"] == "costly-run"]

    def test_three_cards_in_game_order(self):
        # the fourth, a furiten riichi first shown here and described wrongly, moved to chapter 31
        self.assertEqual([c["id"] for c in self.cards], ["dealer-riichi-haku", "dealer-call-7s", "dama-1p-4p"])
        self.assertIn("furiten-riichi-9p", [s["id"] for s in SPOTS if s["chapter"] == "declined-riichis"])

    def test_the_two_discards_have_a_safe_tile_and_the_riichi_is_a_close_call(self):
        verdicts = {c["id"]: c.get("verdict", "mistake") for c in self.cards}
        self.assertEqual(verdicts, {"dealer-riichi-haku": "mistake", "dealer-call-7s": "mistake",
                                    "dama-1p-4p": "close"})
        for c in self.cards[:2]:
            self.assertTrue(c["frames"][0]["better"])

    def test_both_editions_carry_the_chapter(self):
        for lang, page in PAGES.items():
            text = section(lang)
            self.assertIn('data-guide-examples="costly-run"', text, lang)
            self.assertIn("75,900", text, lang)
            for fragment in ("20", "24", "90", "354", "163", "264", "1,241", "19,486", "5,777", "7,317", "18.9"):
                self.assertIn(fragment, text, (lang, fragment))
            self.assertIn('href="#plateau"', text, lang)
            self.assertIn('id="costly-run"', page.read_text(encoding="utf-8"), lang)

    def test_the_chapter_is_listed_and_announced(self):
        for lang, page in PAGES.items():
            text = page.read_text(encoding="utf-8")
            # news, list, previous chapter's next link, and the pointer back from chapter 31
            self.assertEqual(len(re.findall(r'href="#costly-run"', text)), 4, lang)
            for fix in ("fix-29-riichis", "fix-29-count", "fix-29-declined", "fix-29-rule", "fix-29-mikiri-1", "fix-29-mikiri-2", "fix-29-mikiri-3", "fix-29-mikiri-4", "fix-29-mikiri-5", "fix-29-mikiri-6", "fix-29-mikiri-7"):
                self.assertEqual(text.count(f'id="{fix}"'), 1, (lang, fix))


if __name__ == "__main__":
    unittest.main()
