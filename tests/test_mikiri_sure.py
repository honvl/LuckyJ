"""Chapter 59 of the personal guide: where Mikiri is sure, LuckyJ agrees and the player plays otherwise.

The chapter's table, chart and example hands are drawn by ``scripts/build_mikiri_sure.py`` from
``analysis/mikiri-sure-2026-12-19.json`` (``scripts/mine_mikiri_sure.py summary``). The prose quotes the same file,
and every example is a turn of the player's own that the site's replay opens.
"""

import json
import re
import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_mikiri_sure as build  # noqa: E402

DATA = json.loads((ROOT / "analysis" / "mikiri-sure-2026-12-19.json").read_text(encoding="utf-8"))
DUEL = json.loads((ROOT / "analysis" / "mikiri-duel-2026-12-17.json").read_text(encoding="utf-8"))
PAGES = {"en": ROOT / "site" / "honver.html", "ja": ROOT / "site" / "honver-ja.html"}
ONE, TENPAI = DATA["push"]["one_away"], DATA["push"]["tenpai"]


def page(lang):
    return PAGES[lang].read_text(encoding="utf-8")


def section(lang):
    html = page(lang)
    start = html.index('<section class="point" id="sure-spots">')
    return html[start:html.index("</section>", start)]


def prose(lang):
    text = section(lang)
    for part in build.PARTS:
        text = re.sub(rf"<!-- {part} -->.*?<!-- /{part} -->", "", text, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text)).replace("&#8217;", "’")


def share(pair):
    return 100 * pair[0] / pair[1]


def p1(pair):
    return f"{share(pair):.1f}%"


def fitted(who, count):
    return f"{int(ONE[who]['fit']['at'][str(count)][0] + 0.5)}%"


