"""Chapter 56 of the personal guide: where a player's edge lands among the four places, and what that does to each
rank's line.

Every figure the chapter cites comes from ``analysis/edge-split-2026-11-23.json`` (``scripts/mine_edge_split.py``),
which builds on chapter 53's ``analysis/tier-ranking-2026-11-20.json``; the two figures and the table are drawn by
``scripts/build_edge_split.py``.
"""

import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_edge_split as build  # noqa: E402
import mine_tier_ranking as tr  # noqa: E402

DATA = json.loads((ROOT / "analysis" / "edge-split-2026-11-23.json").read_text(encoding="utf-8"))
LADDER = json.loads((ROOT / "analysis" / "tier-ranking-2026-11-20.json").read_text(encoding="utf-8"))
PAGES = {"en": ROOT / "site" / "honver.html", "ja": ROOT / "site" / "honver-ja.html"}


def section(lang):
    page = PAGES[lang].read_text(encoding="utf-8")
    start = page.index('<section class="point" id="edge-split">')
    return page[start:page.index("</section>", start)]


def prose(lang):
    text = section(lang)
    for part in build.PARTS:
        text = re.sub(rf"<!-- {part} -->.*?<!-- /{part} -->", "", text, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text)).replace("&#8722;", "−").replace("&#8217;", "’")


