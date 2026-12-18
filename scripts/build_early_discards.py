#!/usr/bin/env python3
"""Draw chapter 58's figures and tables from ``analysis/early-discards-2026-12-18.json``
(``scripts/mine_early_discards.py summary``).

Four pieces go into ``site/honver.html`` and, with Japanese labels, ``site/honver-ja.html``, each between its own
markers:

- ``early-choice``: when a loose outside tile and a loose inside tile are both in the hand and one of them goes, how
  often it is the outside one, over the count of outside tiles in the hand. One dot per count, sized by its
  decisions, under a fitted curve with its 95% band, for the player, LuckyJ and Mikiri.
- ``early-kinds``: the same fitted shares for each kind of outside tile, at three and at seven outside tiles.
- ``early-flags``: the low-rated discards of the two directions per 100 discards, over the same count, for the player
  and LuckyJ.
- ``early-walk``: one hand of the player's, turn by turn.

The charts are static SVG in the book's safe-tile timing style (app.js adds the crosshair and the tooltip from each
hit column's data-tip). ``--check`` exits non-zero when a page and the data disagree.
"""

from __future__ import annotations

import html
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "analysis" / "early-discards-2026-12-18.json"
PAGES = {"en": ROOT / "site" / "honver.html", "ja": ROOT / "site" / "honver-ja.html"}
PARTS = ("early-choice", "early-kinds", "early-flags", "early-walk")
WHO = ("you", "luckyj", "mikiri")
W, H = 470, 290
M = {"l": 44, "r": 16, "t": 14, "b": 50}
PW, PH = W - M["l"] - M["r"], H - M["t"] - M["b"]
KIND_AT = (3, 7)

