"""Chapter 58 of the personal guide: what the low-rated early discards have in common.

The chapter's two charts and two tables are drawn by ``scripts/build_early_discards.py`` from
``analysis/early-discards-2026-12-18.json`` (``scripts/mine_early_discards.py summary``). The prose quotes the same
file, and every example is a turn of the player's own that the site's replay opens.
"""

import json
import re
import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_early_discards as build  # noqa: E402

DATA = json.loads((ROOT / "analysis" / "early-discards-2026-12-18.json").read_text(encoding="utf-8"))
PAGES = {"en": ROOT / "site" / "honver.html", "ja": ROOT / "site" / "honver-ja.html"}
WHO = ("you", "luckyj", "mikiri")


def page(lang):
    return PAGES[lang].read_text(encoding="utf-8")


def section(lang):
    html = page(lang)
    start = html.index('<section class="point" id="early-discards">')
    return html[start:html.index("</section>", start)]


def prose(lang):
    text = section(lang)
    for part in build.PARTS:
        text = re.sub(rf"<!-- {part} -->.*?<!-- /{part} -->", "", text, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text)).replace("&#8217;", "’")


def fitted(kind, who, count):
    return DATA["by_count"][kind][who]["at"][str(count)][0]


def pct(value):
    return f"{int(value + 0.5)}%"


