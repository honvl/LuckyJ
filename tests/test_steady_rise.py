"""Chapter 51 of the personal guide: why the rank is stuck and what a steady rise takes.

Every figure the chapter cites comes from ``analysis/steady-rise-2026-11-10.json`` (``scripts/mine_steady_rise.py``).
"""

from __future__ import annotations

import json
import re
import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
DATA = json.loads((ROOT / "analysis" / "steady-rise-2026-11-10.json").read_text())
PAGES = {"en": ROOT / "site" / "honver.html", "ja": ROOT / "site" / "honver-ja.html"}
NEW_GAMES = {g["id"]: g for g in json.loads((ROOT / "site" / "replays" / "index.json").read_text())["games"] if g["date"] >= "2026-10-23 20:00"}
ROWS = [c for c in DATA["cuts"]["list"] if c["game"] in NEW_GAMES]  # the 25 cut deal-ins of the 61 newest games, in the table's order
LINKS = [f"replay.html?g={c['game']}&amp;r={c['round'].replace(' ', '+')}&amp;t={c['turn']}" for c in ROWS]
EXAMPLES = [LINKS[8], LINKS[9], LINKS[15]]


def section(lang: str) -> str:
    page = PAGES[lang].read_text(encoding="utf-8")
    start = page.index('<section class="point" id="steady-rise">')
    return page[start:page.index("</section>", start)]


def prose(lang: str) -> str:
    text = re.sub(r'href="[^"]*"', "", section(lang))
    text = re.sub(r"\[\[[^\]]+\]\]", " ", text)
    text = re.sub(r"<[^>]+>", " ", text)
    return " ".join(re.sub(r"&#\d+;", " ", text).split())


class TheGamesTests(unittest.TestCase):
    def test_the_61_games(self):
        r = DATA["results"]
        self.assertEqual(DATA["games"], {"all": 303, "before": 80, "since": 223, "run": 25, "new": 61})
        self.assertEqual((r["new"]["places"], r["new"]["rank_points"], r["new"]["rank_points_a_game"]), ([18, 17, 13, 13], -72, -1.2))
        self.assertEqual([(r[k]["games"], r[k]["places"], r[k]["rank_points"], r[k]["rank_points_a_game"]) for k in ("new_first", "new_second")],
                         [(30, [8, 7, 7, 8], -660, -22.0), (31, [10, 10, 6, 5], 588, 19.0)])
        self.assertEqual((r["sd_a_game"], r["se_over_the_new_games"], r["rank"]), (148.7, 1161, {"now": 5620, "peak": 6749, "below_the_peak": 1129}))
        self.assertEqual(round(r["rank"]["below_the_peak"] / r["since_the_guide"]["rank_points_a_game"], -1), 230)

    def test_chapter_50s_check_came_back_as_a_run(self):
        c = DATA["chapter_50_check"]
        self.assertEqual([(c[k]["games"], c[k]["dealt_4_shanten_or_worse"], c[k]["won"], c[k]["won_pct"]) for k in ("usual", "run", "new")],
                         [(217, 1201, 198, 16.5), (25, 143, 42, 29.4), (61, 359, 60, 16.7)])
        self.assertEqual([(c[k]["tenpai_by_turn_10_pct"], c[k]["won_pct_all_hands"], c[k]["dealt_in_pct"]) for k in ("usual", "run", "new")],
                         [(31.2, 22.4, 11.4), (37.7, 31.9, 10.1), (27.7, 21.1, 9.2)])


class ThePaceTests(unittest.TestCase):
    def test_every_seat_under_the_saint_3_formula(self):
        p = DATA["pace"]
        self.assertEqual([(p[k]["seat_games"], p[k]["fourth_pct"], p[k]["rank_points_a_game"]) for k in ("you", "jade_human", "luckyj", "tokujou_human")],
                         [(223, 19.7, 4.9), (669, 26.8, -26.1), (1079, 16.9, 16.2), (3237, 27.7, -29.8)])
        self.assertEqual((p["above_the_table"], p["luckyj_in_your_seat"]), ({"you": 31.0, "luckyj": 46.0}, 19.9))
        self.assertEqual(round(p["luckyj_in_your_seat"] - p["you"]["rank_points_a_game"]), 15)

    def test_the_chance_of_ending_ahead(self):
        self.assertEqual([(c["pace"], c["games_per_1000"], c["ahead_after_50_pct"], c["ahead_after_100_pct"], c["ahead_after_200_pct"]) for c in DATA["climb"]],
                         [(5, 200, 59, 63, 68), (14, 71, 75, 83, 91), (20, 50, 83, 91, 97), (27, 37, 90, 97, 99)])

    def test_the_edges(self):
        e = DATA["edges"]
        self.assertEqual([[e[k][c]["points"] for c in ("win", "deal_ins", "tsumo_paid", "other", "net")] for k in ("you", "luckyj", "gap")],
                         [[1418, 1947, 245, -210, 3400], [2448, 2440, 311, -138, 5061], [1030, 493, 66, 72, 1661]])
        self.assertEqual(e["you"]["win"]["se"], 971)