class MikiriSureTests(unittest.TestCase):
    def test_the_pages_draw_the_data(self):
        for lang in PAGES:
            html = page(lang)
            for part in build.PARTS:
                start, end = f"<!-- {part} -->", f"<!-- /{part} -->"
                self.assertEqual(html.count(start), 1, (lang, part))
                drawn = html[html.index(start) + len(start):html.index(end)].strip()
                self.assertEqual(drawn, build.render(part, lang, DATA).strip(), (lang, part))
                self.assertIn(start, section(lang), (lang, part))

    def test_the_findings(self):
        """What the chapter claims, read from the data file."""
        you, lj = ONE["you"], ONE["luckyj"]
        self.assertGreater(share(lj["sure_stay"]) - share(you["sure_stay"]), 12)  # the push gap, one away
        self.assertLess(abs(share(lj["sure_fold"]) - share(you["sure_fold"])), 3)  # the folds agree
        self.assertLess(abs(you["sure_share"] - lj["sure_share"]), 3)  # the same kind of spots
        self.assertLess(share(TENPAI["luckyj"]["sure_stay"]) - share(TENPAI["you"]["sure_stay"]), 7)
        for who in ("you", "luckyj"):  # each line falls as the safe tiles rise, the player's by much more
            at = [ONE[who]["fit"]["at"][str(c)][0] for c in range(4)]
            self.assertEqual(at, sorted(at, reverse=True), who)
        drop = lambda who: ONE[who]["fit"]["at"]["0"][0] - ONE[who]["fit"]["at"]["3"][0]  # noqa: E731
        self.assertGreater(drop("you"), 3 * drop("luckyj"))
        self.assertLess(ONE["you"]["fit"]["at"]["2"][2], ONE["luckyj"]["fit"]["at"]["2"][1])  # the bands part at two
        for count, _, hands in you["points"]:
            self.assertGreaterEqual(hands, 5, count)
        pair = DATA["pon_pair"]
        self.assertGreater(share(pair["luckyj"]["all"]), 1.8 * share(pair["you"]["all"]))
        self.assertGreater(share(pair["luckyj"]["sure_call"]) - share(pair["you"]["sure_call"]), 30)
        honor = DATA["honor_pon"]
        self.assertGreater(share(honor["you"]["sure_pass"]), 2 * share(honor["luckyj"]["sure_pass"]))
        self.assertLess(abs(share(honor["you"]["nearer"]) - share(honor["luckyj"]["nearer"])), 3)
        self.assertGreater(honor["mikiri_sure_pass_share"]["not_nearer"], 4 * honor["mikiri_sure_pass_share"]["nearer"])
        riichi = DATA["riichi"]  # no gap by hand; by turn it looks more than twice as wide
        by_hand = share(riichi["luckyj"]["hands"]) - share(riichi["you"]["hands"])
        by_turn = share(riichi["luckyj"]["turns"]) - share(riichi["you"]["turns"])
        self.assertLess(by_hand, 3)
        self.assertGreater(by_turn, 2 * by_hand)
        follow = {row["key"]: row for row in DATA["follow"]}
        self.assertEqual(follow["push_one_away"]["you"], you["sure_stay"])
        self.assertEqual(follow["honor_pass"]["you"], [honor["you"]["sure_pass"][1] - honor["you"]["sure_pass"][0], honor["you"]["sure_pass"][1]])
        for row in DATA["follow"]:
            self.assertGreater(share(row["luckyj"]), 87, row["key"])

    def test_the_prose_quotes_the_data(self):
        you, lj = ONE["you"], ONE["luckyj"]
        pair, honor, riichi, callers = DATA["pon_pair"], DATA["honor_pon"], DATA["riichi"], DATA["callers"]
        quoted = [p1(you["sure_stay"]), p1(lj["sure_stay"]), p1(you["sure_fold"]), p1(lj["sure_fold"]),
                  p1(TENPAI["you"]["sure_stay"]), p1(TENPAI["luckyj"]["sure_stay"]),
                  p1(you["closed"]), p1(lj["closed"]), p1(you["open"]), p1(lj["open"]), p1(you["before"]), p1(you["since"]),
                  p1(pair["you"]["all"]), p1(pair["luckyj"]["all"]), f'{pair["you"]["mikiri"]}%',
                  p1(honor["you"]["all"]), p1(honor["luckyj"]["all"]), p1(honor["you"]["not_nearer"]), p1(honor["luckyj"]["not_nearer"]),
                  p1(riichi["you"]["hands"]), p1(riichi["luckyj"]["hands"]), p1(riichi["you"]["turns"]), p1(riichi["luckyj"]["turns"]),
                  f'{you["sure_share"]}%', f'{you["fold_share"]}%', f'{lj["fold_share"]}%']
        quoted += [fitted(who, c) for who in ("you", "luckyj") for c in range(4)]
        quoted += [f"{v}%" for v in ONE["mikiri_sure_by_acceptance"].values()] + [f"{v}%" for v in ONE["mikiri_sure_by_turn"].values()]
        quoted += [f"{v}%" for v in honor["mikiri_sure_pass_share"].values()]
        for lang in PAGES:
            text = prose(lang)
            for value in quoted:
                self.assertIn(value, text, (lang, value))
            for value in (f"{100 * callers[who]['safe_for_live'][0] / callers[who]['safe_for_live'][1]:.1f}" for who in ("you", "luckyj")):
                self.assertIn(value, text, (lang, value))
            self.assertIn(f"{DUEL['challengers']['mikB']['avg_rank']:.2f}", text, lang)
            self.assertIn("2.259", text, lang)
            self.assertIn("1,076", text, lang)
        en = prose("en")
        for k, total in (you["sure_stay"], lj["sure_stay"], pair["you"]["sure_call"], pair["luckyj"]["sure_call"],
                         honor["you"]["sure_pass"], honor["luckyj"]["sure_pass"], riichi["you"]["hands"]):
            self.assertIn(f"{k:,} of {total:,}", en)

    def test_the_examples_are_the_players_own_turns(self):
        examples = DATA["examples"]
        for e in examples["push"]:
            self.assertEqual(len(e["hand"]), 14)
            self.assertIn(e["you"], e["hand"])
            self.assertIn(e["mikiri"], e["hand"])
            self.assertNotEqual(e["you"], e["mikiri"])
            self.assertGreater(e["mikiri_pct"], 95)
            self.assertEqual(e["you_away"], 2)  # the safe tile thrown took the hand from one away to two
            self.assertGreaterEqual(e["safe"], 1)
            self.assertGreaterEqual(e["riichis"], 1)
        for e in examples["pon"]:
            self.assertEqual(len(e["hand"]), 13)
            self.assertEqual(e["you"], "pass")
            self.assertGreater(e["pon_pct"], 95)
            self.assertLess(e["away_after"], e["away"])
            self.assertTrue(e["value_pairs"])
            self.assertNotIn(e["pai"], e["value_pairs"])
            self.assertGreaterEqual(sum(t.rstrip("r") == e["pai"] for t in e["hand"]), 2)
        for e in examples["pass"]:
            self.assertEqual(len(e["hand"]), 13)
            self.assertEqual(e["you"], "pon")
            self.assertGreater(e["pass_pct"], 95)
            self.assertGreaterEqual(e["away_after"], e["away"])  # the pon brings none of these hands nearer
            self.assertEqual(e["value_pairs"], [e["pai"]])
        for lang in PAGES:
            text = section(lang)
            turns = re.findall(r'<a href="(replay\.html\?g=[^"]+&amp;t=\d+)" data-you="([^"]+)"', text)
            self.assertEqual(len(turns), len(examples["push"]), lang)
            for e in examples["push"]:
                href = f'replay.html?g={e["game"]}&amp;r={e["round"].replace(" ", "+")}&amp;t={e["turn"]}'
                self.assertIn((href, e["you"]), turns, (lang, e["round"]))
            events = re.findall(r'<a href="(replay\.html\?g=[^"]+&amp;e=\d+)">', text)
            self.assertEqual(len(events), len(examples["pon"]) + len(examples["pass"]), lang)
            for e in examples["pon"] + examples["pass"]:
                href = f'replay.html?g={e["game"]}&amp;r={e["round"].replace(" ", "+")}&amp;e={e["event"]}'
                self.assertIn(href, events, (lang, e["round"]))
                game = json.loads((ROOT / "site" / "replays" / f'{e["game"]}.json').read_text(encoding="utf-8"))
                hand = next(h for h in game["hands"] if h["round"] == e["round"])
                rated = next(a for a in hand["ai"] if a["i"] == e["event"])  # the replay rates the same call chance
                self.assertEqual(rated["you"], e["you"])
                self.assertGreater(dict(rated["p"])[{"pass": "pon", "pon": "pass"}[e["you"]]], 0.95)

    def test_the_two_editions_match(self):
        en, ja = section("en"), section("ja")
        for pattern in (r'href="([^"]+)"', r'data-you="([^"]+)"', r"\[\[[^\]]+\]\]", r'id="([^"]+)"'):
            self.assertEqual(Counter(re.findall(pattern, en)), Counter(re.findall(pattern, ja)), pattern)
        self.assertEqual(en.count("<td"), ja.count("<td"))
        self.assertEqual(en.count("<p"), ja.count("<p"))
        digits = lambda text: Counter(re.findall(r"\d+(?:\.\d+)?%", text))  # noqa: E731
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
        for lang in PAGES:  # the chapter credits the engine and says which AI the guide follows
            self.assertIn('href="https://riichi.miai.moe/"', section(lang))
            self.assertIn('href="#add-53-luckyj"', section(lang))
        self.assertIn("the guide stays with LuckyJ", en)
        self.assertIn("LuckyJに従う", ja)

    def test_the_chapter_is_listed_and_announced(self):
        for lang, after in (("en", "After the chapters"), ("ja", "本編の後")):
            html = page(lang)
            self.assertIn('<li><a href="#sure-spots"><span class="contents-num">59</span>', html)
            self.assertEqual(html.count('<li class="is-latest">'), 1)
            newest = re.search(r'<li class="is-latest">.*?</li>', html, re.S).group(0)
            self.assertIn('<a href="#sure-spots">', newest)
            before = html[html.index('<section class="point" id="early-discards">'):html.index('<section class="point" id="sure-spots">')]
            self.assertIn('href="#sure-spots"><span class="chapter-next-label">', before)
            self.assertNotIn(f'aria-label="{after}"', before)
            self.assertIn(f'aria-label="{after}"', html[html.index('<section class="point" id="sure-spots">'):html.index('id="method"')])
            self.assertIn("mine_mikiri_sure.py", html[html.index('id="method"'):])
            self.assertIn("honver.css?v=20261219-sure", html)
        self.assertIn("Fifty-nine chapters", page("en"))
        self.assertIn("59の章", page("ja"))


if __name__ == "__main__":
    unittest.main()
