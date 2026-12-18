"""Chapter 53 of the personal guide: Saint 2 to Celestial beside the Houou dans, on one strength scale.

Every figure the chapter cites comes from ``analysis/tier-ranking-2026-11-20.json`` (``scripts/mine_tier_ranking.py``);
the two figures and the table are drawn by ``scripts/build_tier_ranking.py``.
"""

import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_tier_ranking as build  # noqa: E402

DATA = json.loads((ROOT / "analysis" / "tier-ranking-2026-11-20.json").read_text(encoding="utf-8"))
PAGES = {"en": ROOT / "site" / "honver.html", "ja": ROOT / "site" / "honver-ja.html"}


def place(a):
    return f"{2.5 - a:.2f}"


def section(lang):
    page = PAGES[lang].read_text(encoding="utf-8")
    start = page.index('<section class="point" id="tier-ladder">')
    return page[start:page.index("</section>", start)]


def prose(lang):
    text = section(lang)
    for part in build.PARTS:
        text = re.sub(rf"<!-- {part} -->.*?<!-- /{part} -->", "", text, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text))


class TierRankingTests(unittest.TestCase):
    def test_the_pages_draw_the_data(self):
        for lang, page in PAGES.items():
            html = page.read_text(encoding="utf-8")
            for part in build.PARTS:
                start, end = f"<!-- {part} -->", f"<!-- /{part} -->"
                self.assertEqual(html.count(start), 1)
                drawn = html.split(start, 1)[1].split(end, 1)[0]
                self.assertEqual(drawn, "\n" + build.render(DATA, part, lang) + "\n            ", f"{page.name} {part}")

    def test_the_bands_stack_in_order(self):
        for side in ("mahjong_soul", "tenhou"):
            edges = [seg["from"] for seg in DATA["bands"][side] if seg["from"] is not None]
            self.assertEqual(edges, sorted(edges))
            for lower, upper in zip(DATA["bands"][side], DATA["bands"][side][1:]):
                self.assertEqual(lower["to"], upper["from"])
        self.assertEqual([seg["rank"] for seg in DATA["bands"]["mahjong_soul"]], ["Saint 2", "Saint 3", "Celestial"])
        self.assertEqual([seg["rank"] for seg in DATA["bands"]["tenhou"]], ["七段", "八段", "九段", "十段", "天鳳"])

    def test_the_lines_the_prose_cites(self):
        ms, th = DATA["mahjong_soul"]["to_pass"], DATA["houou"]["to_pass"]
        lines = [place(ms[k]["a"]) for k in ("Saint 1", "Saint 2", "Saint 3")] + [place(th[k]["a"]) for k in ("七段", "八段", "九段", "十段")]
        # corrected 23 November: Houou's fourth-place costs are 135 / 150 / 165 / 180 for 7- to 10-dan
        self.assertEqual(th["七段"]["gap"], 0.0)
        # rebuilt 18 December: Mikiri reads the Houou average at 2.46, so the Tenhou lines sit 0.02 above Mortal's
        self.assertEqual(lines, ["2.53", "2.51", "2.49", "2.46", "2.41", "2.37", "2.33"])
        # the Jade room is the easier road for every Saint tier, so the bands do not lean on the bridge between rooms
        self.assertTrue(all(ms[k]["easier"] == "jade" for k in ms))
        self.assertEqual([f"{ms[k]['jade']['mean_place_needed']:.3f}" for k in ("Saint 1", "Saint 2", "Saint 3")], ["2.424", "2.396", "2.377"])
        self.assertEqual([f"{th[k]['mean_place_needed']:.3f}" for k in ("七段", "八段", "九段", "十段")], ["2.500", "2.451", "2.408", "2.369"])
        # Celestial is 0.03 short of 8-dan, about twice the error; with the earlier Mortal as the join they were level
        gap = th["七段"]["a"] - ms["Saint 3"]["a"]
        error = (th["七段"]["se_link"] ** 2 + ms["Saint 3"]["se"] ** 2) ** 0.5
        self.assertEqual(f"{gap:.2f}", "0.03")
        self.assertGreater(gap, 1.96 * error)
        self.assertLess(gap, 2.5 * error)
        self.assertLess(abs(th["七段"]["a_policy_link"] - ms["Saint 3"]["a"]), 1.96 * error)
        self.assertGreater(th["八段"]["a"] - ms["Saint 3"]["a"], 1.96 * error)
        for lang in PAGES:
            text = prose(lang)
            for number in lines + ["2.424", "2.396", "2.377", "2.500", "2.451", "2.408", "2.369", "0.123"]:
                self.assertIn(number, text, f"{lang}: {number}")

    def test_the_link_and_the_holders(self):
        link, tiers, you = DATA["link"], DATA["mahjong_soul"]["tiers"], DATA["you"]
        self.assertEqual(DATA["yardstick"], "mikiri")
        mikiri = link["mikiri"]
        self.assertEqual((mikiri["places_per_skill"], mikiri["places_per_skill_se"]), (0.3885, 0.0264))
        self.assertEqual((mikiri["houou_places_per_skill"], mikiri["houou_places_per_skill_se"], mikiri["houou_tables"]), (0.3898, 0.0138, 6535))
        self.assertEqual((link["policy"]["places_per_skill"], link["policy"]["places_per_skill_se"]), (0.5571, 0.0402))
        # the join's assumption holds for Mikiri and for neither Mortal: Houou's own line against the Jade line
        self.assertLess(abs(mikiri["houou_places_per_skill"] - mikiri["places_per_skill"]), mikiri["places_per_skill_se"])
        for other, houou_line in (("policy", "0.958"), ("s42", "1.290")):
            row = link[other]
            self.assertEqual(f'{row["houou_places_per_skill"]:.3f}', houou_line)
            self.assertGreater(row["houou_places_per_skill"] - row["places_per_skill"],
                               5 * (row["houou_places_per_skill_se"] ** 2 + row["places_per_skill_se"] ** 2) ** 0.5)
        self.assertEqual((place(mikiri["field_a"]), place(link["policy"]["field_a"]), place(link["s42"]["field_a"])), ("2.46", "2.48", "2.49"))
        self.assertEqual((place(mikiri["field_a"] + 1.96 * mikiri["field_a_se"]), place(mikiri["field_a"] - 1.96 * mikiri["field_a_se"])), ("2.44", "2.48"))
        self.assertEqual(place(tiers["Celestial"]["a"]), "2.52")
        self.assertEqual((place(tiers["Celestial"]["a"] + 1.96 * tiers["Celestial"]["se"]),
                          place(tiers["Celestial"]["a"] - 1.96 * tiers["Celestial"]["se"])), ("2.49", "2.54"))
        self.assertEqual([place(tiers[k]["a"]) for k in ("Master 1", "Master 2", "Master 3", "Saint 1", "Saint 2")],
                         ["2.67", "2.61", "2.56", "2.55", "2.52"])
        self.assertEqual((DATA["mahjong_soul"]["bridging_players"], DATA["mahjong_soul"]["tables"]),
                         (420, {"jade": 100000, "jade_of_bridging_players": 29177, "throne": 79867}))
        self.assertEqual((place(you["a_from_mikiri"]), place(you["a_from_mortal"]), place(you["a_from_results"]), place(you["a_from_mortal_s42"])),
                         ("2.47", "2.47", "2.44", "2.52"))
        self.assertEqual((place(you["a_from_mikiri"] + 1.96 * you["a_from_mikiri_se"]), place(you["a_from_mikiri"] - 1.96 * you["a_from_mikiri_se"])),
                         ("2.45", "2.49"))
        scale = DATA["tenhou_on_the_scale"]
        self.assertEqual([place(scale[k]["a_fit"]) for k in ("七段", "八段", "九段", "十段", "天鳳")], ["2.47", "2.45", "2.42", "2.40", "2.37"])
        for lang in PAGES:
            text = prose(lang)
            for number in ("0.389", "0.026", "0.390", "0.014", "0.958", "0.557", "1.290", "0.551", "1.212", "6,538", "1.279",
                           "2.46", "2.44", "2.48", "2.45", "2.42", "2.40", "2.37", "420", "29,177", "16,741", "53,390", "79,867", "100,000", "15,929",
                           "2.324", "2.33", "2.55", "0.014", "0.005", "868", "74", "0.025", "0.006"):
                self.assertIn(number, text, f"{lang}: {number}")

    def test_luckyj_from_its_results(self):
        lj = DATA["luckyj"]
        self.assertEqual((lj["games"], lj["mean_place"], lj["scored_tables"], place(lj["a"]), place(lj["opponents_a"]), place(lj["a_from_agreement"])),
                         (1076, 2.259, 493, "2.33", "2.57", "2.28"))
        self.assertEqual((place(lj["a"] + 1.96 * lj["se"]), place(lj["a"] - 1.96 * lj["se"])), ("2.26", "2.40"))
        self.assertEqual((lj["a_from_agreement_predicts_place"], lj["mean_place_scored_tables"], lj["mean_place_scored_tables_se"],
                          lj["tokujou_10dan_place_needed"]), (2.212, 2.294, 0.05, 2.265))
        line = DATA["houou"]["to_pass"]  # 九段's entry passes 9-dan and reaches 10-dan; 十段's reaches Tenhou-i
        # past the 10-dan line, on the Tenhou-i line within its range; Mikiri's agreement overrates it by under two errors
        self.assertGreater(lj["a"], line["九段"]["a"])
        self.assertLess(abs(lj["a"] - line["十段"]["a"]), 1.96 * lj["se"])
        miss = lj["mean_place_scored_tables"] - lj["a_from_agreement_predicts_place"]
        self.assertEqual(f"{miss:.2f}", "0.08")
        self.assertLess(miss, 1.96 * lj["mean_place_scored_tables_se"])
        for lang in PAGES:
            page = PAGES[lang].read_text(encoding="utf-8")
            self.assertEqual(page.count('<mark id="add-53-luckyj" class="guide-changed">'), 1)
            self.assertIn('href="#add-53-luckyj"', page)
            self.assertEqual(section(lang).count('class="tier-lj"'), 1)
            text = prose(lang)
            for number in ("1,076", "493", "2.57", "2.259", "2.33", "2.26", "2.40", "2.28", "2.21", "2.29", "0.08", "0.05", "2.46", "0.13",
                           "2.265", "75", "180"):
                self.assertIn(number, text, f"{lang}: {number}")
            for mark in ("fix-53-mikiri-1", "fix-53-mikiri-2"):
                self.assertEqual(page.count(f'<mark id="{mark}" class="guide-changed">'), 1, (lang, mark))
            self.assertIn('<p class="guide-rebuilt" id="mikiri-tier-ladder">', section(lang))
            self.assertIn('href="https://riichi.miai.moe/"', section(lang))
            for number in ("2.46",):
                self.assertIn(number, text, f"{lang}: {number}")

    def test_the_split_slider(self):
        # each room's own split reproduces the chapter's lines; Houou's split everywhere gives chapter 56's even-split lines
        own = build.split_lines(DATA, {"ms": 0.0, "th": 1.0})
        for k, v in own.items():
            ref = DATA["mahjong_soul"]["to_pass"][k]["jade"]["a"] if v["side"] == "ms" else DATA["houou"]["to_pass"][k]["a"]
            self.assertAlmostEqual(v["a"], ref, places=4)
        even = build.split_lines(DATA, {"ms": 1.0, "th": 1.0})
        self.assertEqual([f"{2.5 - v['a']:.3f}" for v in even.values()], ["2.527", "2.495", "2.473", "2.460", "2.411", "2.368", "2.329"])
        js = (ROOT / "site" / "honver.js").read_text(encoding="utf-8")
        self.assertIn(".tier-split-data", js)
        for lang in PAGES:
            sec = section(lang)
            self.assertEqual(sec.count('class="tier-split-range"'), 1)
            self.assertEqual(sec.count('class="tier-split-data"'), 1)
            data = json.loads(sec.split('class="tier-split-data">', 1)[1].split("</script>", 1)[0])
            self.assertEqual(set(data["lines"]), set(own))
            self.assertNotIn("&#", json.dumps(data["words"], ensure_ascii=False))
            self.assertEqual(len(re.findall(r'data-lo="[^"]*" data-hi="[^"]*"', sec)), 18)  # nine bands, each a rect and a label

    def test_the_voice(self):
        for lang in PAGES:
            self.assertNotIn("&#8212;", section(lang))
            self.assertNotIn("—", section(lang))
        self.assertNotIn("Of course", section("en"))
        self.assertLessEqual(len(re.findall(r"\bnot [a-z ]+, it is\b|\bis not [a-z ]+\. It is\b", prose("en"))), 1)
        for line in section("ja").splitlines():  # a line break inside Japanese prose shows as a space
            if line.strip().startswith(("<p>", "<p ")) and "timing-" not in line:
                self.assertTrue(line.rstrip().endswith("</p>"), line[:60])

    def test_the_notice_and_the_chain_of_links(self):
        for lang, latest in (("en", '<a href="#tier-ladder">Chapter 53 ranks Saint 2 to Celestial'), ("ja", '<a href="#tier-ladder">第53章は、雀聖2から魂天までを')):
            page = PAGES[lang].read_text(encoding="utf-8")
            self.assertEqual(page.count('<li class="is-latest">'), 1)
            self.assertEqual(page.count(latest), 1)  # the first notice stays in the list
            news = page[page.index('id="whats-new"'):page.index("</aside>", page.index('id="whats-new"'))]
            newest = next(item for item in re.findall(r"<li[^>]*>.*?</li>", news, re.S)  # the rebuild with Mikiri, 18 December
                          if 'href="#fix-53-short"' in item)
            self.assertIn('<a href="#tier-ladder">', newest)
            for link in ('href="#fix-53-short"', 'href="#fix-56-mikiri-2"'):
                self.assertIn(link, newest)
            for number in ("2.46", "2.49", "0.03", "2.47", "2.33", "2.45", "3.1"):
                self.assertIn(number, newest, (lang, number))
            self.assertEqual(page.count('<span class="contents-num">53</span>'), 1)
            self.assertIn('href="#tier-ladder"><span class="chapter-next-label">', page)
            self.assertIn("mine_tier_ranking.py", page)
            self.assertEqual(page.count('aria-label="After the chapters"') + page.count('aria-label="本編の後"'), 1)


if __name__ == "__main__":
    unittest.main()