class EarlyDiscardTests(unittest.TestCase):
    def test_the_pages_draw_the_data(self):
        for lang in PAGES:
            html = page(lang)
            for part in build.PARTS:
                start, end = f"<!-- {part} -->", f"<!-- /{part} -->"
                self.assertEqual(html.count(start), 1, (lang, part))
                drawn = html[html.index(start) + len(start):html.index(end)].strip()
                self.assertEqual(drawn, build.render(part, lang, DATA).strip(), (lang, part))
                self.assertIn(start, section(lang), (lang, part))

    def test_the_data_holds_together(self):
        self.assertEqual(DATA["low_means_under"], 0.05)
        self.assertEqual(DATA["samples"]["you"]["games"], 370)
        self.assertEqual(DATA["samples"]["luckyj"]["games"], 1079)
        for band in DATA["bands"].values():
            for who in ("you", "luckyj"):
                self.assertLess(band["quiet"][who], band["discards"][who])
            by_tile = band["low_by_tile"]
            by_speed = band["low_by_speed"]
            for who in ("you", "luckyj"):  # the two splits of the quiet low-rated discards add up to the same rate
                self.assertAlmostEqual(sum(row[who] for row in by_tile.values()),
                                       sum(row[who] for row in by_speed.values()), delta=0.06)
        self.assertEqual(sum(band["discards"]["you"] for band in DATA["bands"].values()), DATA["samples"]["you"]["discards"])
        for kind, curves in DATA["by_count"].items():
            lo, hi = curves["range"]
            for who in WHO:
                self.assertEqual([p[0] for p in curves[who]["points"]], list(range(lo, hi + 1)), (kind, who))
                self.assertEqual(sorted(int(c) for c in curves[who]["at"]), list(range(lo, hi + 1)))
                for c, k, n in curves[who]["points"]:
                    self.assertLessEqual(k, n)
            for c, k, n in curves["you"]["points"]:
                self.assertGreaterEqual(n, DATA["min_decisions_per_point"], (kind, c))

    def test_what_the_chapter_claims(self):
        any_ = DATA["by_count"]["any"]
        one = DATA["bands"]["1-6"]
        # tile counting is fine: the widest discard more often than LuckyJ, and most of the gap is not narrower
        self.assertGreater(one["widest"]["you"], one["widest"]["luckyj"])
        self.assertLess(one["a_step_slower"]["you"], one["a_step_slower"]["luckyj"])
        self.assertGreater(one["gap_share_not_narrower"], 55)
        self.assertGreater(one["gap_share_with_an_outside_tile"], 75)
        # at three and four outside tiles the three agree; from five up the player's 95% range clears both
        for count in (3, 4):
            values = [fitted("any", who, count) for who in WHO]
            self.assertLess(max(values) - min(values), 2.0, count)
        for count in (5, 6, 7, 8):
            low = any_["you"]["at"][str(count)][1]
            for who in ("luckyj", "mikiri"):
                self.assertGreater(low, any_[who]["at"][str(count)][2], (count, who))
        # each kind of outside tile, with seven in the hand
        for kind in ("guest", "value", "terminal"):
            low = DATA["by_count"][kind]["you"]["at"]["7"][1]
            for who in ("luckyj", "mikiri"):
                self.assertGreater(low, DATA["by_count"][kind][who]["at"]["7"][2], (kind, who))
        # the slow hands: no gap one away, a gap of nine points or more from three away
        rows = {row["away"]: row for row in DATA["full_hands_by_distance"]}
        self.assertLess(abs(rows[1]["you"] - rows[1]["luckyj"]), 4)
        for away in (3, 4, 5):
            self.assertGreater(rows[away]["you"] - rows[away]["luckyj"], 8, away)
        # the two kinds of flag cross between four and five outside tiles
        threw, kept = DATA["low_by_count"]["threw_outside"]["you"]["at"], DATA["low_by_count"]["kept_outside"]["you"]["at"]
        self.assertLess(threw["4"][0], kept["4"][0])
        self.assertGreater(threw["5"][0], kept["5"][0])
        ends = DATA["ends"]
        self.assertGreater(ends["full"]["threw_outside_low"]["you"], 4 * ends["full"]["threw_outside_low"]["luckyj"])
        self.assertGreater(ends["clean"]["kept_outside_low"]["you"], 3 * ends["clean"]["kept_outside_low"]["luckyj"])
        # turns 7 to 12 give no rule: LuckyJ is with the player there, within two points
        late = DATA["bands"]["7-12"]["head_to_head"]["any"]
        self.assertLess(abs(late["you"] - late["luckyj"]), 2)
        self.assertGreater(late["luckyj"] - late["mikiri"], 4)

    def test_the_prose_quotes_the_data(self):
        one, two = DATA["bands"]["1-6"], DATA["bands"]["7-12"]
        ends = DATA["ends"]
        numbers = [
            f"{DATA['samples']['you']['discards']:,}", f"{DATA['samples']['luckyj']['discards']:,}",
            f"{one['widest']['you']:.1f}%", f"{one['widest']['luckyj']:.1f}%", f"{one['widest']['mikiri']:.1f}%",
            f"{one['low']['you']:.1f}%", f"{one['low']['luckyj']:.1f}%",
            pct(one["gap_share_not_narrower"]), pct(one["gap_share_with_an_outside_tile"]),
            f"{two['low']['you']:.1f}%", f"{two['low']['luckyj']:.1f}%",
            f"{DATA['loose_dora']['1-6']['you']:.1f}%", f"{DATA['loose_dora']['1-6']['luckyj']:.1f}%",
            f"{one['quiet']['you']:,}", f"{one['quiet']['luckyj']:,}",
        ]
        numbers += [pct(fitted("any", who, count)) for who in WHO for count in (4, 7, 9)]
        numbers += [pct(fitted(kind, who, 7)) for kind in ("guest", "value", "terminal") for who in WHO]
        numbers += [pct(row[who]) for row in DATA["full_hands_by_distance"] for who in WHO]
        numbers += [pct(100 - int(fitted(kind, who, 7) + 0.5)) for kind in ("guest", "value") for who in ("you", "luckyj")]
        for lang in PAGES:
            text = prose(lang)
            for number in numbers:
                self.assertIn(number, text, (lang, number))
            for value in (ends["full"]["threw_outside_low"], ends["clean"]["kept_outside_low"]):
                for who in ("you", "luckyj"):
                    self.assertRegex(text, rf"(?<![\d.]){value[who]:.1f}(?![\d%])", (lang, value))

    def test_the_examples_are_the_players_turns(self):
        examples = [e for group in ("full", "clean", "clean_more", "late") for e in DATA["examples"][group]]
        self.assertEqual(len(examples), 10)
        for lang in PAGES:
            text = section(lang)
            links = re.findall(r'<a href="(replay\.html\?g=[^"]+)" data-you="([^"]+)"', text)
            self.assertEqual(len(links), len(examples), lang)
            for e in examples:
                self.assertIn((build.replay_href(e), e["you"]), links, (lang, e["round"], e["turn"]))
                self.assertLess(e["you_pct"], 5.0)  # every example is a discard Mikiri rates low
                self.assertNotEqual(e["you"], e["mikiri"])
                self.assertIn(e["you"], e["hand"])
                self.assertIn(e["mikiri"], e["hand"])
                self.assertEqual(len(e["hand"]), 14)
        for e in DATA["examples"]["full"]:
            self.assertGreaterEqual(e["outside"], 6)
            self.assertGreaterEqual(e["you_tiles"], e["mikiri_tiles"])  # the outside tile thrown kept the wider hand
        for e in DATA["examples"]["clean"] + DATA["examples"]["clean_more"]:
            self.assertLessEqual(e["outside"], 2)
            self.assertLess(e["you_tiles"], e["mikiri_tiles"])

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
            self.assertNotIn(banned, en)
            self.assertNotIn(banned, ja)
        self.assertIsNone(re.search(r"(?<!も)のである", ja))
        self.assertLessEqual(len(re.findall(r"ではなく", ja)), 1)
        self.assertLessEqual(len(re.findall(r"\bnot\b[^.]{0,60}\bbut\b|, not ", en)), 1)
        for line in section("ja").splitlines():  # one line per paragraph in the Japanese edition
            if re.match(r"\s*<p[ >]", line) and "timing-" not in line:
                self.assertTrue(line.rstrip().endswith("</p>"), line[:80])
        for lang in PAGES:  # chapter 58 credits the engine
            self.assertIn('href="https://riichi.miai.moe/"', section(lang))

    def test_the_chapter_is_listed_and_announced(self):
        for lang, after in (("en", "After the chapters"), ("ja", "本編の後")):
            html = page(lang)
            self.assertIn('<li><a href="#early-discards"><span class="contents-num">58</span>', html)
            self.assertEqual(html.count('<li class="is-latest">'), 1)
            notice = next(item for item in re.findall(r"<li[^>]*>.*?</li>", html[:html.index('id="chapters-title"')], re.S)
                          if '<a href="#early-discards">' in item)
            self.assertIn('href="#add-57-early"', notice)
            self.assertEqual(html.count('id="add-57-early"'), 1)
            rebuild = html[html.index('<section class="point" id="mikiri-rebuild">'):html.index('<section class="point" id="early-discards">')]
            self.assertIn('id="add-57-early"', rebuild)
            self.assertIn('href="#early-discards"><span class="chapter-next-label">', rebuild)
            self.assertIn(f'aria-label="{after}"', html[html.index('<section class="point" id="early-discards">'):html.index('id="method"')])
            self.assertIn("mine_early_discards.py", html[html.index('id="method"'):])
            self.assertIn("honver.css?v=20261219-sure", html)
        self.assertIn("Fifty-nine chapters", page("en"))
        self.assertIn("59の章", page("ja"))


if __name__ == "__main__":
    unittest.main()
