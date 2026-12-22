#!/usr/bin/env python3
"""Draw chapter 60's figure, tables and example hands from ``analysis/outside-order-2026-12-22.json``
(``scripts/mine_outside_order.py``).

Each piece goes into ``site/honver.html`` and, with Japanese labels, ``site/honver-ja.html``, between its own markers:

- ``order-ordinary``, ``order-drawn``, ``order-pair``, ``order-flush``, ``order-honors``: the player's own hands,
  turn by turn, each turn a replay link with what went, what Mikiri throws and why the turn is in the chapter.
- ``order-turns``: by turn, how often the loose inside tile goes before a guest wind.
- ``order-held``: the same share for a guest wind just drawn and for one held since an earlier turn.
- ``order-first``: the same share on the first discard, by the hand's plan.
- ``order-value``: once the winds are gone, the loose inside tile against a lone value honor.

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

DATA = ROOT / "analysis" / "outside-order-2026-12-22.json"
PAGES = be.PAGES
WALKS = {"order-ordinary": ("ordinary",), "order-drawn": ("drawn",), "order-pair": ("pair_after", "pair_first", "pair_seat"),
         "order-flush": ("flush",), "order-honors": ("honors",)}
PARTS = ("order-ordinary", "order-turns", "order-drawn", "order-held", "order-pair", "order-flush", "order-first",
         "order-honors", "order-value")
WHO = be.WHO

# why each turn is in the chapter: (English, Japanese)
NOTES = {
    ("ordinary", 1): ("Two guest winds, [[W]] and [[N]]. One of them goes first. The loose [[2p]] is not a candidate yet.",
                      "客風が[[W]]と[[N]]の2枚。まずどちらかを切る。浮いた[[2p]]はまだ候補に入らない。"),
    ("ordinary", 2): ("[[E]] arrives, a guest wind in a South round, and goes straight back.",
                      "南場の客風[[E]]を引き、そのまま切る。"),
    ("ordinary", 3): ("The loose terminal goes next.", "次は1・9牌の浮き牌を切る。"),
    ("ordinary", 4): ("The [[W]] has been in the hand since the deal. This is the turn to leave it there and throw the loose [[2p]].",
                      "[[W]]は配牌からある。ここはそれを残し、浮いた[[2p]]を切る巡目である。"),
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
    ("honors", 3): ("No loose guest wind left, three lone value honors and none paired. One of them goes.",
                    "浮いた客風はもうない。孤立した役牌が3枚あり、対子はない。そのうち1枚を切る。"),
    ("honors", 4): ("The next lone value honor goes.", "次の孤立した役牌を切る。"),
    ("honors", 5): ("One value honor is left, the [[F]], which is also the dora. Now the loose [[2s]] goes.",
                    "残る役牌はドラでもある[[F]]の1枚。ここで浮いた[[2s]]を切る。"),
}

TEXT = {
    "en": {
        "axis": "Your turn",
        "turn": "Turn {n}",
        "title": "When the loose inside tile goes before a guest wind",
        "sub": "Ordinary hands with five or more outside tiles, three or more away, closed, quiet table. The hand holds a loose "
               "guest wind and a loose inside tile and one of the two is thrown: how often it is the inside one. One dot per "
               "turn, sized by its decisions; the lines are fitted curves.",
        "foot": "{n} of your decisions, fitted shares",
        "aria": "{title}. Fitted shares by turn: {rows}.",
        "caption": "Your 370 Jade-room games and LuckyJ&#8217;s seat in 1,079 Tokujou games. Mikiri&#8217;s line is its first "
                   "choice on your hands. A line stops where fewer than 50 decisions are left. Half-flush hands are left out.",
        "table_summary": "The fitted shares in a table",
        "walk_head": ("Your turn", "The hand and the discard"),
        "same": "You threw {you}, and so does Mikiri ({p}%).",
        "differ": "You threw {you}, which Mikiri gives {q}%. Mikiri throws {mikiri} at {p}%.",
        "titles": {"pair_after": "The wind first, then the inside tile: East 1, 2 November at 17:16", "pair_first": "The inside tile from the first discard: East 4, 25 October at 20:08",
                   "pair_seat": "No guest wind to throw: South 2, 18 November at 19:40"},
        "held_head": "One guest wind in the hand",
        "held": {"drawn": "Turn {t}, just drawn", "held": "Turn {t}, held since before"},
        "first_head": "On the first discard",
        "first": {"no_pair": "Ordinary hand, no pair of value honors", "pair": "Ordinary hand with a pair of value honors",
                  "flush": "Half-flush hand: 11 or more tiles in one suit and the honors"},
        "value_head": "Lone value honors in the hand",
        "value": {"no_pair": ("One, and no honor pair", "Two, and no honor pair", "Three, and no honor pair"),
                  "pair": ("One, beside a pair of another value honor", "Two, beside a pair", "Three, beside a pair")},
        "of": "of {n}",
    },
    "ja": {
        "axis": "巡目",
        "turn": "{n}巡目",
        "title": "中の浮き牌を客風より先に切るのはいつか",
        "sub": "端の牌が5枚以上、3シャンテン以上、門前、静かな卓の普通の手。手に浮いた客風と中の浮き牌が両方あり、そのどちらかを"
               "切った場面で、中の牌のほうを切った割合。点は巡目ごとで、判断の数に合わせた大きさ。線は当てはめ曲線。",
        "foot": "あなたの判断 {n}回、当てはめた割合",
        "aria": "{title}。巡目ごとの割合の当てはめ：{rows}。",
        "caption": "あなたの玉の間370半荘と、LuckyJの特上卓1,079半荘の自席。Mikiriの線は、あなたの手でのMikiriの第一候補。"
                   "判断が50回に満たない巡目で線は止まる。染め手の形の手は除いた。",
        "table_summary": "当てはめた割合の表",
        "walk_head": ("巡目", "手牌と打牌"),
        "same": "あなたは{you}を切り、Mikiriも同じ（{p}%）。",
        "differ": "あなたは{you}を切った。Mikiriの評価は{q}%で、Mikiriは{p}%で{mikiri}を切る。",
        "titles": {"pair_after": "客風が先、次に中の牌：11月2日17:16、東1局", "pair_first": "最初の打牌から中の牌：10月25日20:08、東4局", "pair_seat": "切る客風がない手：11月18日19:40、南2局"},
        "held_head": "手に客風が1枚",
        "held": {"drawn": "{t}巡目、引いたばかり", "held": "{t}巡目、前から持っている"},
        "first_head": "最初の打牌",
        "first": {"no_pair": "普通の手、役牌の対子なし", "pair": "普通の手、役牌の対子あり",
                  "flush": "染め手の形：1色と字牌で11枚以上"},
        "value_head": "手にある孤立した役牌",
        "value": {"no_pair": ("1枚、役牌の対子なし", "2枚、役牌の対子なし", "3枚、役牌の対子なし"),
                  "pair": ("1枚、別の役牌の対子あり", "2枚、対子あり", "3枚、対子あり")},
        "of": "{n}回",
    },
}


def pct(v: float) -> str:
    return f"{be.half_up(v)}%"


def turns(data: dict, lang: str) -> str:
    t, base = TEXT[lang], be.TEXT[lang]
    curves = data["wind_by_turn"]
    last = max(curves[who]["last"] for who in WHO)
    plot = be.Plot(1, last, 0, 80)
    svg = plot.frame({"axis": t["axis"]}, [0, 20, 40, 60, 80], lambda v: f"{int(v)}%")
    back = tuple(reversed(WHO))
    svg += [plot.band(f"ed-{who}", curves[who]["grid"]) for who in back]
    svg.append(f'<line class="timing-cross" x1="0" x2="0" y1="{be.M["t"]}" y2="{be.M["t"] + be.PH}" />')
    for who in back:
        svg += plot.dots(f"ed-{who}", curves[who]["points"])
    svg += [plot.line(f"ed-{who}", curves[who]["grid"]) for who in back]
    share = lambda who, c: base["pct"].format(v=be.r2(round(curves[who]["at"][str(c)][0], 1)))
    for c in range(1, last + 1):
        rows = [[f"ed-{who}", share(who, c), base["who_short"][who]] for who in WHO if c <= curves[who]["last"]]
        payload = {"head": t["turn"].format(n=c), "rows": rows, "foot": t["foot"].format(n=f'{curves["turns"][str(c)]["you_n"]:,}')}
        svg.append(plot.hit(c, payload, t["turn"].format(n=c) + ": " + ", ".join(f"{r[2]} {r[1]}" for r in rows)))
    aria = t["aria"].format(title=t["title"], rows=base["join"].join(
        base["who_short"][who] + " " + ", ".join(pct(curves[who]["at"][str(c)][0]) for c in range(1, curves[who]["last"] + 1)) for who in WHO))
    body = "\n                ".join(svg)
    chart = f'''<svg viewBox="0 0 {be.W} {be.H}" role="img" aria-label="{html.escape(aria, quote=True)}">
                {body}
              </svg>'''
    head = "".join(f'<th scope="col">{base["who_short"][who]}</th>' for who in WHO)
    rows = "\n                  ".join(
        f'<tr><th scope="row">{c}</th>' + "".join(f'<td>{share(who, c) if c <= curves[who]["last"] else ""}</td>' for who in WHO) + "</tr>"
        for c in range(1, last + 1))
    table = f'''<details class="timing-table">
                <summary>{t["table_summary"]}</summary>
                <div class="timing-table-scroll">
                  <table>
                    <thead><tr><th scope="col">{t["axis"]}</th>{head}</tr></thead>
                    <tbody>
                  {rows}
                    </tbody>
                  </table>
                </div>
              </details>'''
    legend = "".join(f'<span class="timing-key ed-{who}">{base["who"][who]}</span>' for who in WHO) + f'<span class="timing-key band">{base["band"]}</span>'
    return be.figure("order-turns", t["title"], t["sub"], legend, chart, t["caption"], table)


def share_table(head: str, rows: list[tuple[str, dict]], lang: str) -> str:
    t, base = TEXT[lang], be.TEXT[lang]
    cells = lambda c: "".join(f'<td>{pct(c[who])}<span class="order-n">{t["of"].format(n=f"{c[who + "_n"]:,}")}</span></td>' for who in WHO)
    body = "\n                  ".join(f"<tr><td>{name}</td>{cells(c)}</tr>" for name, c in rows)
    top = "".join(f"<th>{base['who_short'][who]}</th>" for who in WHO)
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
    t, base = TEXT[lang], be.TEXT[lang]
    head = "".join(f"<th>{h}</th>" for h in t["walk_head"])
    rows = []
    for name in WALKS[part]:
        if len(WALKS[part]) > 1:
            rows.append(f'<tr class="order-hand"><th colspan="2">{t["titles"][name]}</th></tr>')
        for e in data["examples"][name]:
            link = f'<a href="{be.replay_href(e)}" data-you="{e["you"]}">{be.turn_text(base, e["turn"])}</a>'
            line = t["same" if e["same"] else "differ"].format(you=f'[[{e["you"]}]]', mikiri=f'[[{e["mikiri"]}]]',
                                                               p=be.r2(e["mikiri_pct"]), q=be.r2(e["you_pct"]))
            note = NOTES[(name, e["turn"])][0 if lang == "en" else 1]
            rows.append(f'<tr><td>{link}</td><td><span class="early-walk-hand">{be.tiles(e["hand"])}</span>'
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
    if part in WALKS:
        return walk(part, data, lang)
    if part == "order-turns":
        return turns(data, lang)
    if part == "order-held":
        cells = data["wind_drawn_or_held"]
        return share_table(t["held_head"], [(t["held"][k].format(t=n), cells[n][k]) for n in cells for k in ("drawn", "held")], lang)
    if part == "order-first":
        return share_table(t["first_head"], [(name, data["wind_on_turn_1"][k]) for k, name in t["first"].items()], lang)
    return share_table(t["value_head"], [(t["value"][k][i], data["value_no_wind"][k][str(i + 1)]) for k in ("no_pair", "pair") for i in range(3)], lang)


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
                sys.exit(f"{name}'s chapter 60 pieces do not match {DATA.relative_to(ROOT)}; run build_outside_order.py")
            print(f"{name}: chapter 60 matches")
            continue
        path.write_text(new, encoding="utf-8")
        print(f"wrote chapter 60's pieces into {name}")


if __name__ == "__main__":
    main()