class TheLiveTileTests(unittest.TestCase):
    def test_the_table(self):
        t = DATA["live_tiles"]
        rows = [(t[k]["not_tenpai_at_a_riichi"]["throws_a_game"], t[k]["not_tenpai_at_a_riichi"]["live_pct"]) + tuple(t[k]["not_tenpai_at_a_riichi"]["live"][c] for c in ("a_game", "deal_in_pct", "points_a_throw", "points_a_game"))
                for k in ("you", "luckyj", "jade_human", "tokujou_human")]
        self.assertEqual(rows, [(18.21, 27.9, 5.08, 3.62, 248, 1257), (16.64, 27.4, 4.56, 2.78, 166, 756), (17.99, 35.2, 6.34, 4.69, 318, 2014), (17.34, 34.0, 5.9, 4.84, 309, 1822)])
        self.assertEqual((t["you"]["not_tenpai_at_a_riichi"]["live"]["deal_ins"], t["you"]["not_tenpai_at_a_riichi"]["live"]["throws"]), (41, 1132))
        self.assertEqual(t["gap_to_luckyj"], {"points_a_game": 501, "rank_points_a_game": 4.2, "z_deal_in_rate": 1.5})

    def test_what_matches_luckyj(self):
        t = DATA["live_tiles"]
        self.assertEqual([(t[k]["tenpai_at_a_riichi_live"]["deal_in_pct"], t[k]["tenpai_at_a_riichi_live"]["points_a_game"], t[k]["not_tenpai_at_two_calls"]["points_a_game"]) for k in ("you", "luckyj")],
                         [(8.6, 986, 431), (9.04, 1161, 479)])

    def test_mikiri_marks_the_dangerous_ones(self):
        m = DATA["mortal_marker"]
        self.assertEqual([(m["not_tenpai"][k]["throws"], m["not_tenpai"][k]["a_game"], m["not_tenpai"][k]["deal_in_pct"], m["not_tenpai"][k]["points_a_throw"]) for k in ("disliked", "accepted")],
                         [(6876, 30.83, 0.89, 50.1), (16913, 75.84, 0.27, 13.8)])
        self.assertEqual([(m["live_at_a_riichi"][k]["throws"], m["live_at_a_riichi"][k]["deal_in_pct"], m["live_at_a_riichi"][k]["points_a_throw"]) for k in ("disliked", "accepted")],
                         [(459, 6.54, 438.6), (673, 1.63, 117.5)])
        self.assertEqual(m["at_the_accepted_cost"], {"points_a_game": 1119, "rank_points_a_game": 9.3})


