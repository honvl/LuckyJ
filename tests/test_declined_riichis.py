"""Chapter 31 of the personal guide: the riichis Mikiri would not declare, and four checks to make first.

Every figure the chapter cites comes from ``analysis/declined-riichis-2026-10-07.json``
(``scripts/mine_declined_riichis.py``). The cards come from ``data/personal_guide_spots.json``.
"""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / "analysis" / "declined-riichis-2026-10-07.json").read_text())
SPOTS = json.loads((ROOT / "data" / "personal_guide_spots.json").read_text(encoding="utf-8"))["spots"]
PAGES = {"en": ROOT / "site" / "honver.html", "ja": ROOT / "site" / "honver-ja.html"}
SCREENS = {
    "furiten": lambda r: bool(r["furiten"]),
    "late": lambda r: r["turn"] >= 13,
    "thin_with_yaku": lambda r: r["live"] <= 3 and r["yaku"],
    "into_a_riichi": lambda r: r["into_a_riichi"] and r["live"] <= 3,
}


def section(lang: str) -> str:
    page = PAGES[lang].read_text(encoding="utf-8")
    start = page.index('<section class="point" id="declined-riichis">')
    return page[start:page.index("</section>", start)]


def tally(rows: list[dict]) -> tuple[int, int, int, int]:
    return (len(rows), sum(1 for r in rows if r["mortal"] < 0.25),
            sum(1 for r in rows if r["result"] == "won"), sum(1 for r in rows if r["result"] == "dealt"))


