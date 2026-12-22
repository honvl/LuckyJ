#!/usr/bin/env python3
"""Draw chapter 58's figures, tables and example hands from ``analysis/early-discards-2026-12-22.json``
(``scripts/mine_early_discards.py summary``).

Each piece goes into ``site/honver.html`` and, with Japanese labels, ``site/honver-ja.html``, between its own markers.
Every share is how often the loose inside tile goes when it and a loose outside tile are held and one of them is
thrown, for the player, LuckyJ and Mikiri (its first choice on the player's hands):

- ``early-dealt``: over the count of outside tiles at the first discard, with fitted curves;
- ``early-left``: by the count still left in the hand on turns 2 to 4;
- ``early-turns``: before a guest wind, by turn, in ordinary hands dealt six or more, with fitted curves;
- ``early-kinds``: before a loose terminal and before a guest wind, by turn and by the deal;
- ``early-first``: before a guest wind on the first discard, by the hand's plan;
- ``early-value``: before a lone value honor once the guest winds are gone;
- the walks (``WALKS``): the player's own hands, turn by turn, each turn a replay link.

The charts are static SVG in the book's safe-tile timing style (app.js adds the crosshair and the tooltip from each
hit column's data-tip). ``--check`` exits non-zero when a page and the data disagree.
"""

from __future__ import annotations

import html
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "analysis" / "early-discards-2026-12-22.json"
PAGES = {"en": ROOT / "site" / "honver.html", "ja": ROOT / "site" / "honver-ja.html"}
WALKS = {"early-still-full": ("still_full",), "early-down-to-five": ("down_to_five",), "early-drawn": ("drawn",), "early-honors": ("honors",),
         "early-pair": ("pair_after", "pair_first", "pair_seat"), "early-flush": ("flush",), "early-clean": ("clean",)}
PARTS = ("early-dealt", "early-left", "early-turns", "early-still-full", "early-down-to-five", "early-drawn", "early-kinds", "early-honors",
         "early-first", "early-pair", "early-value", "early-flush", "early-clean")
WHO = ("you", "luckyj", "mikiri")
W, H = 470, 290
M = {"l": 44, "r": 16, "t": 14, "b": 50}
PW, PH = W - M["l"] - M["r"], H - M["t"] - M["b"]