class TheLeverTests(unittest.TestCase):
    def test_the_deal_in_classes(self):
        l = DATA["levers"]
        self.assertEqual((l["deal_ins"], l["fourths"], l["points_a_game"]), (248, 44, 6072))
        self.assertEqual([(l["classes"][k]["deal_ins"], l["classes"][k]["points_a_game"], l["classes"][k]["fourths_handed_back"], l["classes"][k]["rank_points_a_game_handed_back"])
                          for k in ("cut_accepted", "cut_disliked", "riichi_accepted", "riichi_disliked")],
                         [(97, 2123, 35, 16.9), (91, 2363, 33, 22.0), (37, 1033, 39, 10.7), (23, 553, 42, 3.7)])
        self.assertEqual(l["classes"]["cut_accepted"]["deal_ins"] + l["classes"]["riichi_accepted"]["deal_ins"], 134)
        self.assertEqual(l["classes"]["cut_disliked"]["a_game"], 0.41)
        self.assertEqual([round(4.9 + x) for x in (DATA["mortal_marker"]["at_the_accepted_cost"]["rank_points_a_game"], l["classes"]["cut_disliked"]["rank_points_a_game_handed_back"])], [14, 27])

    def test_the_91_cuts(self):
        c = DATA["cuts"]["since_the_guide"]
        self.assertEqual((c["count"], c["points"], c["not_tenpai"], c["one_shanten"], c["two_shanten_or_worse"]), (91, 527000, 61, 32, 29))
        self.assertEqual((c["mortal_as_close_or_closer"], c["mortal_tile_genbutsu"], c["held_a_genbutsu"], c["mortal_tile_deals_in"]), (58, 34, 67, 3))
        self.assertEqual(c["into"], {"riichi": {"count": 40, "points": 286200}, "caller": {"count": 40, "points": 182300}, "dama": {"count": 11, "points": 58500}})
        self.assertEqual(c["late_not_tenpai"], {"from_turn": 15, "count": 8, "points": 57600})
        n = DATA["cuts"]["new_games"]
        self.assertEqual((n["count"], n["points"], n["not_tenpai"]), (25, 152700, 14))

    def test_the_table_is_the_list(self):
        self.assertEqual(len(ROWS), 25)
        text = prose("en")
        for c, link in zip(ROWS, LINKS):
            self.assertIn(f"{c['mortal_tile_pct']}%", text)
            self.assertIn(f"{c['paid']:,}", text)
            self.assertEqual(link.count("&amp;t="), 1)
        self.assertEqual([c["shanten"] for c in ROWS], [1, 1, 2, 0, 1, 0, 1, 1, 1, 1, 2, 4, 0, 0, 0, 3, 0, 0, 0, 0, 1, 0, 1, 0, 2])
        self.assertEqual([c["into"] for c in ROWS].count("riichi"), 9)
        self.assertEqual([c["tile"] for c in ROWS][:4], ["8s", "8s", "2p", "4m"])
        self.assertEqual([c["mortal_tile"] for c in ROWS][:4], ["5pr", "6s", "5p", "6s"])
        self.assertEqual([c["mortal_tile_deals_in"] for c in ROWS], [False, False, True] + [False] * 22)
        self.assertEqual((sum(c["paid"] for c in ROWS), sum(1 for c in ROWS if c["shanten"] > 0)), (152700, 14))

    def test_the_luckyj_baseline(self):
        b = DATA["luckyj_baseline"]
        self.assertEqual(b["you"], {"throws": 23789, "under_25_share_pct": 28.9, "under_5_share_pct": 15.6})
        l = b["luckyj"]
        self.assertEqual((l["games"], l["hands_dropped"], l["under_25"]["share_pct"], l["under_5"]["share_pct"]), (1079, 2, 17.7, 7.2))
        self.assertEqual((l["under_25"]["deal_in_pct"], l["under_25"]["the_rest_deal_in_pct"], l["under_25"]["any_hand_deal_ins_a_game"], l["under_5"]["any_hand_deal_ins_a_game"]), (1.11, 0.28, 0.278, 0.218))
        self.assertEqual(b["under_25_to_luckyjs_count"], {"deal_ins_a_game": 0.41, "luckyj_deal_ins_a_game": 0.278, "fewer_a_game": 0.13, "points_a_game": 764, "rank_points_a_game": 6.3})
        m5 = DATA["at_5_percent"]
        self.assertEqual([(m5["marker"]["not_tenpai"][k]["throws"], m5["marker"]["not_tenpai"][k]["deal_in_pct"], m5["marker"]["not_tenpai"][k]["points_a_throw"]) for k in ("disliked", "accepted")],
                         [(3717, 1.4, 82.7), (20072, 0.27, 13.5)])
        self.assertEqual((m5["levers"]["classes"]["cut_disliked"]["a_game"], b["luckyj"]["under_5"]["any_hand_deal_ins_a_game"]), (0.35, 0.218))
        self.assertEqual(b["under_5_to_luckyjs_count"]["rank_points_a_game"], 6.4)


