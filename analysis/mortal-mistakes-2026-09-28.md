# Mikiri across 115 games: the mistakes LuckyJ does not make (28 September 2026, rebuilt 18 December 2026)

The user: "Look at some more of my games with mortal and aggregate any common mistakes to write me a new chapter (but
not ones that LuckyJ would think are fine moves)". The answer is chapter 16 of the personal guide
(`site/honver.html#fold-later`). Rebuilt on 18 December with Mikiri as the reviewer; the player's games are the same 115.

## Method

- `scripts/contrast/choices.py MANIFEST OUT.jsonl` writes one row per discard of the manifest's hero, with every tile
  it could cut: shanten and acceptance left, tile class, dora and red flags, isolation, and safety against the riichi
  players (worst label) or the opponents with the most calls, plus `pond`, the discards of the most advanced threat.
  Run over Honver's 115 games since January and LuckyJ's 1,079 Tokujou games (LuckyJ's seat). Nothing in it depends on
  the reviewer; it reproduced the earlier run (127,059 LuckyJ rows) and every behavior-only figure below.
- Mikiri's probabilities: Honver's from the site's replay files (`scripts/build_replays.py` stores them for every
  decision; the time machine of the rebuild put Mikiri's in the files as they were at the chapter's commit), LuckyJ's
  from `mortal_run.py --hero-only` (bot C). Joined on (game, hand, turn): 13,552 of Honver's discards and 124,880 of
  LuckyJ's, riichi declarations aside. A discard counts when two tiles or more could be cut (`cands`). The earlier run
  counted a discard when the replay file listed two tiles or more; the file drops a tile under 0.1%, so it left out the
  sure decisions of Honver's alone (13,101 of 13,552 under Mortal, 10,560 under Mikiri). Under Mortal the corrected count
  gives Honver's first choice 72.7% (71.8% published), the table rows 11.3 / 11.4 / 11.7 / 18.1 (11.5 / 11.9 / 12.5 / 19.2)
  and the took-a-safer-tile rates 16.5%, 14.6% and 7.5% (18.4%, 15.2%, 7.8%).
- The filter for "LuckyJ would think it fine": a kind of disagreement counts only when Honver makes it more often
  than LuckyJ in the same kind of spot. Two measures: Mikiri-conditioned (where Mikiri puts 60% or more on one tile, how
  often each player picks something it gives under 10%) and behavior only (LuckyJ's own choice in spots defined by the
  hand features, with no reviewer in the definition).
- `scripts/contrast/report/fold_later.py REPLAYS LJ_MANIFEST SELF_MANIFEST` prints every figure below.

## What is shared

| on the table | Honver, discards Mikiri gives <10% | LuckyJ |
|---|---|---|
| nobody threatening | 17.2% | 6.5% |
| one call | 21.9% | 10.6% |
| a riichi | 17.0% | 11.9% |
| two calls or more | 27.0% | 14.2% |

As published with Mortal: 11.5 / 11.9 / 12.5 / 19.2 for Honver and 11.4 / 12.7 / 10.7 / 12.4 for LuckyJ, first choice 71.8% and
72.6%. Mikiri's first choice: Honver 63.9%, LuckyJ 74.5%. Mikiri disagrees with Honver more than with LuckyJ at every
kind of table, 2.7 times as often with nobody threatening, so what the earlier run called shared style is not shared.
Still shared or close: efficiency (lost acceptance with nobody threatening 4.55 vs 4.81 per 100; no reviewer in it, as
published) and pushes into a riichi where Mikiri folds (1.8 vs 2.2 per 100 discards facing a riichi: a live tile cut where
Mikiri puts 60% or more on a safe tile, which the earlier run measured as 3.6 vs 4.1 by a definition that was not kept; the
new one is in `fold_later.py`). Not shared by Mikiri's count: honor order (first six turns, nobody threatening, an isolated
honor and an isolated number tile that tie: the kind cut gets under 10% from Mikiri in 93 of 1,282 spots for Honver,
210 of 12,121 for LuckyJ) and calls (against a confident Mikiri, 90% or more: called 3.9% of sure passes vs 2.2%, passed 22.4% of
sure calls vs 13.1%; the earlier run, with Mortal, 2.6% vs 2.2% and 16.6% vs 13.2%). The chapter leaves those two aside.
Not re-measured: "folding then pushing within three turns after paying for safety" (24% vs 24% against a riichi, 58%
vs 61% against two calls, as published with Mortal).

## What is Honver's

Mikiri-conditioned, took a safer tile Mikiri gives under 10%: against a riichi 26.0% (124/477) vs 11.8% (533/4510); against two
calls or more 20.6% (156/758) vs 9.7% (680/6994); against one call 14.0% (218/1562) vs 6.0% (809/13379).
With Mortal the one-call row was even (7.8% vs 8.0%); with Mikiri it is not, so the habit shows at every threat level
and is about twice LuckyJ's in each. Against two calls, Honver's rate went from 19.6% (116/593) before 24 September to 24.2% (40/165) since.

1. Two calls, first row (caller has discarded 6 or fewer): a safe tile that costs acceptance or a shanten is taken
   47/170 (27.6%) vs 203/1,391 (14.6%), z 3.7; 21.8% before 24 September, 43.5% since. On a tie (same shanten,
   acceptance within one, a genbutsu or 2-seen honor against a live tile) the safe tile is cut 39/64 (60.9%) vs
   234/638 (36.7%), z 3.8. From the seventh discard on: 27.8% vs 25.6% and 70.0% vs 63.5%. (Behavior only; reproduced
   exactly, nothing in it moved.)
2. A riichi, 1-shanten, the safest tile breaks the shanten, before turn 13, two dora or more: LuckyJ breaks 37%, keeps
   it with a suji or 2-seen honor 15% and with a live tile 48% (451); Honver 55%, 10%, 35% (69). With 0-1 dora: LuckyJ
   51/12/37 (1,414), Honver 58/16/25 (118). From turn 13: LuckyJ breaks 70% (0-1 dora) and 61% (2+), Honver 85% and
   79%. Mikiri-conditioned with two dora or more: paid shape for the safer tile 39/207 (18.8%) vs 102/1489 (6.9%) (Mortal: 32/172 vs 87/1,400).
3. Rare: dama where Mikiri declares 90%+ with nobody in riichi, 28/166 (16.9%) vs 119/1,563 (7.6%) (Mortal: 21/176, 11.9% vs 86/1,482, 5.8%); by
   behavior alone the narrow first-tenpai riichi rate is 60.4% vs 61.4%, so it stays a note.

## Examples

`first-row-genbutsu` (260928-95743bf4 South 2-0 T5), `first-row-west-pair` (260928-e154b24e East 2-0 T7),
`first-row-tie` (260923-275bb855 South 2-1 T6), `three-triplets-folded` (260920-900a1166 East 4-0 T12),
`three-red-fives` (260620-c57a2076 East 3-1 T9). In the first and last, Honver declared riichi within three turns of
paying for the safe tile. With Mikiri: the genbutsu 7s is 42% against 6m 58% (Mortal 6m 98%); the West pair 9m 100%;
in the tie Mikiri cuts the live 9m 61% or the drawn 9s 25% and gives the F 8% and the 4s 3% (Mortal 4s 80%); the
triplets 4m 100%; the three red fives Mikiri cuts a 6p 93% and the 8m 7% (Mortal 8m 89%), both keep the 1-shanten.