TEXT = {
    "en": {
        "who": {"you": "You", "luckyj": "LuckyJ", "mikiri": "Mikiri, on your hands"},
        "who_short": {"you": "You", "luckyj": "LuckyJ", "mikiri": "Mikiri"},
        "band": "95% range of each fit",
        "axis": "Outside tiles in the hand",
        "pct": "{v}%",
        "count": "{c} outside tiles",
        "count_one": "1 outside tile",
        "choice_title": "Which loose tile goes: the outside one or the inside one",
        "choice_sub": "Turns 1 to 6, closed hand, quiet table. The hand holds a loose outside tile and a loose inside tile and "
                      "one of the two is thrown: how often it is the outside one. One dot per count of outside tiles, sized by "
                      "its decisions; the lines are fitted curves.",
        "choice_foot": "{n} of your decisions, fitted shares",
        "choice_aria": "{title}. Fitted share of times the outside tile goes, at 2, 4, 6 and 8 outside tiles: {rows}.",
        "aria_row": "{who} {a}, {b}, {c} and {d}",
        "choice_caption": "Your 370 Jade-room games and LuckyJ&#8217;s seat in 1,079 Tokujou games. An outside tile is an honor "
                          "or a terminal. A loose tile is a single honor, or a number with no neighbour beside it. Mikiri&#8217;s "
                          "line is its first choice on your hands. Counts with under 150 of your decisions are not drawn.",
        "table_summary": "The fitted shares in a table",
        "table_count": "Outside tiles",
        "kinds_head": "The loose outside tile",
        "kinds_at": "With {c} outside tiles",
        "kinds": {"guest": "Guest wind", "value": "Value honor", "terminal": "Terminal"},
        "flags_title": "Low-rated discards of the two kinds, by the hand",
        "flags_sub": "Per 100 discards of turns 1 to 6 with a closed hand and a quiet table. One dot per count of outside tiles; "
                     "the lines are fitted curves. Solid is you, dashed is LuckyJ.",
        "flags": {"threw_outside": "Threw an outside tile; Mikiri wanted an inside one gone",
                  "kept_outside": "Threw an inside tile; Mikiri wanted an outside one gone"},
        "flags_short": {"threw_outside": "outside tile thrown", "kept_outside": "outside tile kept"},
        "flags_lj": "LuckyJ, the same two kinds",
        "flags_row": "{who}, {kind}",
        "flags_foot": "{n} of your discards, fitted rates per 100",
        "flags_aria": "{title}. Fitted rates per 100 discards at 2, 5 and 8 outside tiles: {rows}.",
        "flags_aria_row": "{who}, {kind}: {a}, {b} and {c}",
        "flags_caption": "A discard is rated low when Mikiri gives it under 5%. A hand with no outside tile cannot go either "
                         "way, so the counts start at one.",
        "walk_head": ("Your turn", "The hand and the two discards"),
        "walk_line": "You threw {you}, leaving {a} advancing tiles. Mikiri throws {mikiri} at {p}%, leaving {b}.",
        "walk_turn": "{n}",
        "ordinals": {1: "1st", 2: "2nd", 3: "3rd"},
        "join": "; ",
    },
    "ja": {
        "who": {"you": "あなた", "luckyj": "LuckyJ", "mikiri": "Mikiri（あなたの手で）"},
        "who_short": {"you": "あなた", "luckyj": "LuckyJ", "mikiri": "Mikiri"},
        "band": "各当てはめの95%範囲",
        "axis": "手の中の端の牌の枚数",
        "pct": "{v}%",
        "count": "端の牌 {c}枚",
        "count_one": "端の牌 1枚",
        "choice_title": "浮き牌のどちらを切るか：端の牌か、中の牌か",
        "choice_sub": "1〜6巡目、門前、静かな卓。手に端の浮き牌と中の浮き牌が両方あり、そのどちらかを切った場面で、"
                      "端のほうを切った割合。点は端の牌の枚数ごとで、判断の数に合わせた大きさ。線は当てはめ曲線。",
        "choice_foot": "あなたの判断 {n}回、当てはめた割合",
        "choice_aria": "{title}。端の牌が2枚、4枚、6枚、8枚のとき、端のほうを切る割合の当てはめ：{rows}。",
        "aria_row": "{who}は{a}、{b}、{c}、{d}",
        "choice_caption": "あなたの玉の間370半荘と、LuckyJの特上卓1,079半荘の自席。端の牌は字牌と1・9牌。浮き牌は、1枚だけの"
                          "字牌か、隣の牌がない数牌。Mikiriの線は、あなたの手でのMikiriの第一候補。あなたの判断が150回に"
                          "満たない枚数は描いていない。",
        "table_summary": "当てはめた割合の表",
        "table_count": "端の牌の枚数",
        "kinds_head": "端の浮き牌",
        "kinds_at": "端の牌が{c}枚のとき",
        "kinds": {"guest": "客風", "value": "役牌", "terminal": "1・9牌"},
        "flags_title": "低評価の打牌の2つの型と、手の形",
        "flags_sub": "門前で静かな卓の1〜6巡目の打牌100回あたり。点は端の牌の枚数ごと、線は当てはめ曲線。実線があなた、"
                     "破線がLuckyJ。",
        "flags": {"threw_outside": "端の牌を切った。Mikiriは中の牌を切る",
                  "kept_outside": "中の牌を切った。Mikiriは端の牌を切る"},
        "flags_short": {"threw_outside": "端の牌を切った", "kept_outside": "端の牌を残した"},
        "flags_lj": "LuckyJの同じ2つの型",
        "flags_row": "{who}、{kind}",
        "flags_foot": "あなたの打牌 {n}回、100回あたりの当てはめ",
        "flags_aria": "{title}。端の牌が2枚、5枚、8枚のとき、打牌100回あたりの当てはめ：{rows}。",
        "flags_aria_row": "{who}、{kind}：{a}、{b}、{c}",
        "flags_caption": "低評価は、Mikiriの評価が5%未満の打牌。端の牌が1枚もない手はどちらの型にもならないので、枚数は1枚から"
                         "始まる。",
        "walk_head": ("巡目", "手牌と2つの打牌"),
        "walk_line": "あなたは{you}を切って受け入れ{a}枚。Mikiriは{p}%で{mikiri}を切って{b}枚。",
        "walk_turn": "{n}巡目",
        "ordinals": {},
        "join": "。",
    },
}


def r2(v: float) -> str:
    return f"{v:.1f}".rstrip("0").rstrip(".")


def half_up(v: float) -> int:
    return int(v + 0.5)


def dot_radius(n: int) -> float:
    return round(min(4.5, max(1.3, 0.9 + 0.07 * n ** 0.5)), 2)


def tip(payload: dict) -> str:
    return html.escape(json.dumps(payload, ensure_ascii=False), quote=True)