class TheExampleTests(unittest.TestCase):
    def hand(self, prefix: str, rnd: str) -> tuple[dict, dict]:
        game = json.loads(next((ROOT / "site/replays").glob(f"{prefix}-*.json")).read_text())
        return game, next(h for h in game["hands"] if h["round"] == rnd)

    def last_cut(self, game: dict, hand: dict) -> tuple[int, dict]:
        last = max(i for i, x in enumerate(hand["ev"]) if x[0] == "d" and x[1] == game["hero"])
        return last, next(a for a in hand["ai"] if a["i"] in (last - 1, last))

    def test_the_last_discard_of_the_hand(self):
        game, hand = self.hand("261027-28f3770c", "East 3-2")
        last, ai = self.last_cut(game, hand)
        self.assertEqual(last, len(hand["ev"]) - 1)  # nobody drew after it
        self.assertEqual(hand["ev"][last][2], "3m")
        self.assertEqual(hand["ev"][last - 1][:3], ["t", game["hero"], "9m"])
        p = dict(ai["p"])
        self.assertEqual((round(100 * p["5m"], 1), round(100 * p["5mr"], 1), round(100 * p["3m"], 1)), (79.9, 20.1, 0.0))
        win = hand["end"]["wins"][0]
        self.assertEqual((-win["deltas"][game["hero"]], win["value"]), (8600, "mangan, 8,000"))
        self.assertIn(["houtei", 1], win["yaku"])

    def test_two_threats(self):
        game, hand = self.hand("261029-ea85ea87", "South 4-0")
        hero = game["hero"]
        last, ai = self.last_cut(game, hand)
        self.assertEqual((hand["ev"][last][2], hand["scores"][hero], sorted(hand["scores"], reverse=True).index(hand["scores"][hero]) + 1), ("5sr", 26000, 2))
        self.assertEqual([round(100 * dict(ai["p"])[t], 1) for t in ("7m", "9s", "4m")], [70.8, 17.1, 12.1])
        win = hand["end"]["wins"][0]
        self.assertEqual((-win["deltas"][hero], [y[0] for y in win["yaku"]]), (7700, ["tanyao", "dora", "red five"]))
        riichi = next(x[1] for x in hand["ev"] if x[0] == "r")
        self.assertNotEqual(riichi, win["seat"])
        self.assertEqual(hand["scores"][riichi], min(hand["scores"]))
        river = lambda seat: [x[2] for x in hand["ev"][:last] if x[0] == "d" and x[1] == seat]  # noqa: E731
        self.assertEqual(sum(t in ("5s", "5sr") for t in river(riichi)), 2)
        self.assertIn("4m", river(riichi))
        self.assertIn("7m", river(riichi))
        self.assertIn("7m", river(win["seat"]))
        self.assertTrue({"1m", "7m"} <= set(river(win["seat"])))
        self.assertEqual(sorted(hand["after"], reverse=True).index(hand["after"][hero]) + 1, 3)

    def test_the_first_discard_after_a_riichi(self):
        game, hand = self.hand("261103-2a236e21", "South 3-3")
        hero = game["hero"]
        last, ai = self.last_cut(game, hand)
        self.assertEqual((hand["ev"][last][2], hand["ev"][last][3], hand["scores"][hero]), ("7p", 1, 9700))
        p = dict(ai["p"])
        self.assertEqual([round(100 * p[t], 1) for t in ("F", "E", "S", "7p")], [98.3, 1.2, 0.5, 0.0])
        win = hand["end"]["wins"][0]
        self.assertEqual((-win["deltas"][hero], ["ippatsu", 1] in win["yaku"]), (8900, True))
        river = [x[2] for x in hand["ev"][:last] if x[0] == "d" and x[1] == win["seat"]]
        self.assertTrue({"8s", "9m"} <= set(river))


class TheMinerTests(unittest.TestCase):
    def test_helpers(self):
        import mine_steady_rise as m

        self.assertEqual([m.code(t) for t in ("1m", "5mr", "9p", "5sr", "E", "F", "C")], [11, 15, 29, 35, 41, 46, 47])
        self.assertEqual(m.chance_ahead(0, 50, 148.7), 50)
        self.assertEqual(m.chance_ahead(20, 50, 148.7), 83)
        self.assertGreater(m.chance_ahead(5, 200, 148.7), m.chance_ahead(5, 50, 148.7))