class EdgeSplitTests(unittest.TestCase):
    def test_the_pages_draw_the_data(self):
        for lang, page in PAGES.items():
            html = page.read_text(encoding="utf-8")
            for part in build.PARTS:
                start, end = f"<!-- {part} -->", f"<!-- /{part} -->"
                self.assertEqual(html.count(start), 1)
                drawn = html.split(start, 1)[1].split(end, 1)[0]
                self.assertEqual(drawn, "\n" + build.render(DATA, part, lang) + "\n            ", f"{page.name} {part}")

    def test_the_splits(self):
        sp = DATA["splits"]
        self.assertEqual(sp["jade"], LADDER["mahjong_soul"]["share_slopes"]["jade"])
        self.assertEqual(sp["houou"], LADDER["houou"]["share_slopes"])
        self.assertEqual(sp["throne"], LADDER["mahjong_soul"]["share_slopes"]["throne"])  # chapter 53 uses it for Throne climbs
        # a Saint climbing in the Throne room, with that room's split, still needs more than in Jade: chapter 53's lines stand
        for name, row in LADDER["mahjong_soul"]["to_pass"].items():
            self.assertEqual(row["easier"], "jade", name)
        self.assertEqual(sp["fourths_per_first"], {"jade": 1.98, "houou": 1.0, "throne": 1.15})
        # every split moves the average place by one place per place of strength
        for c in (sp["jade"], sp["houou"], sp["throne"]):
            self.assertAlmostEqual(sum(c), 0, places=2)
            self.assertAlmostEqual(-sum(k * v for k, v in zip((1, 2, 3, 4), c)), 1, delta=0.05)  # fitted slopes: 0.96, 1.00 and 0.97
        for lang in PAGES:
            text = prose(lang)
            for number in ("+2.0", "+1.5", "+0.5", "−4.0", "+3.0", "+1.0", "−0.9", "−3.0", "+2.5", "+1.8", "−1.4", "−2.9",
                           "1.98", "1.15"):
                self.assertIn(number, text, f"{lang}: {number}")

    def test_what_saint_3_charges(self):
        ln, worth = DATA["lines"], DATA["worth"]
        self.assertEqual(ln["Saint 3"]["points_sum"], -73.0)
        self.assertEqual((worth["Saint 3"]["fee"], worth["Saint 3"]["jade_split"], worth["Saint 3"]["houou_split"]), (18.25, 148.5, 133.0))
        self.assertEqual((ln["Saint 3"]["jade_split"]["mean_place_needed"], ln["Saint 3"]["houou_split"]["mean_place_needed"]), (2.377, 2.363))
        # the jade-split line is chapter 53's Celestial line
        self.assertEqual(ln["Saint 3"]["jade_split"]["a"], LADDER["mahjong_soul"]["to_pass"]["Saint 3"]["jade"]["a"])
        self.assertEqual((f'{2.5 - ln["Saint 3"]["jade_split"]["a"]:.2f}', f'{2.5 - ln["Saint 3"]["houou_split"]["a"]:.2f}'), ("2.49", "2.47"))
        # Tenhou: Houou's own split is chapter 53's line; the Jade split asks less from 8-dan up
        for d in ("七段", "八段", "九段", "十段"):
            self.assertEqual(ln[d]["houou_split"]["a"], LADDER["houou"]["to_pass"][d]["a"])
            self.assertLessEqual(ln[d]["jade_split"]["a"], ln[d]["houou_split"]["a"])
        self.assertEqual((worth["Celestial"]["jade_split"], worth["Celestial"]["houou_split"], worth["八段"]["fee"]), (32.2, 34.0, 3.75))
        self.assertAlmostEqual(tr.break_even_gap([50, 20, -20, -50], DATA["splits"]["jade"]), 0)
        for lang in PAGES:
            text = prose(lang)
            for number in ("+144", "+66", "−10", "−273", "−73", "18", "148.5", "133.0", "2.377", "2.363", "2.49", "2.47",
                           "2.378", "2.368", "2.345", "2.329", "3.75", "32.2", "34.0", "0.014"):
                self.assertIn(number, text, f"{lang}: {number}")

    def test_the_pace(self):
        pace = {r["scale"]: r for r in DATA["saint3_pace"]}
        # rebuilt 18 December: with Mikiri as chapter 53's join the average 8-dan sits at 2.45, where it sat at 2.47
        self.assertEqual(f'{2.5 - DATA["eight_dan_holder_a"]:.2f}', "2.45")
        self.assertEqual((pace[2.45]["jade_split"], pace[2.45]["houou_split"]), (5.59, 3.11))
        self.assertEqual((pace[2.45]["jade_split_games_per_1000"], pace[2.45]["houou_split_games_per_1000"]), (179, 322))
        self.assertEqual((pace[2.47]["jade_split"], pace[2.47]["houou_split"]), (2.63, 0.45))
        self.assertEqual((pace[2.44]["jade_split"], pace[2.44]["houou_split"]), (7.08, 4.43))
        self.assertEqual((DATA["you_scale"]["results"], DATA["you_scale"]["mikiri"]), (2.438, 2.47))
        for lang in PAGES:
            text = prose(lang)
            for number in ("2.45", "5.6", "180", "3.1", "320", "0.45", "160", "2.44", "7.1", "4.4"):
                self.assertIn(number, text, f"{lang}: {number}")
            page = PAGES[lang].read_text(encoding="utf-8")
            for mark in ("fix-56-mikiri-2", "fix-56-mikiri-3", "fix-56-mikiri-4"):
                self.assertEqual(page.count(f'<mark id="{mark}" class="guide-changed">'), 1, (lang, mark))

    def test_your_split_and_luckyjs(self):
        you, lj = DATA["you"], DATA["luckyj"]
        self.assertEqual((you["games"], you["shares"]), (370, [0.3027, 0.2649, 0.2514, 0.1811]))
        self.assertEqual((you["lambda"], you["lambda_95"]), (0.487, [-1.667, 1.742]))
        self.assertEqual((lj["games"], lj["shares"]), (1079, [0.317, 0.2753, 0.2391, 0.1687]))
        self.assertEqual((lj["lambda"], lj["lambda_95"]), (0.69, [0.036, 1.223]))
        self.assertEqual((lj["if_jade_split"][3], lj["if_houou_split"][3]), (0.1529, 0.1774))
        # the average Jade Saint 3 sits near the Jade split, as it should
        self.assertLess(abs(DATA["average_saint3"]["lambda"]), 0.3)
        for lang in PAGES:
            text = prose(lang)
            for number in ("30.3%", "26.5%", "25.1%", "18.1%", "28.9", "27.8", "26.0", "17.4", "30.7", "26.8", "23.2", "19.3",
                           "0.49", "−1.67", "1.74", "31.7%", "27.5%", "23.9%", "16.9%", "15.3%", "17.7%", "0.69", "0.04", "1.22"):
                self.assertIn(number, text, f"{lang}: {number}")

    def test_what_fewer_fourths_are_worth(self):
        w = DATA["worth"]
        self.assertEqual(w["place_moved"], {"jade": 0.9575, "houou": 1.0007, "throne": 0.9694})
        self.assertEqual([w[k]["per_place_moved_jade_over_houou_pct"] for k in ("Saint 3", "七段", "八段", "九段", "十段", "Celestial")],
                         [16.7, 14.9, 16.4, 17.7, 18.9, -0.9])
        self.assertEqual((w["Saint 3"]["per_place_moved"], w["八段"]["per_place_moved"], w["Celestial"]["per_place_moved"]),
                         ({"jade": 155.1, "houou": 132.9}, {"jade": 89.3, "houou": 76.7}, {"jade": 33.6, "houou": 34.0}))
        self.assertEqual(w["Celestial"]["steps"], [30, 40, 30])
        for lang in PAGES:
            page = PAGES[lang].read_text(encoding="utf-8")
            for mark in ("add-56-worth", "add-55-step"):
                self.assertEqual(page.count(f'<mark id="{mark}" class="guide-changed">'), 1, f"{lang}: {mark}")
                self.assertIn(f'href="#{mark}"', page)
            text = prose(lang)
            for number in ("15", "19%", "15.5", "13.3", "8.9", "7.7", "3.4", "0.9%", "30", "40"):
                self.assertIn(number, text, f"{lang}: {number}")

    def test_the_two_mikiri_bots(self):
        mik = DATA["mikiri"]
        b, c, h = mik["mikB"], mik["mikC"], mik["mikH"]
        self.assertEqual((b["games"], b["shares"], b["lambda"], b["lambda_95"]), (4000, [0.276, 0.2685, 0.2472, 0.2082], 0.373, [-0.414, 0.991]))
        self.assertEqual((c["games"], c["shares"], c["lambda"], c["lambda_95"]), (4000, [0.2497, 0.2677, 0.2863, 0.1963], -2.898, [-6.346, -1.262]))
        self.assertEqual((h["lambda"], h["lambda_95"]), (-1.889, [-4.023, -0.829]))
        self.assertEqual((b["mean_place"], c["mean_place"]), (2.388, 2.429))
        # bot C's edge is all fourths: it sits past the Jade split, and bot B's range holds both splits
        self.assertLess(c["lambda_95"][1], 0)
        self.assertLess(b["lambda_95"][0], 0)
        self.assertGreater(b["lambda_95"][1], 0.9)
        self.assertEqual((b["saint3_points_a_game"], c["saint3_points_a_game"]), ({"mean": -1.88, "se": 2.37}, {"mean": -2.82, "se": 2.29}))
        self.assertEqual((b["celestial_points_a_game"], c["celestial_points_a_game"]), ({"mean": 3.81, "se": 0.59}, {"mean": 2.31, "se": 0.58}))
        # the history: Mortal-S42 against three earlier Mortals stays in the file
        s42 = DATA["s42"]
        self.assertEqual((s42["games"], s42["lambda"], s42["lambda_95"]), (8000, 4.261, [2.717, 9.056]))
        for lang in PAGES:
            page = PAGES[lang].read_text(encoding="utf-8")
            self.assertEqual(page.count('<mark id="add-56-mortal" class="guide-changed">'), 1)
            self.assertEqual(page.count('<mark id="fix-56-mikiri-1" class="guide-changed">'), 1)
            self.assertIn('href="#add-56-mortal"', page)
            self.assertEqual(page.count('id="mikiri-edge-split"'), 1)
            text = prose(lang)
            for number in ("4,000", "27.6%", "26.9%", "24.7%", "20.8%", "2.388", "25.0%", "26.8%", "28.6%", "19.6%", "2.429",
                           "0.37", "−0.41", "0.99", "−2.90", "−6.35", "−1.26", "−1.89", "−4.02", "−0.83", "0.041", "0.008", "0.074",
                           "−1.9", "−2.8", "3.8", "2.3", "+45", "−45", "4.3", "2.7", "9.1"):
                self.assertIn(number, text, f"{lang}: {number}")

    def test_the_voice(self):
        for lang in PAGES:
            self.assertNotIn("&#8212;", section(lang))
            self.assertNotIn("—", section(lang))
        self.assertNotIn("Of course", section("en"))
        self.assertLessEqual(len(re.findall(r"\bnot [a-z ]+, it is\b|\bis not [a-z ]+\. It is\b", prose("en"))), 1)
        for line in section("ja").splitlines():
            if line.strip().startswith(("<p>", "<p ")) and "timing-" not in line:
                self.assertTrue(line.rstrip().endswith("</p>"), line[:60])

    def test_the_notice_and_the_chain_of_links(self):
        for lang, latest in (("en", '<a href="#edge-split">Chapter 56 asks where an edge lands</a>'),
                             ("ja", '<a href="#edge-split">第56章は強さがどの順位に出るかを問う</a>')):
            page = PAGES[lang].read_text(encoding="utf-8")
            self.assertEqual(page.count('<li class="is-latest">'), 1)
            news = page[page.index('id="whats-new"'):page.index("</aside>", page.index('id="whats-new"'))]
            self.assertIn(latest, news)  # the notice stays in the list; chapter 57's is the latest now
            self.assertEqual(page.count('<span class="contents-num">56</span>'), 1)
            self.assertIn('href="#edge-split"><span class="chapter-next-label">', page)
            self.assertIn("mine_edge_split.py", page)
            self.assertEqual(page.count('aria-label="After the chapters"') + page.count('aria-label="本編の後"'), 1)
            self.assertGreater(page.index('aria-label="After the chapters"' if lang == "en" else 'aria-label="本編の後"'),
                               page.index('id="edge-split"'))
        self.assertIn("Fifty-eight chapters", PAGES["en"].read_text(encoding="utf-8"))
        self.assertIn("58の章", PAGES["ja"].read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