def count_label(t: dict, c: int) -> str:
    return t["count_one"] if c == 1 else t["count"].format(c=c)


class Plot:
    """One chart's frame: the counts along x, a share or a rate up y."""

    def __init__(self, lo: int, hi: int, y0: float, y1: float):
        self.lo, self.hi, self.y0, self.y1 = lo, hi, y0, y1

    def x(self, count: float) -> float:
        return M["l"] + 18 + (PW - 36) * (count - self.lo) / (self.hi - self.lo)

    def y(self, v: float) -> float:
        return M["t"] + PH * (1 - (min(max(v, self.y0), self.y1) - self.y0) / (self.y1 - self.y0))

    def frame(self, t: dict, ticks: list[float], tick_text) -> list[str]:
        svg = []
        for tick in ticks:
            y = self.y(tick)
            svg.append(f'<line class="timing-grid" x1="{M["l"]}" x2="{W - M["r"]}" y1="{r2(y)}" y2="{r2(y)}" />')
            svg.append(f'<text class="timing-tick" x="{M["l"] - 8}" y="{r2(y + 4)}">{tick_text(tick)}</text>')
        for c in range(self.lo, self.hi + 1):
            svg.append(f'<text class="timing-cat" x="{r2(self.x(c))}" y="{M["t"] + PH + 18}">{c}</text>')
        svg.append(f'<text class="timing-axis" x="{r2(M["l"] + PW / 2)}" y="{H - 8}">{t["axis"]}</text>')
        return svg

    def band(self, cls: str, grid: list[list[float]], scale: float = 1.0) -> str:
        upper = [f"{r2(self.x(g[0]))},{r2(self.y(g[3] * scale))}" for g in grid]
        lower = [f"{r2(self.x(g[0]))},{r2(self.y(g[2] * scale))}" for g in reversed(grid)]
        return f'<polygon class="ed-band {cls}" points="{" ".join(upper + lower)}" />'

    def line(self, cls: str, grid: list[list[float]]) -> str:
        points = " ".join(f"{r2(self.x(g[0]))},{r2(self.y(g[1]))}" for g in grid)
        return f'<polyline class="ed-fit {cls}" points="{points}" />'

    def dots(self, cls: str, points: list[list[int]]) -> list[str]:
        return [f'<circle class="ed-dot {cls}" cx="{r2(self.x(c))}" cy="{r2(self.y(100 * k / n))}" r="{dot_radius(n)}" />'
                for c, k, n in points if n]

    def hit(self, c: int, payload: dict, label: str) -> str:
        step = (PW - 36) / (self.hi - self.lo)
        return (f'<rect class="timing-hit" x="{r2(self.x(c) - step / 2)}" y="{M["t"]}" width="{r2(step)}" height="{PH + 24}" '
                f'tabindex="0" data-x="{r2(self.x(c))}" data-tip="{tip(payload)}" aria-label="{html.escape(label, quote=True)}" />')


def figure(part: str, title: str, sub: str, legend: str, svg: str, caption: str, extra: str = "") -> str:
    return (
        f'<figure class="timing-figure is-single early-figure" id="{part}-figure" aria-labelledby="{part}-caption">\n'
        '              <div class="timing-plate">\n'
        f'                <p class="timing-title">{title}</p>\n'
        f'                <p class="timing-sub">{sub}</p>\n'
        f'                <p class="timing-legend">{legend}</p>\n'
        '                <div class="timing-plot">\n'
        f"              {svg}\n"
        "                </div>\n"
        "              </div>\n"
        f'              <figcaption id="{part}-caption">{caption}</figcaption>\n'
        + (f"              {extra}\n" if extra else "")
        + "            </figure>"
    )


