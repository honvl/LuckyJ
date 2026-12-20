#!/usr/bin/env python3
"""Draw chapter 59's table, figure and example hands from ``analysis/mikiri-sure-2026-12-19.json``
(``scripts/mine_mikiri_sure.py summary``).

Five pieces go into ``site/honver.html`` and, with Japanese labels, ``site/honver-ja.html``, each between its own
markers:

- ``sure-follow``: where Mikiri is sure, how often the player and LuckyJ do the same, one row per kind of choice.
- ``sure-safe``: one away from tenpai under a riichi, on the hands Mikiri is sure to stay in, how often the player and
  LuckyJ stay, over the count of safe tiles in the hand. One dot per count, sized by its hands, under a fitted curve
  with its 95% band.
- ``sure-push``, ``sure-pon``, ``sure-pass``: the player's own hands for the three differences, each a replay link.

The chart is static SVG in chapter 58's style (``build_early_discards``). ``--check`` exits non-zero when a page and
the data disagree.
"""

from __future__ import annotations

import html
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_early_discards as be  # noqa: E402

DATA = ROOT / "analysis" / "mikiri-sure-2026-12-19.json"
PAGES = be.PAGES
PARTS = ("sure-follow", "sure-safe", "sure-push", "sure-pon", "sure-pass")
WHO = ("you", "luckyj")
M, W, H, PH = be.M, be.W, be.H, be.PH
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
WINDS_JA = {"East": "東", "South": "南", "West": "西"}

TEXT = {
    "en": {
        "who": {"you": "You", "luckyj": "LuckyJ"},
        "band": "95% range of each fit",
        "axis": "Safe tiles in the hand",
        "follow_head": ("Where Mikiri is sure", "You do the same", "LuckyJ does the same"),
        "follow": {
            "push_one_away": "One away from tenpai under a riichi: stay in the hand",
            "push_tenpai": "Tenpai under a riichi: stay in the hand",
            "pon_pair": "A pair of value honors in the hand: pon another tile",
            "honor_pass": "A value honor comes out: pass the pon",
            "riichi": "Tenpai: declare riichi",
        },
        "of": "{k} of {n}",
        "safe_title": "Staying in the hand one away from tenpai, by the safe tiles you hold",
        "safe_sub": "A riichi is up, the hand is one away, staying costs a live tile and Mikiri is sure to stay. How often the "
                    "player stays, counted once per hand. One dot per count of safe tiles, sized by its hands; the lines are "
                    "fitted curves.",
        "safe_count": "{c} safe tiles",
        "safe_count_one": "1 safe tile",
        "safe_count_none": "No safe tile",
        "safe_foot": "{n} of your hands, fitted shares",
        "safe_aria": "{title}. Fitted share of hands stayed in, with 0, 1, 2 and 3 safe tiles: {rows}.",
        "safe_aria_row": "{who} {a}, {b}, {c} and {d}",
        "safe_caption": "Your 370 Jade-room games and LuckyJ&#8217;s seat in 1,079 Tokujou games. A safe tile is one every "
                        "player in riichi has thrown or let pass. Each hand is counted at the first turn Mikiri gives over 95% "
                        "to the discards that keep it one away. Counts with under 5 of your hands are not drawn.",
        "ex_head": ("The turn", "The hand and the choice"),
        "date": "{d} {mon}",
        "round": "{wind} {k}",
        "round_honba": "{wind} {k}, {h} honba",
        "push_link": "{date}, {round}, your {turn} turn",
        "call_link": "{date}, {round}, before your {turn} discard",
        "push_line": "You threw the safe {you} and fell to two away. Mikiri throws the {mikiri} at {p}% and stays one away with "
                     "{b} advancing tiles.",
        "pon_line": "The {pai} came out and you passed. Mikiri takes the pon at {p}%: the hand goes from {a} away to {b} "
                    "away, the {pair} pair still in it.",
        "pass_line": "You took the pon of the {pai}. Mikiri passes at {p}%: the hand is {a} away before the pon and {b} away "
                     "after it.",
        "away": {1: "one", 2: "two", 3: "three"},
        "join": "; ",
    },
    "ja": {
        "who": {"you": "あなた", "luckyj": "LuckyJ"},
        "band": "各当てはめの95%範囲",
        "axis": "手の中の安全牌の種類",
        "follow_head": ("Mikiriが確信している場面", "あなたが同じ選択をした", "LuckyJが同じ選択をした"),
        "follow": {
            "push_one_away": "リーチを受けた1シャンテン：手を崩さない",
            "push_tenpai": "リーチを受けたテンパイ：手を崩さない",
            "pon_pair": "役牌の対子がある手：ほかの牌をポンする",
            "honor_pass": "役牌が出た：ポンを見送る",
            "riichi": "テンパイ：リーチを宣言する",
        },
        "of": "{n}回中{k}回",
        "safe_title": "リーチを受けた1シャンテンで手を崩さない割合と、持っている安全牌",
        "safe_sub": "リーチが入っていて、手は1シャンテン、崩さないには生牌を切るしかなく、Mikiriが押しを確信している"
                    "場面。手を崩さなかった割合を1局につき1回数えた。点は安全牌の種類の数ごとで、局数に合わせた大きさ。"
                    "線は当てはめ曲線。",
        "safe_count": "安全牌 {c}種",
        "safe_count_one": "安全牌 1種",
        "safe_count_none": "安全牌なし",
        "safe_foot": "あなたの {n}局、当てはめた割合",
        "safe_aria": "{title}。安全牌が0種、1種、2種、3種のとき、手を崩さなかった割合の当てはめ：{rows}。",
        "safe_aria_row": "{who}は{a}、{b}、{c}、{d}",
        "safe_caption": "あなたの玉の間370半荘と、LuckyJの特上卓1,079半荘の自席。安全牌は、リーチ者全員が切ったか通した牌。"
                        "1シャンテンを保つ打牌にMikiriが95%超を与えた最初の巡目で、1局を1回と数えた。あなたの局数が5に"
                        "満たない種類の数は描いていない。",
        "ex_head": ("場面", "手牌と選択"),
        "date": "{m}月{d}日",
        "round": "{wind}{k}局",
        "round_honba": "{wind}{k}局{h}本場",
        "push_link": "{date} {round} {turn}巡目",
        "call_link": "{date} {round} {turn}巡目の前",
        "push_line": "あなたは安全な{you}を切って2シャンテンに戻した。Mikiriは{p}%で{mikiri}を切り、受け入れ{b}枚の"
                     "1シャンテンを保つ。",
        "pon_line": "{pai}が出て、あなたは見送った。Mikiriは{p}%でポンする。{pair}の対子を残したまま、手は{a}シャンテンから"
                    "{b}シャンテンになる。",
        "pass_line": "あなたは{pai}をポンした。Mikiriは{p}%で見送る。手はポンの前が{a}シャンテン、後が{b}シャンテン。",
        "away": {1: "1", 2: "2", 3: "3"},
        "join": "。",
    },
}


