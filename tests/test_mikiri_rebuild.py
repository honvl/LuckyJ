"""Chapter 57 of the personal guide: the guide rebuilt with Mikiri as the reviewer.

The chapter's three tables are drawn by ``scripts/build_mikiri_rebuild.py`` from
``analysis/mikiri-rebuild-2026-12-18.json`` (``scripts/mine_mikiri_rebuild.py``). The prose quotes the same file, and
its change table links to the line that opens every rebuilt chapter.
"""

import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_mikiri_rebuild as build  # noqa: E402

DATA = json.loads((ROOT / "analysis" / "mikiri-rebuild-2026-12-18.json").read_text(encoding="utf-8"))
SPOTS = json.loads((ROOT / "data" / "personal_guide_spots.json").read_text(encoding="utf-8"))["spots"]
PAGES = {"en": ROOT / "site" / "honver.html", "ja": ROOT / "site" / "honver-ja.html"}


def page(lang):
    return PAGES[lang].read_text(encoding="utf-8")


def section(lang):
    html = page(lang)
    start = html.index('<section class="point" id="mikiri-rebuild">')
    return html[start:html.index("</section>", start)]


def prose(lang):
    text = section(lang)
    for part in build.PARTS:
        text = re.sub(rf"<!-- {part} -->.*?<!-- /{part} -->", "", text, flags=re.S)
    text = re.sub(r"<!-- mikiri-changes -->.*?<!-- /mikiri-changes -->", "", text, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text)).replace("&#8722;", "−").replace("&#8217;", "’")


