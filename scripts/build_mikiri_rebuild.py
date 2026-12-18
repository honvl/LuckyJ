#!/usr/bin/env python3
"""Draw chapter 57's three tables (guide section #mikiri-rebuild) from analysis/mikiri-rebuild-2026-12-18.json.

Each table sits between ``<!-- mikiri-NAME -->`` and ``<!-- /mikiri-NAME -->`` in site/honver.html and
site/honver-ja.html; this script rewrites what is between the markers and leaves the prose alone.

    .venv/bin/python scripts/build_mikiri_rebuild.py
"""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "analysis" / "mikiri-rebuild-2026-12-18.json"
PAGES = {"en": ROOT / "site" / "honver.html", "ja": ROOT / "site" / "honver-ja.html"}
PARTS = ("mikiri-reviewers", "mikiri-kinds", "mikiri-early")
WHO_ORDER = ("luckyj", "honver", "majsoul-opponents", "tokujou-opponents")
KIND_ORDER = ("discard_1-6", "discard_7-12", "discard_13+", "riichi_declared", "riichi_not_declared", "call_taken",
              "call_passed")
WAY_ORDER = ("outside>inside", "inside>outside", "inside>inside", "outside>outside")
GAP = 5.0  # a cell is marked as a gap when the player's share is this many points above LuckyJ's

TEXT = {
    "en": {
        "who": {"luckyj": "LuckyJ", "honver": "You", "majsoul-opponents": "Your Jade-room opponents",
                "tokujou-opponents": "Tokujou players at LuckyJ&#8217;s tables"},
        "kind": {"discard_1-6": "Discards, turns 1 to 6", "discard_7-12": "Discards, turns 7 to 12",
                 "discard_13+": "Discards, turn 13 on", "riichi_declared": "Riichi declared",
                 "riichi_not_declared": "Riichi open to you, not declared", "call_taken": "Calls made",
                 "call_passed": "Calls passed"},
        "way": {"outside>inside": "You threw an outside tile; Mikiri wanted an inside one gone",
                "inside>outside": "You threw an inside tile; Mikiri wanted an outside one gone",
                "inside>inside": "Both inside tiles", "outside>outside": "Both outside tiles"},
        "heads": {
            "mikiri-reviewers": ["Whose discards", "Discards", "Mortal&#8217;s first choice", "Mikiri&#8217;s first choice",
                                 "Rated low by Mortal", "Rated low by Mikiri"],
            "mikiri-kinds": ["Kind of decision", "Yours", "Rated low by Mortal", "Rated low by Mikiri",
                             "LuckyJ&#8217;s, rated low by Mikiri"],
            "mikiri-early": ["Discards rated low, per 100 discards", "You, turns 1 to 6", "LuckyJ",
                             "You, turns 7 to 12", "LuckyJ"],
        },
    },
    "ja": {
        "who": {"luckyj": "LuckyJ", "honver": "あなた", "majsoul-opponents": "玉の間の対戦相手",
                "tokujou-opponents": "LuckyJの卓の特上の打ち手"},
        "kind": {"discard_1-6": "打牌、1〜6巡目", "discard_7-12": "打牌、7〜12巡目", "discard_13+": "打牌、13巡目以降",
                 "riichi_declared": "リーチ宣言", "riichi_not_declared": "リーチできたが宣言しなかった",
                 "call_taken": "鳴いた", "call_passed": "鳴かなかった"},
        "way": {"outside>inside": "端の牌を切ったが、Mikiriは中の牌を切る", "inside>outside": "中の牌を切ったが、Mikiriは端の牌を切る",
                "inside>inside": "どちらも中の牌", "outside>outside": "どちらも端の牌"},
        "heads": {
            "mikiri-reviewers": ["誰の打牌か", "打牌数", "Mortalの第一候補", "Mikiriの第一候補", "Mortalの低評価", "Mikiriの低評価"],
            "mikiri-kinds": ["判断の種類", "あなたの回数", "Mortalの低評価", "Mikiriの低評価", "LuckyJ、Mikiriの低評価"],
            "mikiri-early": ["低評価の打牌、100打牌あたり", "あなた、1〜6巡目", "LuckyJ", "あなた、7〜12巡目", "LuckyJ"],
        },
    },
}


def load() -> dict:
    return json.loads(DATA.read_text(encoding="utf-8"))


def pct(x: float) -> str:
    return f"{x:.1f}%"


def rows(part: str, lang: str, data: dict) -> list[list[str]]:
    text = TEXT[lang]
    if part == "mikiri-reviewers":
        r = data["reviewers"]
        return [[text["who"][k], f"{r[k]['discards']:,}", pct(r[k]["mortal_first"]), pct(r[k]["mikiri_first"]),
                 pct(r[k]["mortal_low"]), pct(r[k]["mikiri_low"])] for k in WHO_ORDER]
    if part == "mikiri-kinds":
        k = data["kinds"]
        return [[text["kind"][n], f"{k[n]['you_n']:,}", pct(k[n]["you_mortal_low"]), pct(k[n]["you_mikiri_low"]),
                 pct(k[n]["luckyj_mikiri_low"])] for n in KIND_ORDER]
    e1, e2 = data["early"]["1-6"], data["early"]["7-12"]
    return [[text["way"][w], f"{e1[w]['you_per_100']:.1f}", f"{e1[w]['luckyj_per_100']:.1f}",
             f"{e2[w]['you_per_100']:.1f}", f"{e2[w]['luckyj_per_100']:.1f}"] for w in WAY_ORDER]


def gap_cells(part: str, data: dict) -> set[tuple[int, int]]:
    if part != "mikiri-kinds":
        return set()
    k = data["kinds"]
    return {(i, 3) for i, n in enumerate(KIND_ORDER) if k[n]["you_mikiri_low"] - k[n]["luckyj_mikiri_low"] >= GAP}


def render(part: str, lang: str, data: dict | None = None) -> str:
    data = data or load()
    pad = " " * 12
    gaps = gap_cells(part, data)
    head = "".join(f"<th>{h}</th>" for h in TEXT[lang]["heads"][part])
    body = []
    for i, row in enumerate(rows(part, lang, data)):
        cells = "".join(f'<td class="gap">{c}</td>' if (i, j) in gaps else f"<td>{c}</td>" for j, c in enumerate(row))
        body.append(f"{pad}      <tr>{cells}</tr>")
    return "\n".join([
        f'{pad}<div class="guide-data-scroll">',
        f'{pad}  <table class="guide-data {part}-table">',
        f"{pad}    <thead>",
        f"{pad}      <tr>{head}</tr>",
        f"{pad}    </thead>",
        f"{pad}    <tbody>",
        *body,
        f"{pad}    </tbody>",
        f"{pad}  </table>",
        f"{pad}</div>",
    ])


def install(html: str, lang: str, data: dict) -> str:
    for part in PARTS:
        pattern = re.compile(rf"(<!-- {part} -->\n)(?:.*?\n)??( *<!-- /{part} -->)", re.S)
        if not pattern.search(html):
            raise SystemExit(f"{lang}: markers for {part} not found")
        html = pattern.sub(lambda m: m.group(1) + render(part, lang, data) + "\n" + m.group(2), html)
    return html


def main() -> None:
    data = load()
    for lang, page in PAGES.items():
        page.write_text(install(page.read_text(encoding="utf-8"), lang, data), encoding="utf-8")
        print("drew", ", ".join(PARTS), "in", page.name)


if __name__ == "__main__":
    main()