def pct(pair: list[int]) -> str:
    return f"{100 * pair[0] / pair[1]:.1f}%"


def follow(data: dict, lang: str) -> str:
    t = TEXT[lang]
    head = "".join(f"<th>{h}</th>" for h in t["follow_head"])
    rows = []
    for row in data["follow"]:
        cells = "".join(f'<td>{pct(row[who])}<span class="sure-n">{t["of"].format(k=f"{row[who][0]:,}", n=f"{row[who][1]:,}")}</span></td>'
                        for who in WHO)
        rows.append(f'<tr><td>{t["follow"][row["key"]]}</td>{cells}</tr>')
    body = "\n                  ".join(rows)
    return f'''<div class="guide-data-scroll">
              <table class="guide-data sure-follow-table">
                <thead>
                  <tr>{head}</tr>
                </thead>
                <tbody>
                  {body}
                </tbody>
              </table>
            </div>'''


def safe_label(t: dict, c: int) -> str:
    return t["safe_count_none"] if c == 0 else t["safe_count_one"] if c == 1 else t["safe_count"].format(c=c)


def safe(data: dict, lang: str) -> str:
    t = TEXT[lang]
    part = data["push"]["one_away"]
    lo, hi = part["range"]
    plot = be.Plot(lo, hi, 0, 100)
    svg = plot.frame(t, [0, 25, 50, 75, 100], lambda v: f"{int(v)}%")
    for who in ("luckyj", "you"):
        svg.append(plot.band(f"ed-{who}", part[who]["fit"]["grid"]))
    svg.append(f'<line class="timing-cross" x1="0" x2="0" y1="{M["t"]}" y2="{M["t"] + PH}" />')
    for who in ("luckyj", "you"):  # dots sized by the hands behind them
        svg += [f'<circle class="ed-dot ed-{who}" cx="{be.r2(plot.x(c))}" cy="{be.r2(plot.y(100 * k / n))}" r="{be.r2(1.6 + 4.2 * (n / 400) ** 0.5)}" />'
                for c, k, n in part[who]["points"]]
    for who in ("luckyj", "you"):
        svg.append(plot.line(f"ed-{who}", part[who]["fit"]["grid"]))
    n_you = {c: n for c, _, n in part["you"]["points"]}
    at = lambda who, c: f"{be.half_up(part[who]['fit']['at'][str(c)][0])}%"  # noqa: E731
    for c in range(lo, hi + 1):
        rows = [[f"ed-{who}", at(who, c), t["who"][who]] for who in WHO]
        payload = {"head": safe_label(t, c), "rows": rows, "foot": t["safe_foot"].format(n=n_you[c])}
        svg.append(plot.hit(c, payload, safe_label(t, c) + ": " + ", ".join(f"{r[2]} {r[1]}" for r in rows)))
    aria = t["safe_aria"].format(title=t["safe_title"], rows=t["join"].join(
        t["safe_aria_row"].format(who=t["who"][who], a=at(who, 0), b=at(who, 1), c=at(who, 2), d=at(who, 3)) for who in WHO))
    body = "\n                ".join(svg)
    chart = f'''<svg viewBox="0 0 {W} {H}" role="img" aria-label="{html.escape(aria, quote=True)}">
                {body}
              </svg>'''
    legend = "".join(f'<span class="timing-key ed-{who}">{t["who"][who]}</span>' for who in WHO) + f'<span class="timing-key band">{t["band"]}</span>'
    return be.figure("sure-safe", t["safe_title"], t["safe_sub"], legend, chart, t["safe_caption"])


