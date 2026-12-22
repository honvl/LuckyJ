"""Chapter 58 of the personal guide: the early discards of a hand full of honors and terminals.

The chapter's figures, tables and example hands are drawn by ``scripts/build_early_discards.py`` from
``analysis/early-discards-2026-12-22.json`` (``scripts/mine_early_discards.py summary``). Every hand is sorted once, by
its first discard. The prose quotes the same file, and every example is a turn of the player's own that the site's
replay opens. Chapter 60 was folded into this chapter on 22 December 2026.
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
import mine_early_discards as mine  # noqa: E402

DATA = json.loads(build.DATA.read_text(encoding="utf-8"))
PAGES = build.PAGES
WHO = build.WHO
pct = build.pct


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


def examples():
    return [e for hand in DATA["examples"].values() for e in hand]


def row(turn, hand, played, best):
    """One decision as ``load_rows`` gives it: a dealer in the East round at a quiet table."""
    counts = Counter(hand.split())
    full = [counts[t] for t in mine.TILES]
    kind = lambda t: mine.tile_kind(full, mine.TILES.index(t), 0, 0)
    return {"g": "g", "h": 0, "turn": turn, "hand": hand, "sw": 0, "rw": 0, "quiet": True,
            "outside": sum(n for t, n in counts.items() if mine.is_outside(t)),
            "x": {"t": played, "kind": kind(played)}, "y": {"t": best, "kind": kind(best)}}


class CountTests(unittest.TestCase):
    def test_a_hand_keeps_its_deal_while_its_winds_leave(self):
        rows = [row(1, "3m 3m 5m 8m 1p 7p 1s 1s 2s 5s 6s E W C", "W", "W"),
                row(2, "3m 3m 5m 7m 8m 1p 7p 1s 1s 2s 5s 6s E C", "1p", "7p")]
        mine.follow_hands(rows)
        self.assertEqual([r["dealt"] for r in rows], [6, 6])
        self.assertEqual([r["outside"] for r in rows], [6, 5])
        self.assertEqual([r["drawn"] for r in rows], [None, "7m"])
        both = {"you": rows, "luckyj": rows}
        cell = mine.inside_first(both, ("terminal",), lambda r: r["dealt"] == 6 and r["turn"] == 2)
        self.assertEqual((cell["you"], cell["mikiri"], cell["you_n"]), (0.0, 100.0, 1))
        self.assertEqual(mine.inside_first(both, keep=lambda r: r["dealt"] == 5)["you_n"], 0)

    def test_a_hand_without_its_first_discard_is_left_out(self):
        rows = [row(2, "3m 3m 5m 7m 8m 1p 7p 1s 1s 2s 5s 6s E C", "1p", "1p")]
        mine.follow_hands(rows)
        self.assertIsNone(rows[0]["dealt"])
        self.assertEqual(mine.head_to_head(rows, "x"), [])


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
        self.assertEqual(DATA["samples"]["you"]["games"], 370)
        self.assertEqual(DATA["samples"]["luckyj"]["games"], 1079)
        self.assertEqual(sum(band["discards"]["you"] for band in DATA["bands"].values()), DATA["samples"]["you"]["discards"])
        curves = DATA["by_dealt"]
        lo, hi = curves["range"]
        for who in WHO:
            self.assertEqual([p[0] for p in curves[who]["points"]], list(range(lo, hi + 1)))
        for c, k, n in curves["you"]["points"]:
            self.assertGreaterEqual(n, DATA["min_decisions_per_point"], c)
        for who in WHO:  # the deal's turns add up to the split by what is left
            for turn in ("3", "4"):
                parts = sum(DATA["wind_by_left"][k][turn][who + "_n"] for k in ("five", "six"))
                self.assertLessEqual(parts, DATA["by_turn"]["six"]["guest"][turn][who + "_n"])

    def test_what_the_chapter_claims(self):
        one = DATA["bands"]["1-6"]
        self.assertGreater(one["widest"]["you"], one["widest"]["luckyj"])
        self.assertGreater(one["gap_share_not_narrower"], 55)
        self.assertGreater(one["gap_share_with_an_outside_tile"], 75)
        dealt = DATA["by_dealt"]
        for count in "2345":  # dealt five or fewer: the three within four points
            values = [dealt[who]["at"][count][0] for who in WHO]
            self.assertLess(max(values) - min(values), 4, count)
        for count in "678":  # dealt six or more: the player's 95% range is under both AIs'
            for who in ("luckyj", "mikiri"):
                self.assertLess(dealt["you"]["at"][count][2], dealt[who]["at"][count][1], (count, who))
        self.assertLess(dealt["you"]["at"]["8"][0] - dealt["you"]["at"]["5"][0], 2)
        for turn, cell in DATA["by_left"]["four"].items():
            self.assertLess(max(cell[w] for w in WHO) - min(cell[w] for w in WHO), 4, turn)
        for turn, cell in DATA["by_left"]["six"].items():
            for who in ("luckyj", "mikiri"):
                self.assertGreater(cell[who] - cell["you"], 6, (turn, who))
        for who in ("luckyj", "mikiri"):  # what is left says more than what was dealt
            self.assertGreater(DATA["left_or_dealt"][who]["left"], DATA["left_or_dealt"][who]["dealt"] + 20)
        for kind in ("guest", "terminal"):  # the check table: five or fewer shows no gap over six points
            for turn in "1234":
                cell = DATA["by_turn"]["five"][kind][turn]
                for who in ("luckyj", "mikiri"):
                    self.assertLess(abs(cell[who] - cell["you"]), 6, (kind, turn, who))
        for turn in "1234":
            for who in ("luckyj", "mikiri"):
                self.assertLess(DATA["wind_curve"]["you"]["at"][turn][2], DATA["wind_curve"][who]["at"][turn][1], (turn, who))
        for turn in "34":  # the switch belongs to the hands that are still full
            six, five = (DATA["wind_by_left"][k][turn]["luckyj"] for k in ("six", "five"))
            self.assertGreater(six, 45)
            self.assertLess(five, 35)
        for cell in DATA["wind_drawn_or_held"].values():
            for who in WHO:
                self.assertLess(cell["drawn"][who], cell["held"][who])
        value = DATA["value_no_wind"]
        for n in "123":  # with no honor pair the lone honor goes first more often, down to the last one
            self.assertLess(value["no_pair"][n]["luckyj"], 45)
            self.assertLess(abs(value["no_pair"][n]["luckyj"] - value["no_pair"][n]["you"]), 6)
        for deal in ("pair_six", "pair_five"):  # beside a pair the inside tile goes first, whatever the deal
            self.assertGreater(value[deal]["1"]["luckyj"], 65)
            self.assertGreater(value[deal]["1"]["luckyj"] - value[deal]["1"]["you"], 10)
        first = DATA["wind_on_turn_1"]
        self.assertGreater(first["pair"]["luckyj"], 2 * first["pair"]["you"])
        self.assertLess(abs(first["flush"]["luckyj"] - first["flush"]["you"]), 4)
        away = {r["away"]: r for r in DATA["by_distance"]}
        self.assertLess(abs(away[2]["you"] - away[2]["luckyj"]), 3)
        for steps in (3, 4):
            self.assertGreater(away[steps]["luckyj"] - away[steps]["you"], 6)
        late = DATA["bands"]["7-12"]["outside_goes"]  # turns 7 to 12 give no rule: LuckyJ is with the player
        self.assertLess(abs(late["you"] - late["luckyj"]), 2)
        self.assertGreater(late["luckyj"] - late["mikiri"], 4)

    def test_the_prose_quotes_the_data(self):
        one, two, value = DATA["bands"]["1-6"], DATA["bands"]["7-12"], DATA["value_no_wind"]
        two_ways = ("you", "luckyj")
        numbers = [f"{DATA['samples'][w]['discards']:,}" for w in two_ways] + [f"{one['quiet'][w]:,}" for w in two_ways]
        numbers += [f"{one['widest'][w]:.1f}%" for w in WHO] + [f"{b['low'][w]:.1f}%" for b in (one, two) for w in two_ways]
        numbers += [pct(one["gap_share_not_narrower"]), pct(one["gap_share_with_an_outside_tile"])]
        numbers += [pct(DATA["by_dealt"][w]["at"][c][0]) for c in "5678" for w in WHO]
        numbers += [f"{DATA['left']['you']['6'][t]:.1f}" for t in "234"]
        numbers += [pct(DATA["by_left"]["six"][t][w]) for t in "234" for w in two_ways]
        numbers += [pct(DATA["first_discard"]["six"]["luckyj"][k]) for k in ("guest", "terminal", "inside")]
        numbers += [pct(DATA["wind_curve"][w]["at"][t][0]) for t in "1234" for w in two_ways]
        numbers += [pct(DATA["wind_by_left"][k][t]["luckyj"]) for k in ("six", "five") for t in "34"]
        numbers += [pct(DATA["wind_drawn_or_held"]["3"][k]["luckyj"]) for k in ("held", "drawn")]
        numbers += [pct(DATA["by_turn"]["six"]["terminal"][t][w]) for t in "1234" for w in two_ways]
        numbers += [pct(value["no_pair"][n][w]) for n in "123" for w in two_ways] + [pct(value["no_pair"]["1"]["mikiri"])]
        numbers += [pct(value["pair_six"][n][w]) for n in "12" for w in two_ways] + [pct(value["pair_five"]["1"][w]) for w in two_ways]
        numbers += [pct(DATA["wind_on_turn_1"]["pair"][w]) for w in WHO] + [pct(DATA["wind_on_turn_1"]["flush"][w]) for w in two_ways]
        numbers += [pct(r[w]) for r in DATA["by_distance"] if r["away"] in (3, 4) for w in WHO]
        numbers += [f"{DATA['loose_dora'][b][w]:.1f}%" for b in ("1-6", "7-12") for w in WHO]
        numbers += [f"{DATA['dealt_hands'][w][k]:,}" for w in two_ways for k in ("five", "six")]
        for lang in PAGES:
            text = prose(lang)
            for number in numbers:
                self.assertRegex(text, rf"(?<![\d.,]){re.escape(number)}", (lang, number))
            for who in two_ways:
                self.assertRegex(text, rf"(?<![\d.]){DATA['clean']['kept_outside_low'][who]:.1f}(?![\d%])", lang)

    def test_the_examples_are_the_players_turns(self):
        for lang in PAGES:
            links = re.findall(r'<a href="(replay\.html\?g=[^"]+)" data-you="([^"]+)"', section(lang))
            self.assertEqual(sorted(links), sorted((build.replay_href(e), e["you"]) for e in examples()), lang)
        for e in examples():
            self.assertEqual(len(e["hand"]), 11 if e["game"].startswith("261117-cfbd") and e["turn"] >= 3 else 14)
            self.assertIn(e["you"], e["hand"])
            self.assertIn(e["mikiri"], e["hand"])
            self.assertEqual(e["outside"], sum(mine.is_outside(t.rstrip("r")) for t in e["hand"]))
        walks = DATA["examples"]
        self.assertTrue(all(e["dealt"] >= 6 and e["outside"] >= 6 for e in walks["still_full"]))
        self.assertTrue(all(not e["same"] and e["mikiri"] == "4m" for e in walks["still_full"][1:]))
        self.assertEqual([e["outside"] for e in walks["down_to_five"]], [6, 5, 5, 5])
        for name in ("down_to_five", "drawn", "honors", "flush"):
            self.assertTrue(all(e["same"] for e in walks[name]), name)
        self.assertEqual([e["drawn"] for e in walks["drawn"][1:]], ["W", "S"])
        for e in walks["clean"] + walks["clean_more"]:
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
            self.assertNotIn(banned, section("en"))
            self.assertNotIn(banned, section("ja"))
        self.assertIsNone(re.search(r"(?<!も)のである", ja))
        self.assertLessEqual(len(re.findall(r"ではなく", ja)), 1)
        self.assertLessEqual(len(re.findall(r"\bnot\b[^.]{0,60}\bbut\b|, not ", en)), 1)
        for line in section("ja").splitlines():  # one line per paragraph in the Japanese edition
            if re.match(r"\s*<p[ >]", line) and "timing-" not in line:
                self.assertTrue(line.rstrip().endswith("</p>"), line[:80])
        for lang in PAGES:  # chapter 58 credits the engine
            self.assertIn('href="https://riichi.miai.moe/"', section(lang))

    def test_the_chapter_is_listed_and_announced(self):
        for lang in PAGES:
            html = page(lang)
            self.assertIn('<li><a href="#early-discards"><span class="contents-num">58</span>', html)
            self.assertNotIn('<span class="contents-num">60</span>', html)
            self.assertNotIn('<section class="point" id="outside-order">', html)
            self.assertEqual(html.count('id="outside-order"'), 1)  # links to the old chapter 60 land on the order
            self.assertIn('id="outside-order"', section(lang))
            title = re.search(r"<h3>(.*?)</h3>", section(lang))[1]
            self.assertEqual(html.count(title), 3, lang)  # the chapter, the contents, and chapter 57's next link
            news = html[:html.index('id="chapters-title"')]
            self.assertEqual(html.count('<li class="is-latest">'), 1)
            newest = re.search(r'<li class="is-latest">.*?</li>', news, re.S)[0]
            self.assertIn('<a href="#early-discards">', newest)
            for anchor in ("fix-58-short", "fix-58-rule"):
                self.assertEqual(html.count(f'<mark id="{anchor}" class="guide-changed">'), 1)
                self.assertIn(f'href="#{anchor}"', news)
            self.assertIn('href="#add-57-early"', news)
            self.assertEqual(html.count('id="add-57-early"'), 1)
            self.assertIn('href="#early-discards"><span class="chapter-next-label">', html)
            self.assertIn("mine_early_discards.py", html[html.index('id="method"'):])
            self.assertNotIn("outside_order", html)
            self.assertIn("honver.css?v=20261222-dealt", html)
        self.assertIn("Fifty-nine chapters", page("en"))
        self.assertIn("59の章", page("ja"))


if __name__ == "__main__":
    unittest.main()