# why each turn is in the chapter: (English, Japanese)
NOTES = {
    ("still_full", 1): ("Dealt eight. A guest wind goes first. The [[N]] is a guest wind too, but it is the dora.",
                        "配牌で8枚。まず客風を切る。[[N]]も客風だが、ドラである。"),
    ("still_full", 2): ("Another [[9s]] comes and there are eight again. The loose [[4m]] goes before the loose [[1m]].",
                        "[[9s]]がもう1枚来て、また8枚である。浮いた[[1m]]より先に、浮いた[[4m]]を切る。"),
    ("still_full", 3): ("Seven left. The [[4m]] and the lone [[C]] are close to even.", "残り7枚。[[4m]]と孤立した[[C]]はほぼ互角である。"),
    ("still_full", 4): ("Still seven. Here even the [[S]] just drawn can wait: both discards leave {a} advancing tiles.",
                        "まだ7枚ある。ここでは引いたばかりの[[S]]も待てる。どちらを切っても受け入れは{a}枚である。"),
    ("down_to_five", 1): ("Dealt six. The guest wind goes.", "配牌で6枚。客風を切る。"),
    ("down_to_five", 2): ("Five left. The loose [[1p]] goes before the loose [[7p]].", "残り5枚。浮いた[[7p]]より先に、浮いた[[1p]]を切る。"),
    ("down_to_five", 3): ("[[9s]] is drawn and thrown.", "[[9s]]を引いて、そのまま切る。"),
    ("down_to_five", 4): ("[[S]] is drawn and thrown. The [[7p]] is still there.", "[[S]]を引いて、そのまま切る。[[7p]]はまだ残っている。"),
    ("drawn", 2): ("The guest wind from the deal goes. The [[7m]] is loose and stays.", "配牌からの客風を切る。[[7m]]は浮いているが残す。"),
    ("drawn", 3): ("[[W]] is drawn and thrown.", "[[W]]を引いて、そのまま切る。"),
    ("drawn", 4): ("[[S]] is drawn and thrown. The [[7m]] is still there at the fourth discard.",
                   "[[S]]を引いて、そのまま切る。4打目でも[[7m]]は残っている。"),
    ("pair_after", 1): ("The guest wind goes first, with the [[2s]] close behind.", "客風が先で、[[2s]]が僅差で続く。"),
    ("pair_after", 2): ("The guest wind is gone. The loose [[2s]] goes and the lone [[P]] stays beside the red pair.",
                        "客風はなくなった。浮いた[[2s]]を切り、[[P]]は中の対子の横に残す。"),
    ("pair_after", 3): ("The other loose inside tile goes.", "もう1枚の中の浮き牌を切る。"),
    ("pair_first", 1): ("A green pair and ten of the 14 tiles in one suit and the honors. Here the inside tile goes on the first discard, before the [[N]].",
                        "發の対子があり、14枚のうち10枚が1色と字牌である。この手では最初の打牌で中の牌を切り、[[N]]を残す。"),
    ("pair_seat", 1): ("A green pair and no guest wind. The [[W]] is your seat wind, so it stays and the [[2p]] goes.",
                       "發の対子があり、客風はない。[[W]]は自風なので残し、[[2p]]を切る。"),
    ("flush", 1): ("Eleven of the 14 tiles are characters and honors. The bamboo goes from the first discard, before the [[W]].",
                   "14枚のうち11枚が萬子と字牌である。最初の打牌から索子を切り、[[W]]は残す。"),
    ("flush", 2): ("The second bamboo tile goes.", "索子の2枚目を切る。"),
    ("flush", 3): ("After the pon of [[N]], the last one goes.", "[[N]]をポンした後、最後の索子を切る。"),
    ("flush", 4): ("The bamboo is gone, and only now the [[W]] goes.", "索子がなくなり、ここで初めて[[W]]を切る。"),
    ("honors", 1): ("The guest wind goes first. The loose [[2s]] and [[6s]] stay.", "客風が先である。浮いた[[2s]]と[[6s]]は残す。"),
    ("honors", 2): ("A second [[N]] is drawn and thrown.", "2枚目の[[N]]を引いて、そのまま切る。"),
    ("honors", 3): ("No loose guest wind left, three lone value honors and no honor pair. One of them goes.",
                    "浮いた客風はもうない。孤立した役牌が3枚あり、対子はない。そのうち1枚を切る。"),
    ("honors", 4): ("The next lone value honor goes.", "次の孤立した役牌を切る。"),
    ("honors", 5): ("The value honor left is the [[F]], the dora. Now the loose [[2s]] goes.",
                    "残った役牌はドラの[[F]]である。ここで浮いた[[2s]]を切る。"),
    ("clean", 4): ("The [[1p]] leaves {b} advancing tiles and the red five {a}.", "受け入れは[[1p]]を切れば{b}枚、赤5を切ると{a}枚である。"),
    ("clean", 5): ("The [[1p]] leaves {b} and the [[3m]] {a}.", "[[1p]]なら{b}枚、[[3m]]では{a}枚である。"),
    ("clean", 6): ("The [[1p]] leaves {b} and the [[3s]] {a}.", "[[1p]]なら{b}枚、[[3s]]では{a}枚である。"),
}