class TheChapterTests(unittest.TestCase):
    def test_the_prose_carries_the_figures(self):
        text = prose("en")
        for phrase in ("61 games from 23 October to 10 November", "18 firsts, 17 seconds, 13 thirds and 13 fourths", "72 rank points, 1.2 a game", "5,620", "1,129 under the peak of 6,749",
                       "+4.9 rank points a game", "8, 7, 7, 8", "660, 22.0 a game down", "10, 10, 6, 5 for +588, 19.0 a game up", "148.7", "about 1,161",
                       "16.5%, 198 of 1,201", "29.4%, 42 of 143", "16.7%, 60 of 359", "27.7%", "9.2%", "60 of the 359",
                       "31.0 rank points a game above", "46.0 above", "about +19.9 a game in your seat", "about 15 rank points a game",
                       "41 times in 100", "about 230 games", "17 times in 100", "over 200 games",
                       "error of 971", "1,030 on wins", "493 on deal-ins", "27.9% of these discards against 27.4%", "1,257 points a game against 756", "gap of 501 is 4.2 rank points",
                       "41 deal-ins in 1,132 throws", "1.5 standard errors", "8.60%", "986 a game", "9.04% and 1,161", "431 a game", "479",
                       "23,789 discards", "6,876 of them under 25%, 30.8 a game", "0.89%", "50.1 points a throw", "16,913 it accepted dealt in 0.27% and cost 13.8",
                       "459", "6.54%", "438.6", "673 it accepted 1.63% at 117.5", "3,717 throws under 5%", "1.40% of the time", "82.7 points a throw", "0.27% at 13.5", "17.7% of its discards", "7.2% under 5%", "28.9%", "15.6%", "1.11% against 0.28%",
                       "Of the 248 deal-ins, 134 came on a tile or a riichi that Mikiri rated 25% or more", "22.0 rank points a game, which is a ceiling", "1,119 points a game, 9.3 rank points", "+14 and +27 rows",
                       "0.28 deal-ins a game (0.22 under 5%) against your 0.41 (0.35)", "0.13 fewer a game, 764 points, 6.3 rank points",
                       "527,000 points", "Of the 91, 61", "32 at 1-shanten and 29 at 2-shanten or worse", "In 58 of the 91", "In the other 33", "34 times, and you held one 67 times", "dealt in 3 times",
                       "40 times (286,200 points)", "40 times (182,300)", "11 times (58,500)", "8 came on your 15th turn or later", "57,600 points", "hold 25 of them, 152,700 points, 14 from",
                       "8,600", "79.9%", "20.1%", "26,000", "7,700", "70.8%", "17.1%", "12.1%", "9,700", "8,900", "98.3%", "1.2%", "0.5%", "0.35 a game now", "toward LuckyJ s 0.22", "0.41 against its 0.28", "303 games", "1,079 Tokujou games", "all 1,079 Tokujou games", "Over its 1,079 Tokujou games"):
            self.assertIn(phrase, text, phrase)

    def test_the_japanese_keeps_every_number(self):
        number = re.compile(r"\d[\d,]*(?:\.\d+)?")
        figures = lambda text: Counter(n.replace(",", "") for n in number.findall(text))
        missing = figures(prose("en")) - figures(prose("ja"))
        self.assertFalse(missing, dict(missing))

    def test_the_replay_links_open_the_turns(self):
        want = LINKS + EXAMPLES
        for lang in PAGES:
            links = re.findall(r'href="(replay\.html\?[^"]+)"', section(lang))
            self.assertEqual(links, want)
            for link in links:
                self.assertTrue((ROOT / "site" / "replays" / f"{link.split('g=')[1].split('&')[0]}.json").exists(), link)

    def test_the_chapter_says_mikiri_is_the_reviewer(self):
        for lang in PAGES:
            self.assertEqual(section(lang).count('id="mikiri-steady-rise"'), 1)
            self.assertFalse("Mortal" in re.sub(r"<code>.*?</code>", "", section(lang)), lang)
            self.assertEqual(len(re.findall(r'<mark id="fix-51-mikiri-\d" class="guide-changed">', section(lang))), 6)

    def test_the_voice(self):
        for lang in PAGES:
            self.assertNotIn("&#8212;", section(lang))
            self.assertNotIn("—", section(lang))
        self.assertNotIn("Of course", section("en"))
        self.assertLessEqual(len(re.findall(r"\bnot [a-z ]+, it is\b|\bis not [a-z ]+\. It is\b", prose("en"))), 1)

    def test_the_notice_and_the_chain_of_links(self):
        for lang, latest in (("en", '<a href="#steady-rise">Chapter 51 measures'), ("ja", '<a href="#steady-rise">第51章は、')):
            page = PAGES[lang].read_text(encoding="utf-8")
            # chapter 51 was the latest notice until chapter 52 went up on 18 November
            self.assertEqual(page.count('<li class="is-latest">'), 1)
            self.assertIn(latest, page)
            self.assertEqual(page.count('<span class="contents-num">51</span>'), 1)
            self.assertIn('href="#steady-rise"><span class="chapter-next-label">', page)
            self.assertIn("mine_steady_rise.py", page)


if __name__ == "__main__":
    unittest.main()
