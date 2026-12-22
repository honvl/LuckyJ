"""Chapter 60 of the personal guide: the order in which the loose tiles leave a hand full of honors and terminals.

The figure, the tables and the example hands are drawn by ``scripts/build_outside_order.py`` from
``analysis/outside-order-2026-12-22.json`` (``scripts/mine_outside_order.py``). The prose quotes the same file, and
every example is a turn of the player's own that the site's replay opens.
"""

import json
import re
import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_outside_order as build  # noqa: E402

DATA = json.loads(build.DATA.read_text(encoding="utf-8"))
WHO = build.WHO
pct = build.pct


def page(lang):
    return build.PAGES[lang].read_text(encoding="utf-8")


def section(lang):
    html = page(lang)
    start = html.index('<section class="point" id="outside-order">')
    return html[start:html.index("</section>", start)]


def prose(lang):
    text = section(lang)
    for part in build.PARTS:
        text = re.sub(rf"<!-- {part} -->.*?<!-- /{part} -->", "", text, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text)).replace("&#8217;", "’")


def examples():
    return [e for hand in DATA["examples"].values() for e in hand]


class OutsideOrderTests(unittest.TestCase):
    def test_the_pages_draw_the_data(self):
        for lang in build.PAGES:
            html = page(lang)
            for part in build.PARTS:
                start, end = f"<!-- {part} -->", f"<!-- /{part} -->"
                self.assertEqual(html.count(start), 1, (lang, part))
                self.assertEqual(html[html.index(start) + len(start):html.index(end)].strip(),
                                 build.render(part, lang, DATA).strip(), (lang, part))
                self.assertIn(start, section(lang))

    def test_what_the_chapter_claims(self):
        first = DATA["first_discard"]["luckyj"]
        self.assertGreater(first["guest"], first["terminal"])
        self.assertGreater(first["terminal"], 4 * first["inside"])
        curves = DATA["wind_by_turn"]
        for turn in ("1", "2", "3", "4"):  # the player's 95% range stays under both AIs' on every drawn turn
            for who in ("luckyj", "mikiri"):
                self.assertLess(curves["you"]["at"][turn][2], curves[who]["at"][turn][1], (turn, who))
        for turn in ("4", "5", "6"):
            self.assertTrue(50 < curves["luckyj"]["at"][turn][0] < 56, turn)
        for cell in DATA["wind_drawn_or_held"].values():  # a wind just drawn is thrown sooner than one held
            for who in WHO:
                self.assertLess(cell["drawn"][who], cell["held"][who])
        by_plan = DATA["wind_on_turn_1"]
        self.assertLess(abs(by_plan["flush"]["you"] - by_plan["flush"]["luckyj"]), 3)
        self.assertGreater(by_plan["pair"]["luckyj"], 3 * by_plan["pair"]["you"])
        value = DATA["value_no_wind"]
        for plan in value.values():
            self.assertGreater(plan["1"]["luckyj"], plan["2"]["luckyj"])
            self.assertGreater(plan["2"]["luckyj"], plan["3"]["luckyj"])
        for n in "123":
            self.assertGreater(value["pair"][n]["luckyj"], value["no_pair"][n]["luckyj"])

    def test_the_prose_quotes_the_data(self):
        curves, value = DATA["wind_by_turn"], DATA["value_no_wind"]
        numbers = [pct(DATA["first_discard"]["luckyj"][k]) for k in ("guest", "terminal", "inside")]
        numbers += [pct(curves[who]["at"][t][0]) for who in ("you", "luckyj") for t in "1234"]
        numbers += [pct(DATA["terminal_no_wind"][t][who]) for t in "1234" for who in ("you", "luckyj")]
        numbers += [pct(value["pair"][n][who]) for n in "123" for who in ("you", "luckyj")]
        numbers += [pct(100 - value["no_pair"]["3"]["luckyj"]), pct(value["no_pair"]["1"]["luckyj"])]
        numbers += [pct(DATA["wind_on_turn_1"]["pair"][who]) for who in WHO]
        numbers += [pct(DATA["wind_on_turn_1"]["flush"][who]) for who in ("you", "luckyj")]
        third = DATA["wind_drawn_or_held"]["3"]
        numbers += [pct(third["held"]["luckyj"]), pct(third["drawn"]["luckyj"]), pct(third["held"]["mikiri"])]
        for who in ("you", "luckyj"):
            f = DATA["followed"][who]
            numbers += [f"{f['hands']:,}", pct(100 * f["a_wind_still_held"] / f["inside_went"]), f"{DATA['samples'][who]['decisions']:,}"]
        for lang in build.PAGES:
            for number in numbers:
                self.assertRegex(prose(lang), rf"(?<![\d.,]){re.escape(number)}", (lang, number))

    def test_the_examples_are_the_players_turns(self):
        for lang in build.PAGES:
            links = re.findall(r'<a href="(replay\.html\?g=[^"]+)" data-you="([^"]+)"', section(lang))
            self.assertEqual(sorted(links), sorted((build.be.replay_href(e), e["you"]) for e in examples()))
        for name, hand in DATA["examples"].items():
            for e in hand:
                self.assertIn((name, e["turn"]), build.NOTES)
                self.assertIn(e["you"], e["hand"])
                self.assertIn(e["mikiri"], e["hand"])
                self.assertGreaterEqual(e["outside"], 4)
            self.assertGreaterEqual(hand[0]["outside"], 5, name)
            self.assertGreaterEqual(hand[0]["away"], 3, name)
        last = DATA["examples"]["ordinary"][-1]
        self.assertEqual((last["you"], last["mikiri"], last["you_tiles"], last["mikiri_tiles"]), ("W", "2p", 61, 52))
        for name in ("flush", "drawn", "honors"):
            self.assertTrue(all(e["same"] for e in DATA["examples"][name]), name)
        self.assertEqual([e["drawn"] for e in DATA["examples"]["drawn"][1:]], ["W", "S"])

    def test_the_two_editions_match(self):
        en, ja = section("en"), section("ja")
        for pattern in (r'href="([^"]+)"', r'data-you="([^"]+)"', r"\[\[[^\]]+\]\]", r'id="([^"]+)"'):
            self.assertEqual(Counter(re.findall(pattern, en)), Counter(re.findall(pattern, ja)), pattern)
        self.assertEqual(en.count("<td"), ja.count("<td"))
        self.assertEqual(en.count("<p"), ja.count("<p"))
        digits = lambda text: Counter(re.findall(r"\d+(?:\.\d+)?%", text))
        self.assertEqual(digits(prose("en")), digits(prose("ja")))

    def test_the_voice(self):
        en, ja = prose("en"), prose("ja")
        for banned in ("—", "–", "Of course", "――"):
            self.assertNotIn(banned, section("en"))
            self.assertNotIn(banned, section("ja"))
        self.assertIsNone(re.search(r"(?<!も)のである", ja))
        self.assertLessEqual(len(re.findall(r"ではなく", ja)), 1)
        self.assertLessEqual(len(re.findall(r"\bnot\b[^.]{0,60}\bbut\b|, not ", en)), 1)
        for lang in build.PAGES:
            self.assertIn('href="https://riichi.miai.moe/"', section(lang))

    def test_the_chapter_is_listed_and_announced(self):
        for lang, after in (("en", "After the chapters"), ("ja", "本編の後")):
            html = page(lang)
            self.assertIn('<li><a href="#outside-order"><span class="contents-num">60</span>', html)
            self.assertEqual(html.count('<li class="is-latest">'), 1)
            newest = re.search(r'<li class="is-latest">.*?</li>', html, re.S).group(0)
            self.assertIn('<a href="#outside-order">', newest)
            for anchor in ("fix-58-short", "fix-58-rule"):  # chapter 58 is corrected, and the notice points at it
                self.assertEqual(html.count(f'<mark id="{anchor}" class="guide-changed">'), 1)
                self.assertIn(f'href="#{anchor}"', html[:html.index('id="chapters-title"')])
            before = html[html.index('<section class="point" id="sure-spots">'):html.index('<section class="point" id="outside-order">')]
            self.assertIn('href="#outside-order"><span class="chapter-next-label">', before)
            self.assertNotIn(f'aria-label="{after}"', before)
            self.assertIn(f'aria-label="{after}"', html[html.index('<section class="point" id="outside-order">'):html.index('id="method"')])
            self.assertIn("mine_outside_order.py", html[html.index('id="method"'):])


if __name__ == "__main__":
    unittest.main()