def choice(data: dict, lang: str) -> str:
    t = TEXT[lang]
    curves = data["by_count"]["any"]
    lo, hi = curves["range"]
    plot = Plot(lo, hi, 50, 90)
    svg = plot.frame(t, [50, 60, 70, 80, 90], lambda v: f"{int(v)}%")
    for who in ("mikiri", "luckyj", "you"):
        svg.append(plot.band(f"ed-{who}", curves[who]["grid"]))
    svg.append(f'<line class="timing-cross" x1="0" x2="0" y1="{M["t"]}" y2="{M["t"] + PH}" />')
    for who in ("mikiri", "luckyj", "you"):
        svg += plot.dots(f"ed-{who}", curves[who]["points"])
    for who in ("mikiri", "luckyj", "you"):
        svg.append(plot.line(f"ed-{who}", curves[who]["grid"]))
    n_you = {c: n for c, _, n in curves["you"]["points"]}
    for c in range(lo, hi + 1):
        rows = [[f"ed-{who}", t["pct"].format(v=r2(round(curves[who]["at"][str(c)][0], 1))), t["who_short"][who]] for who in WHO]
        payload = {"head": count_label(t, c), "rows": rows, "foot": t["choice_foot"].format(n=f"{n_you[c]:,}")}
        svg.append(plot.hit(c, payload, count_label(t, c) + ": " + ", ".join(f"{r[2]} {r[1]}" for r in rows)))
    at = lambda who, c: f"{half_up(curves[who]['at'][str(c)][0])}%"
    aria = t["choice_aria"].format(title=t["choice_title"], rows=t["join"].join(
        t["aria_row"].format(who=t["who_short"][who], a=at(who, 2), b=at(who, 4), c=at(who, 6), d=at(who, 8)) for who in WHO))
    body = "\n                ".join(svg)
    chart = f'''<svg viewBox="0 0 {W} {H}" role="img" aria-label="{html.escape(aria, quote=True)}">
                {body}
              </svg>'''
    head = "".join(f'<th scope="col">{t["who_short"][who]}</th>' for who in WHO)
    rows = "\n                  ".join(
        f'<tr><th scope="row">{c}</th>' + "".join(f'<td>{t["pct"].format(v=r2(round(curves[who]["at"][str(c)][0], 1)))}</td>' for who in WHO) + "</tr>"
        for c in range(lo, hi + 1))
    table = f'''<details class="timing-table">
                <summary>{t["table_summary"]}</summary>
                <div class="timing-table-scroll">
                  <table>
                    <thead><tr><th scope="col">{t["table_count"]}</th>{head}</tr></thead>
                    <tbody>
                  {rows}
                    </tbody>
                  </table>
                </div>
              </details>'''
    legend = "".join(f'<span class="timing-key ed-{who}">{t["who"][who]}</span>' for who in WHO) + f'<span class="timing-key band">{t["band"]}</span>'
    return figure("early-choice", t["choice_title"], t["choice_sub"], legend, chart, t["choice_caption"], table)


def kinds(data: dict, lang: str) -> str:
    t = TEXT[lang]
    top = "".join(f'<th colspan="3">{t["kinds_at"].format(c=c)}</th>' for c in KIND_AT)
    sub = "".join(f"<th>{t['who_short'][who]}</th>" for _ in KIND_AT for who in WHO)
    rows = []
    for kind in ("guest", "value", "terminal"):
        gap = lambda who, c: ' class="gap"' if who == "you" and c == KIND_AT[-1] else ""
        cells = "".join(f'<td{gap(who, c)}>{half_up(data["by_count"][kind][who]["at"][str(c)][0])}%</td>'
                        for c in KIND_AT for who in WHO)
        rows.append(f"<tr><td>{t['kinds'][kind]}</td>{cells}</tr>")
    body = "\n                  ".join(rows)
    return f'''<div class="guide-data-scroll">
              <table class="guide-data early-kinds-table">
                <thead>
                  <tr><th rowspan="2">{t["kinds_head"]}</th>{top}</tr>
                  <tr>{sub}</tr>
                </thead>
                <tbody>
                  {body}
                </tbody>
              </table>
            </div>'''