class MikiriRebuildTests(unittest.TestCase):
    def test_the_pages_draw_the_data(self):
        for lang in PAGES:
            html = page(lang)
            for part in build.PARTS:
                start, end = f"<!-- {part} -->", f"<!-- /{part} -->"
                self.assertEqual(html.count(start), 1, (lang, part))
                drawn = html[html.index(start) + len(start):html.index(end)].strip()
                self.assertEqual(drawn, build.render(part, lang, DATA).strip(), (lang, part))

    def test_the_data_holds_together(self):
        self.assertEqual(DATA["low_means_under"], 0.05)
        self.assertEqual(set(DATA["reviewers"]), set(build.WHO_ORDER))
        for row in DATA["reviewers"].values():
            self.assertGreater(row["discards"], 6000)
        kinds = DATA["kinds"]
        self.assertEqual(sum(kinds[k]["you_n"] for k in ("discard_1-6", "discard_7-12", "discard_13+")),
                         kinds["discard_all"]["you_n"])
        self.assertEqual(sum(kinds[k]["luckyj_n"] for k in ("discard_1-6", "discard_7-12", "discard_13+")),
                         kinds["discard_all"]["luckyj_n"])
        self.assertEqual(DATA["you_games"], 370)
        self.assertEqual(DATA["luckyj_games"], 1079)

    def test_what_the_chapter_claims(self):
        r, k, e = DATA["reviewers"], DATA["kinds"], DATA["early"]
        # Mortal could not tell LuckyJ from the people; Mikiri can.
        self.assertLess(r["honver"]["mortal_low"], r["luckyj"]["mortal_low"])
        self.assertLess(r["luckyj"]["mikiri_low"], r["honver"]["mikiri_low"])
        for field in ("majsoul-opponents", "tokujou-opponents"):
            self.assertLess(r["honver"]["mikiri_low"], r[field]["mikiri_low"])
            self.assertLess(abs(r[field]["mortal_first"] - r["luckyj"]["mortal_first"]), 1.0)
        self.assertLess(abs(r["luckyj"]["mikiri_first"] - r["luckyj"]["mortal_first"]), 1.0)
        # The gap to LuckyJ is widest early: about three times its rate in turns 1 to 6.
        early = k["discard_1-6"]
        self.assertGreater(early["you_mikiri_low"] / early["luckyj_mikiri_low"], 2.7)
        self.assertLess(early["you_mikiri_low"] / early["luckyj_mikiri_low"], 3.3)
        # It runs both ways.
        for way in ("outside>inside", "inside>outside"):
            self.assertGreater(e["1-6"][way]["you_per_100"], 2 * e["1-6"][way]["luckyj_per_100"])
        # Mikiri rates many of LuckyJ's own riichis low, so riichi rules stay with LuckyJ.
        self.assertGreater(k["riichi_declared"]["luckyj_mikiri_low"], 12.0)
        self.assertGreater(k["riichi_declared"]["you_mikiri_low"], k["riichi_declared"]["luckyj_mikiri_low"])

    def test_the_prose_quotes_the_data(self):
        r, k, e = DATA["reviewers"], DATA["kinds"], DATA["early"]
        quoted = [
            f"{r['luckyj']['mortal_first']:.1f}%", f"{r['honver']['mortal_first']:.1f}%",
            f"{r['honver']['mortal_low']:.1f}%", f"{r['luckyj']['mortal_low']:.1f}%",
            f"{r['luckyj']['mikiri_first']:.1f}%", f"{r['honver']['mikiri_first']:.1f}%",
            f"{r['luckyj']['mikiri_low']:.1f}%", f"{r['honver']['mikiri_low']:.1f}%",
            f"{k['discard_all']['you_mikiri_low']:.1f}%", f"{k['discard_all']['luckyj_mikiri_low']:.1f}%",
            f"{k['discard_1-6']['you_mikiri_low']:.1f}%", f"{k['discard_1-6']['luckyj_mikiri_low']:.1f}%",
            f"{k['discard_7-12']['you_mikiri_low']:.1f}%", f"{k['discard_7-12']['luckyj_mikiri_low']:.1f}%",
            f"{k['call_taken']['you_mikiri_low']:.1f}%", f"{k['call_taken']['luckyj_mikiri_low']:.1f}%",
            f"{k['discard_1-6']['you_mortal_low']:.1f}%",
            f"{k['riichi_declared']['you_mikiri_low']:.1f}%", f"{k['riichi_declared']['you_mortal_low']:.1f}%",
            f"{k['riichi_declared']['luckyj_mikiri_low']:.1f}%", f"{k['riichi_declared']['you_n']:,}",
            f"{k['riichi_declared']['luckyj_n']:,}", f"{k['riichi_not_declared']['you_mikiri_low']:.1f}%",
            f"{k['riichi_not_declared']['luckyj_mikiri_low']:.1f}%",
            f"{e['1-6']['outside>inside']['you_per_100']:.1f}", f"{e['1-6']['outside>inside']['luckyj_per_100']:.1f}",
            f"{e['1-6']['inside>outside']['you_per_100']:.1f}", f"{e['1-6']['inside>outside']['luckyj_per_100']:.1f}",
            f"{DATA['luckyj_games']:,}", str(DATA["you_games"]),
        ]
        for lang in PAGES:
            text = prose(lang)
            for number in quoted:
                self.assertIn(number, text, (lang, number))

    def test_every_rebuilt_chapter_is_in_the_change_table(self):
        for lang in PAGES:
            html = page(lang)
            notes = set(re.findall(r'<p class="guide-rebuilt" id="(mikiri-[a-z0-9-]+)">', html))
            table = section(lang)
            table = table[table.index("<!-- mikiri-changes -->"):table.index("<!-- /mikiri-changes -->")]
            linked = set(re.findall(r'<a href="#(mikiri-[a-z0-9-]+)">', table))
            # Chapter 44 has a line saying nothing changed. Chapter 53 joined the table when its Houou scoring ended.
            self.assertEqual(notes - linked, {"mikiri-thin-riichis"}, lang)
            self.assertIn('<a href="#mikiri-tier-ladder">53</a>', table)
            self.assertEqual(html.count('<mark id="fix-57-ladder" class="guide-changed">'), 1, lang)
            self.assertFalse(linked - notes, lang)

    def test_the_two_editions_match(self):
        en, ja = section("en"), section("ja")
        for pattern in (r'href="([^"]+)"', r'data-you="([^"]+)"', r"\[\[[^\]]+\]\]", r"<t[dh]>"):
            self.assertEqual(sorted(re.findall(pattern, en)), sorted(re.findall(pattern, ja)), pattern)
        for lang in PAGES:
            self.assertNotIn("\u2014", section(lang))

    def test_every_card_corrected_in_the_rebuild_is_linked(self):
        cards = [spot["id"] for spot in SPOTS if (spot.get("corrected") or {}).get("date") == "18 Dec"]
        self.assertEqual(len(cards), 16)
        for lang in PAGES:
            text = section(lang)
            for card in cards:
                self.assertIn(f'href="#guide-{card}"', text, (lang, card))

    def test_the_chapter_is_listed_and_announced(self):
        for lang in PAGES:
            html = page(lang)
            self.assertIn('<li><a href="#mikiri-rebuild"><span class="contents-num">57</span>', html)
            news = html[html.index('id="whats-new"'):html.index("</aside>", html.index('id="whats-new"'))]
            self.assertEqual(news.count('<a href="#mikiri-rebuild">'), 1)  # chapter 53's rebuild is the latest notice now
            edge = html[html.index('<section class="point" id="edge-split">'):]
            edge = edge[:edge.index("</section>")]
            self.assertIn('<a href="#mikiri-rebuild">', edge)
        self.assertIn("Fifty-seven chapters", page("en"))
        self.assertIn("57の章", page("ja"))


if __name__ == "__main__":
    unittest.main()