def ordinal(n: int) -> str:
    if 10 <= n % 100 <= 20:
        return f"{n}th"
    return f"{n}{ {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def when(t: dict, lang: str, e: dict) -> tuple[str, str, str]:
    """The date, the round and the turn of an example, as this language writes them."""
    _, month, day = e["date"][:10].split("-")
    wind, rest = e["round"].split(" ")
    k, honba = (int(v) for v in rest.split("-"))
    if lang == "en":
        date = t["date"].format(d=int(day), mon=MONTHS[int(month) - 1])
    else:
        date = t["date"].format(m=int(month), d=int(day))
        wind = WINDS_JA[wind]
    rnd = (t["round_honba"] if honba else t["round"]).format(wind=wind, k=k, h=honba)
    return date, rnd, ordinal(e["turn"]) if lang == "en" else str(e["turn"])


def mark(tile: str) -> str:
    return f"[[{tile}]]"


def example_table(rows: list[str], t: dict) -> str:
    head = "".join(f"<th>{h}</th>" for h in t["ex_head"])
    body = "\n                  ".join(rows)
    return f'''<div class="guide-data-scroll">
              <table class="guide-data is-text early-walk-table sure-example-table">
                <thead>
                  <tr>{head}</tr>
                </thead>
                <tbody>
                  {body}
                </tbody>
              </table>
            </div>'''


def row(link: str, e: dict, line: str) -> str:
    return (f'<tr><td>{link}</td><td><span class="early-walk-hand">{be.tiles(e["hand"])}</span>'
            f'<span class="early-walk-line">{line}</span></td></tr>')


def push(data: dict, lang: str) -> str:
    t = TEXT[lang]
    rows = []
    for e in data["examples"]["push"]:
        date, rnd, turn = when(t, lang, e)
        href = f'replay.html?g={e["game"]}&amp;r={e["round"].replace(" ", "+")}&amp;t={e["turn"]}'
        link = f'<a href="{href}" data-you="{e["you"]}">{t["push_link"].format(date=date, round=rnd, turn=turn)}</a>'
        line = t["push_line"].format(you=mark(e["you"]), mikiri=mark(e["mikiri"]), p=be.r2(e["mikiri_pct"]), b=e["mikiri_tiles"])
        rows.append(row(link, e, line))
    return example_table(rows, t)


def calls(kind: str):
    def render(data: dict, lang: str) -> str:
        t = TEXT[lang]
        rows = []
        for e in data["examples"][kind]:
            date, rnd, turn = when(t, lang, e)
            href = f'replay.html?g={e["game"]}&amp;r={e["round"].replace(" ", "+")}&amp;e={e["event"]}'
            link = f'<a href="{href}">{t["call_link"].format(date=date, round=rnd, turn=turn)}</a>'
            if kind == "pon":
                line = t["pon_line"].format(pai=mark(e["pai"]), p=be.r2(e["pon_pct"]), a=t["away"][e["away"]],
                                            b=t["away"][e["away_after"]], pair=mark(e["value_pairs"][0]))
            else:
                line = t["pass_line"].format(pai=mark(e["pai"]), p=be.r2(e["pass_pct"]), a=t["away"][e["away"]],
                                             b=t["away"][e["away_after"]])
            rows.append(row(link, e, line))
        return example_table(rows, t)
    return render


RENDER = {"sure-follow": follow, "sure-safe": safe, "sure-push": push, "sure-pon": calls("pon"), "sure-pass": calls("pass")}


def render(part: str, lang: str, data: dict) -> str:
    return RENDER[part](data, lang)


def main() -> None:
    data = json.loads(DATA.read_text(encoding="utf-8"))
    for lang, path in PAGES.items():
        page = path.read_text(encoding="utf-8")
        new = page
        for part in PARTS:
            start, end = f"<!-- {part} -->", f"<!-- /{part} -->"
            a, b = new.index(start) + len(start), new.index(end)
            new = new[:a] + "\n            " + render(part, lang, data) + "\n            " + new[b:]
        name = path.relative_to(ROOT)
        if "--check" in sys.argv:
            if new != page:
                sys.exit(f"{name}'s chapter 59 figures do not match {DATA.relative_to(ROOT)}; run build_mikiri_sure.py")
            print(f"{name}: chapter 59 figures match")
            continue
        path.write_text(new, encoding="utf-8")
        print(f"wrote chapter 59's figures into {name}")


if __name__ == "__main__":
    main()