class TheChecksTests(unittest.TestCase):
    rows = DATA["riichis"]

    def test_the_table(self):
        self.assertEqual(tally(self.rows), (354, 90, 168, 44))
        self.assertEqual([tally([r for r in self.rows if f(r)]) for f in SCREENS.values()],
                         [(4, 1, 0, 1), (30, 13, 2, 7), (29, 18, 12, 5), (10, 9, 1, 3)])
        flagged = [r for r in self.rows if any(f(r) for f in SCREENS.values())]
        self.assertEqual(tally(flagged), (64, 34, 14, 13))
        self.assertEqual(tally([r for r in self.rows if r not in flagged]), (290, 56, 154, 31))
        self.assertEqual({k: DATA["screens"][k]["riichis"] for k in SCREENS}, {"furiten": 4, "late": 30, "thin_with_yaku": 29, "into_a_riichi": 10})

    def test_the_split_by_yaku(self):
        flagged = [r for r in self.rows if any(f(r) for f in SCREENS.values())]
        with_yaku = [r for r in flagged if r["yaku"]]
        without = [r for r in flagged if not r["yaku"]]
        rest = [r for r in self.rows if r not in flagged and r["yaku"]]
        self.assertEqual((len(with_yaku), sum(1 for r in with_yaku if r["result"] == "won")), (48, 14))
        self.assertEqual((len(rest), sum(1 for r in rest if r["result"] == "won")), (159, 91))
        self.assertEqual((len(without), sum(1 for r in without if r["result"] == "won")), (16, 0))

    def test_the_declined_riichis_that_trip_nothing(self):
        declined = [r for r in self.rows if r["mortal"] < 0.25]
        self.assertEqual(sum(1 for r in declined if not any(f(r) for f in SCREENS.values())), 56)

    def test_the_furiten_riichis(self):
        furiten = DATA["furiten_riichis"]
        self.assertEqual([(r["round"], r["result"]) for r in furiten if r["date"] == "2026-10-07 15:27"],
                         [("South 2-1", "dealt")])
        # the chapter says 93% to 100%
        self.assertEqual(sorted(int(100 * r["mortal"] + 0.5) for r in furiten if r["mortal"] >= 0.25), [93, 100, 100])
        self.assertEqual(sum(1 for r in furiten if r["result"] == "won"), 0)
        # the 15:27 hand: a 9p thrown on the 3rd turn
        mine = [r for r in furiten if r["date"] == "2026-10-07 15:27"][0]
        self.assertEqual((mine["waits"], mine["furiten"], mine["live"]), (["6p", "9p"], ["9p"], 5))

    def test_the_late_riichis(self):
        late = [r for r in self.rows if r["turn"] >= 13]
        self.assertEqual(sum(1 for r in late if r["result"] == "won"), 2)
        self.assertEqual(sum(1 for r in late if r["result"] == "dealt"), 7)

    def test_the_90_and_the_264(self):
        low = [r for r in self.rows if r["mortal"] < 0.25]
        high = [r for r in self.rows if r["mortal"] >= 0.25]
        self.assertEqual((tally(low), tally(high)), ((90, 90, 32, 17), (264, 0, 136, 27)))
        flagged = lambda r: any(f(r) for f in SCREENS.values())
        self.assertEqual(tally([r for r in low if flagged(r)]), (34, 34, 6, 9))
        self.assertEqual(tally([r for r in low if not flagged(r)]), (56, 56, 26, 8))
        self.assertEqual(tally([r for r in high if flagged(r)]), (30, 0, 8, 4))
        self.assertEqual(tally([r for r in high if not flagged(r)]), (234, 0, 128, 23))

    def test_what_the_56_have_in_common(self):
        unflagged = [r for r in self.rows if not any(f(r) for f in SCREENS.values())]
        low = [r for r in unflagged if r["mortal"] < 0.25]
        high = [r for r in unflagged if r["mortal"] >= 0.25]
        mean = lambda rs: sum(r["live"] for r in rs) / len(rs)
        self.assertEqual((round(mean(low), 1), round(mean(high), 1)), (4.8, 6.2))
        self.assertEqual((sum(1 for r in low if r["rank"] == 1), sum(1 for r in high if r["rank"] == 1)), (22, 52))
        self.assertEqual([sum(1 for r in low if r["prefers"] == k) for k in ("dama", "break", "other_tenpai")], [33, 18, 5])
        four = [r for r in unflagged if r["live"] == 4]
        far = [r for r in unflagged if r["live"] >= 6]
        self.assertEqual((len(four), sum(1 for r in four if r["mortal"] < 0.25), sum(1 for r in four if r["result"] == "won"),
                          sum(1 for r in four if r["result"] == "dealt")), (71, 28, 30, 13))
        self.assertEqual((len(far), sum(1 for r in far if r["result"] == "won"), sum(1 for r in far if r["result"] == "dealt")), (172, 103, 16))

    def test_late_riichis_beside_luckyj(self):
        late = [r for r in self.rows if r["turn"] >= 13]
        self.assertEqual(sum(1 for r in late if r["mortal"] < 0.25), 13)


class TheCardsTests(unittest.TestCase):
    cards = [s for s in SPOTS if s["chapter"] == "declined-riichis"]

    def test_four_cards_one_per_check_and_the_fourth_is_furiten(self):
        self.assertEqual([c["id"] for c in self.cards],
                         ["chiitoi-dora-tanki", "riichi-into-riichi-8s", "late-riichi-7m", "furiten-riichi-9p"])
        self.assertIn("furiten", self.cards[3]["situation"])
        self.assertIn("[[9p]]", self.cards[3]["situation"])
        self.assertIn("フリテン", self.cards[3]["ja"]["situation"])

    def test_both_editions_carry_the_chapter(self):
        for lang in PAGES:
            text = section(lang)
            self.assertIn('data-guide-examples="declined-riichis"', text, lang)
            for fragment in ("354", "90", "64", "290", "154", "22%", "53%", "56", "34", "18.9", "29", "30", "10", "16"):
                self.assertIn(fragment, text, (lang, fragment))
            self.assertIn('href="#costly-run"', text, lang)

    def test_the_chapter_is_listed_and_announced(self):
        for lang, page in PAGES.items():
            text = page.read_text(encoding="utf-8")
            # news, list, previous chapter's next link, and the three pointers from chapter 29
            self.assertEqual(len(re.findall(r'href="#declined-riichis"', text)), 6, lang)


if __name__ == "__main__":
    unittest.main()