def flags(data: dict, lang: str) -> str:
    t = TEXT[lang]
    curves = data["low_by_count"]
    lo, hi = curves["threw_outside"]["range"]
    plot = Plot(lo, hi, 0, 8)
    svg = plot.frame(t, [0, 2, 4, 6, 8], lambda v: str(int(v)))
    order = [(d, who) for who in ("luckyj", "you") for d in ("kept_outside", "threw_outside")]
    cls = lambda d, who: f"ed-{d.split('_')[0]}" + (" is-lj" if who == "luckyj" else "")
    for d, who in order:
        svg.append(plot.band(cls(d, who), curves[d][who]["grid"]))
    svg.append(f'<line class="timing-cross" x1="0" x2="0" y1="{M["t"]}" y2="{M["t"] + PH}" />')
    for d, who in order:
        svg += plot.dots(cls(d, who), curves[d][who]["points"])
    for d, who in order:
        svg.append(plot.line(cls(d, who), curves[d][who]["grid"]))
    n_you = {c: n for c, _, n in curves["threw_outside"]["you"]["points"]}
    series = [(d, who) for d in ("threw_outside", "kept_outside") for who in ("you", "luckyj")]
    name = lambda d, who: t["flags_row"].format(who=t["who_short"][who], kind=t["flags_short"][d])
    for c in range(lo, hi + 1):
        rows = [[cls(d, who), r2(round(curves[d][who]["at"][str(c)][0], 1)), name(d, who)] for d, who in series]
        payload = {"head": count_label(t, c), "rows": rows, "foot": t["flags_foot"].format(n=f"{n_you[c]:,}")}
        svg.append(plot.hit(c, payload, count_label(t, c) + ": " + ", ".join(f"{r[2]} {r[1]}" for r in rows)))
    at = lambda d, who, c: r2(round(curves[d][who]["at"][str(c)][0], 1))
    aria = t["flags_aria"].format(title=t["flags_title"], rows=t["join"].join(
        t["flags_aria_row"].format(who=t["who_short"][who], kind=t["flags_short"][d], a=at(d, who, 2), b=at(d, who, 5), c=at(d, who, 8))
        for d, who in series))
    body = "\n                ".join(svg)
    chart = f'''<svg viewBox="0 0 {W} {H}" role="img" aria-label="{html.escape(aria, quote=True)}">
                {body}
              </svg>'''
    legend = ("".join(f'<span class="timing-key ed-{d.split("_")[0]}">{t["flags"][d]}</span>' for d in ("threw_outside", "kept_outside"))
              + f'<span class="timing-key ed-dash">{t["flags_lj"]}</span><span class="timing-key band">{t["band"]}</span>')
    return figure("early-flags", t["flags_title"], t["flags_sub"], legend, chart, t["flags_caption"])


def tiles(hand: list[str]) -> str:
    """The hand as tile marks, a space between suits."""
    suit = lambda tile: tile[1] if tile[0].isdigit() else "z"
    out, last = [], None
    for tile in hand:
        if last is not None and suit(tile) != last:
            out.append(" ")
        out.append(f"[[{tile}]]")
        last = suit(tile)
    return "".join(out)


def turn_text(t: dict, n: int) -> str:
    return t["walk_turn"].format(n=t["ordinals"].get(n, f"{n}th") if t["ordinals"] else n)


def replay_href(e: dict) -> str:
    return f'replay.html?g={e["game"]}&amp;r={e["round"].replace(" ", "+")}&amp;t={e["turn"]}'


def walk(data: dict, lang: str) -> str:
    t = TEXT[lang]
    head = "".join(f"<th>{h}</th>" for h in t["walk_head"])
    rows = []
    for e in data["examples"]["clean"]:
        link = f'<a href="{replay_href(e)}" data-you="{e["you"]}">{turn_text(t, e["turn"])}</a>'
        line = t["walk_line"].format(you=f'[[{e["you"]}]]', mikiri=f'[[{e["mikiri"]}]]', a=e["you_tiles"], b=e["mikiri_tiles"],
                                     p=r2(e["mikiri_pct"]))
        rows.append(f'<tr><td>{link}</td><td><span class="early-walk-hand">{tiles(e["hand"])}</span>'
                    f'<span class="early-walk-line">{line}</span></td></tr>')
    body = "\n                  ".join(rows)
    return f'''<div class="guide-data-scroll">
              <table class="guide-data is-text early-walk-table">
                <thead>
                  <tr>{head}</tr>
                </thead>
                <tbody>
                  {body}
                </tbody>
              </table>
            </div>'''


RENDER = {"early-choice": choice, "early-kinds": kinds, "early-flags": flags, "early-walk": walk}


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
                sys.exit(f"{name}'s chapter 58 figures do not match {DATA.relative_to(ROOT)}; run build_early_discards.py")
            print(f"{name}: chapter 58 figures match")
            continue
        path.write_text(new, encoding="utf-8")
        print(f"wrote chapter 58's figures into {name}")


if __name__ == "__main__":
    main()