TEXT = {
    "en": {
        "who": {"you": "You", "luckyj": "LuckyJ", "mikiri": "Mikiri, on your hands"},
        "who_short": {"you": "You", "luckyj": "LuckyJ", "mikiri": "Mikiri"},
        "band": "95% range of each fit",
        "foot": "{n} of your decisions, fitted shares",
        "table_summary": "The fitted shares in a table",
        "join": "; ",
        "dealt": {
            "axis": "Outside tiles at the first discard",
            "tick": "Dealt {c}",
            "title": "How often the loose inside tile goes, by the deal",
            "sub": "Each hand is sorted once, by the honors and terminals among its 14 tiles at the first discard. Turns 1 to 6, closed, "
                   "quiet table: the hand holds a loose outside tile and a loose inside tile and one of the two is thrown. One dot per "
                   "count, sized by its decisions; the lines are fitted curves.",
            "aria": "{title}. Fitted shares for hands dealt {lo} to {hi} outside tiles: {rows}.",
            "caption": "Your 370 Jade-room games and LuckyJ&#8217;s seat in 1,079 Tokujou games. Mikiri&#8217;s line is its first choice "
                       "on your hands. Counts with under 150 of your decisions are not drawn.",
        },
        "turns": {
            "axis": "Your turn",
            "tick": "Turn {c}",
            "title": "Dealt six or more: when the loose inside tile goes before a guest wind",
            "sub": "Ordinary hands dealt six or more outside tiles, followed from the first discard. The hand holds a loose guest wind and a "
                   "loose inside tile and one of the two is thrown: how often it is the inside one. One dot per turn, sized by its "
                   "decisions; the lines are fitted curves.",
            "aria": "{title}. Fitted shares for turns {lo} to {hi}: {rows}.",
            "caption": "The same games. A hand keeps its place in the figure while its honors leave. Half-flush hands are left out.",
        },
        "walk_head": ("Your turn", "The hand and the discard"),
        "left": "{n} left",
        "same": "You threw {you}, and so does Mikiri ({p}%).",
        "differ": "You threw {you}, which Mikiri gives {q}%. Mikiri throws {mikiri} at {p}%.",
        "titles": {"pair_after": "The wind first, then the inside tile: East 1, 2 November at 17:16, dealt seven",
                   "pair_first": "The inside tile from the first discard: East 4, 25 October at 20:08, dealt five",
                   "pair_seat": "No guest wind to throw: South 2, 18 November at 19:40, dealt six"},
        "ordinals": {1: "1st", 2: "2nd", 3: "3rd"},
        "walk_turn": "{n}",
        "of": "of {n}",
        "turn": "Turn {n}",
        "left_head": "Honors and terminals still in the hand",
        "left_groups": {"four": "Four or fewer left", "five": "Five left", "six": "Six or more left"},
        "kinds_head": "The inside tile goes before",
        "kinds_groups": {("six", "terminal"): "A loose terminal, dealt six or more", ("five", "guest"): "A guest wind, dealt five or fewer",
                         ("five", "terminal"): "A loose terminal, dealt five or fewer"},
        "first_head": "On the first discard, before a guest wind",
        "first": {"no_pair": "Ordinary hand, no pair of value honors", "pair": "Ordinary hand with a pair of value honors",
                  "flush": "Half-flush hand: 11 or more tiles in one suit and the honors"},
        "value_head": "The inside tile goes before a lone value honor",
        "value_groups": {"no_pair": "No honor pair, dealt six or more", "pair_six": "Beside an honor pair, dealt six or more",
                         "pair_five": "Beside an honor pair, dealt five or fewer"},
        "lone": {"1": "One lone value honor", "2": "Two", "3": "Three"},
    },
    "ja": {
        "who": {"you": "あなた", "luckyj": "LuckyJ", "mikiri": "Mikiri（あなたの手で）"},
        "who_short": {"you": "あなた", "luckyj": "LuckyJ", "mikiri": "Mikiri"},
        "band": "各当てはめの95%範囲",
        "foot": "あなたの判断 {n}回、当てはめた割合",
        "table_summary": "当てはめた割合の表",
        "join": "。",
        "dealt": {
            "axis": "最初の打牌のときの端の牌の枚数",
            "tick": "配牌で{c}枚",
            "title": "中の浮き牌を切る割合と、配牌の端の牌の枚数",
            "sub": "手は一度だけ、最初の打牌のときの14枚にある字牌と1・9牌の枚数で分ける。1〜6巡目、門前、静かな卓。手に端の浮き牌と"
                   "中の浮き牌が両方あり、そのどちらかを切った場面。点は枚数ごとで、判断の数に合わせた大きさ。線は当てはめ曲線。",
            "aria": "{title}。配牌で端の牌が{lo}枚から{hi}枚のときの当てはめ：{rows}。",
            "caption": "あなたの玉の間370半荘と、LuckyJの特上卓1,079半荘の自席。Mikiriの線は、あなたの手でのMikiriの第一候補。"
                       "あなたの判断が150回に満たない枚数は描いていない。",
        },
        "turns": {
            "axis": "巡目",
            "tick": "{c}巡目",
            "title": "配牌で6枚以上：中の浮き牌を客風より先に切るのはいつか",
            "sub": "配牌で端の牌が6枚以上ある普通の手を、最初の打牌から追う。手に浮いた客風と中の浮き牌が両方あり、そのどちらかを"
                   "切った場面で、中の牌のほうを切った割合。点は巡目ごとで、判断の数に合わせた大きさ。線は当てはめ曲線。",
            "aria": "{title}。{lo}巡目から{hi}巡目までの当てはめ：{rows}。",
            "caption": "同じ対局。字牌が減っても、手は図の中の同じ組に残る。染め手の形の手は除いた。",
        },
        "walk_head": ("巡目", "手牌と打牌"),
        "left": "残り{n}枚",
        "same": "あなたは{you}を切り、Mikiriも同じ（{p}%）。",
        "differ": "あなたは{you}を切った。Mikiriの評価は{q}%で、Mikiriは{p}%で{mikiri}を切る。",
        "titles": {"pair_after": "客風が先、次に中の牌：11月2日17:16、東1局、配牌で7枚",
                   "pair_first": "最初の打牌から中の牌：10月25日20:08、東4局、配牌で5枚",
                   "pair_seat": "切る客風がない手：11月18日19:40、南2局、配牌で6枚"},
        "ordinals": {},
        "walk_turn": "{n}巡目",
        "of": "{n}回",
        "turn": "{n}巡目",
        "left_head": "手に残っている字牌と1・9牌",
        "left_groups": {"four": "残り4枚以下", "five": "残り5枚", "six": "残り6枚以上"},
        "kinds_head": "中の牌を先に切る相手",
        "kinds_groups": {("six", "terminal"): "1・9牌の浮き牌、配牌で6枚以上", ("five", "guest"): "客風、配牌で5枚以下",
                         ("five", "terminal"): "1・9牌の浮き牌、配牌で5枚以下"},
        "first_head": "最初の打牌、客風より先",
        "first": {"no_pair": "普通の手、役牌の対子なし", "pair": "普通の手、役牌の対子あり",
                  "flush": "染め手の形：1色と字牌で11枚以上"},
        "value_head": "孤立した役牌より先に中の牌を切る",
        "value_groups": {"no_pair": "役牌の対子なし、配牌で6枚以上", "pair_six": "役牌の対子あり、配牌で6枚以上",
                         "pair_five": "役牌の対子あり、配牌で5枚以下"},
        "lone": {"1": "孤立した役牌が1枚", "2": "2枚", "3": "3枚"},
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


def pct(v: float) -> str:
    return f"{half_up(v)}%"


def curves_figure(part: str, key: str, curves: dict, span: dict, y1: int, lang: str) -> str:
    """The three fitted lines over a whole-number x; ``span`` is each series' first and last x."""
    t, own = TEXT[lang], TEXT[lang][key]
    lo, hi = min(a for a, _ in span.values()), max(b for _, b in span.values())
    plot = Plot(lo, hi, 0, y1)
    svg = plot.frame(own, list(range(0, y1 + 1, 20)), lambda v: f"{int(v)}%")
    back = tuple(reversed(WHO))
    svg += [plot.band(f"ed-{who}", curves[who]["grid"]) for who in back]
    svg.append(f'<line class="timing-cross" x1="0" x2="0" y1="{M["t"]}" y2="{M["t"] + PH}" />')
    for who in back:
        svg += plot.dots(f"ed-{who}", curves[who]["points"])
    svg += [plot.line(f"ed-{who}", curves[who]["grid"]) for who in back]
    share = lambda who, c: r2(round(curves[who]["at"][str(c)][0], 1)) + "%"
    has = lambda who, c: span[who][0] <= c <= span[who][1]
    n_you = {c: n for c, _, n in curves["you"]["points"]}
    for c in range(lo, hi + 1):
        rows = [[f"ed-{who}", share(who, c), t["who_short"][who]] for who in WHO if has(who, c)]
        payload = {"head": own["tick"].format(c=c), "rows": rows, "foot": t["foot"].format(n=f"{n_you[c]:,}")}
        svg.append(plot.hit(c, payload, own["tick"].format(c=c) + ": " + ", ".join(f"{r[2]} {r[1]}" for r in rows)))
    aria = own["aria"].format(title=own["title"], lo=lo, hi=hi, rows=t["join"].join(
        t["who_short"][who] + " " + ", ".join(pct(curves[who]["at"][str(c)][0]) for c in range(lo, hi + 1) if has(who, c)) for who in WHO))
    body = "\n                ".join(svg)
    chart = f'''<svg viewBox="0 0 {W} {H}" role="img" aria-label="{html.escape(aria, quote=True)}">
                {body}
              </svg>'''
    head = "".join(f'<th scope="col">{t["who_short"][who]}</th>' for who in WHO)
    rows = "\n                  ".join(
        f'<tr><th scope="row">{c}</th>' + "".join(f'<td>{share(who, c) if has(who, c) else ""}</td>' for who in WHO) + "</tr>"
        for c in range(lo, hi + 1))
    table = f'''<details class="timing-table">
                <summary>{t["table_summary"]}</summary>
                <div class="timing-table-scroll">
                  <table>
                    <thead><tr><th scope="col">{own["axis"]}</th>{head}</tr></thead>
                    <tbody>
                  {rows}
                    </tbody>
                  </table>
                </div>
              </details>'''
    legend = "".join(f'<span class="timing-key ed-{who}">{t["who"][who]}</span>' for who in WHO) + f'<span class="timing-key band">{t["band"]}</span>'
    return figure(part, own["title"], own["sub"], legend, chart, own["caption"], table)


def share_table(head: str, groups: list[tuple[str | None, list[tuple[str, dict]]]], lang: str) -> str:
    """Shares with the number of decisions under each, in groups of rows under a heading."""
    t = TEXT[lang]
    cells = lambda c: "".join(f'<td>{pct(c[who])}<span class="order-n">{t["of"].format(n=f"{c[who + '_n']:,}")}</span></td>' for who in WHO)
    rows = []
    for title, lines in groups:
        if title:
            rows.append(f'<tr class="order-hand"><th colspan="4">{title}</th></tr>')
        rows += [f"<tr><td>{name}</td>{cells(c)}</tr>" for name, c in lines]
    body = "\n                  ".join(rows)
    top = "".join(f"<th>{t['who_short'][who]}</th>" for who in WHO)
    return f'''<div class="guide-data-scroll">
              <table class="guide-data order-table">
                <thead>
                  <tr><th>{head}</th>{top}</tr>
                </thead>
                <tbody>
                  {body}
                </tbody>
              </table>
            </div>'''


def walk(part: str, data: dict, lang: str) -> str:
    t = TEXT[lang]
    head = "".join(f"<th>{h}</th>" for h in t["walk_head"])
    rows = []
    for name in WALKS[part]:
        if len(WALKS[part]) > 1:
            rows.append(f'<tr class="order-hand"><th colspan="2">{t["titles"][name]}</th></tr>')
        for e in data["examples"][name]:
            link = f'<a href="{replay_href(e)}" data-you="{e["you"]}">{turn_text(t, e["turn"])}</a>'
            left = f'<span class="order-n">{t["left"].format(n=e["outside"])}</span>'
            line = t["same" if e["same"] else "differ"].format(you=f'[[{e["you"]}]]', mikiri=f'[[{e["mikiri"]}]]',
                                                               p=r2(e["mikiri_pct"]), q=r2(e["you_pct"]))
            note = NOTES[(name, e["turn"])][0 if lang == "en" else 1].replace("{a}", str(e["you_tiles"])).replace("{b}", str(e["mikiri_tiles"]))
            rows.append(f'<tr><td>{link}{left}</td><td><span class="early-walk-hand">{tiles(e["hand"])}</span>'
                        f'<span class="early-walk-line">{line}{" " if lang == "en" else ""}{note}</span></td></tr>')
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


def render(part: str, lang: str, data: dict) -> str:
    t = TEXT[lang]
    turn = lambda n: t["turn"].format(n=n)
    if part in WALKS:
        return walk(part, data, lang)
    if part == "early-dealt":
        curves = data["by_dealt"]
        return curves_figure(part, "dealt", curves, {who: curves["range"] for who in WHO}, 60, lang)
    if part == "early-turns":
        curves = data["wind_curve"]
        return curves_figure(part, "turns", curves, {who: (1, curves[who]["last"]) for who in WHO}, 80, lang)
    if part == "early-left":
        return share_table(t["left_head"], [(name, [(turn(n), c) for n, c in data["by_left"][k].items()]) for k, name in t["left_groups"].items()], lang)
    if part == "early-kinds":
        return share_table(t["kinds_head"], [(name, [(turn(n), data["by_turn"][deal][kind][str(n)]) for n in range(1, 5)])
                                             for (deal, kind), name in t["kinds_groups"].items()], lang)
    if part == "early-first":
        return share_table(t["first_head"], [(None, [(name, data["wind_on_turn_1"][k]) for k, name in t["first"].items()])], lang)
    return share_table(t["value_head"], [(name, [(t["lone"][n], c) for n, c in data["value_no_wind"][k].items()])
                                         for k, name in t["value_groups"].items()], lang)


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
                sys.exit(f"{name}'s chapter 58 pieces do not match {DATA.relative_to(ROOT)}; run build_early_discards.py")
            print(f"{name}: chapter 58 matches")
            continue
        path.write_text(new, encoding="utf-8")
        print(f"wrote chapter 58's pieces into {name}")


if __name__ == "__main__":
    main()
