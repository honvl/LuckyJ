# Honver's games of 28 September evening, and keeping safe tiles early (29 September 2026)

The user: "I played more games, review my latest ones. I feel like I'm doing better now, winning more and losing
less. However I'm concerned that I'm not keeping the safe tiles correctly at the beginning." Then: "So I would
prioritize already-discarded guest wind over live guest wind, or also live value honor?" The answer is chapter 17
of the personal guide (`site/honver.html#early-safe-tiles`).

## Data

8 new games (28 September 17:00 to 23:30, 80 hands, places 3, 1, 2, 2, 2, 1, 2, 1, +683 rank points), 123 since
January. Scripts: `scripts/contrast/hands_all.py` (hand ledger), `scripts/review_recent_games.py ranks`,
`scripts/mine_early_safe_tiles.py` (leftovers, riichi, report), Mikiri's ratings from `site/replays/` (rebuilt 18 December 2026; the 29 September text used Mortal's).

| | 94 before 24 Sep | 21 games 24-28 Sep | 8 new games | 29 since 24 Sep | LuckyJ (1,079 Tokujou) |
|---|---|---|---|---|---|
| won | 21.8% | 23.2% | 26.2% | 24.0% | 22.9% |
| average win | 6,150 | 5,322 | 7,967 | 6,093 | 7,317 |
| dealt in | 11.7% | 8.6% | 12.5% | 9.7% | 10.3% |
| lost to deal-ins, per hand | 546 | 414 | 528 | 444 | 546 |
| points per hand | +31 | +79 | +846 | +284 | +363 |

Rank points: 94 before, places 24/28/26/22%, -10.3 a game, average place 2.46; 29 since 24 September, 28/34/31/7%,
+39.4 a game, 2.17. LuckyJ Tokujou: 31.7/27.5/23.9/16.9%, 2.26.

## The ten deal-ins of the 8 new games, with Mikiri

Mikiri's probability for the tile cut (Mortal's in brackets): 3m 100% (98), 4s 100% (100), 5s 100% (100), 7p 100% (100),
which are its own first choices, four of the ten. Two were forced after the player's riichi (declarations: Mikiri riichi
78% and 100%; Mortal 35% against 64% for 9m, and 100%). The other four Mikiri cuts differently: 260929-8e871836 East
1-0 turn 4, East cut into kamicha's riichi from their third discard (Mikiri 7s 70%, 5p 25%, 3p 5%, East under 1%;
Mortal 7s 67%, chun 30%, East 1%); 260929-68b62fbc East 2-0 turn 4, South into toimen's riichi (Mikiri 9p 98%, South
2%; Mortal South 70%, 9p 28%; all four 9p were in view, three in the hand and one in the chi); 260929-f97fbc75 East 4-1
turn 18, 4s (Mikiri chun 59%, 9s 41%, 4s 0.0%; Mortal 4s 99%); 260929-6cfccc52 South 4-0 turn 9, 8m (Mikiri 4s 61%, 2s
38%; Mortal 8m 98%). Mortal had matched seven of the ten; Mikiri matches four.

## Safe tiles early (`analysis/early-safe-tiles-honver-2026-09-29.txt`)

- Same-kind leftovers, nobody threatening, against LuckyJ's fitted rate at the same discard: terminals 57/80
  (71.3%), middle tiles 28/71 (48.2%), two guest winds on discards 1-2 14/32 (23.2%), from discard 3 6/13 (67.9%).
- A live value honor against a guest wind already out: 29/203 value honor first (LuckyJ 25.3%, -4.5 SD). LuckyJ by
  discard 2/11/35/60/71/72%, fitted crossing 3.54; the player 0/3/14/35/54/66%, crossing 4.77.
- Mikiri on the player's same turns (weight on the live tile of the two, p(live) / (p(live) + p(safe)), the same
  way Mortal's was taken; the 29 September run is reproduced exactly from the old replays: 13.2%, 5/10/15/20/32/36%,
  46.0/38.8%): value honor 30.9% overall (13/30/42/45/71/52% by discard 1-6; one of the 203 turns is left out because
  Mikiri's list held neither tile); two guest winds 40.9% on discards 1-2 and 51.5% from 3; terminals 58.5% on
  discards 1-2 and 66.7% from 3; middles 50.8% (5 turns) and 37.1%. Mortal's were 13.2%, 46.0/38.8%. So on the value honor
  Mikiri sides with LuckyJ against the player (14.3% vs 30.9% and 25.3%); on guest winds Mikiri is nearer the player. The
  honor order is a gap to close for the value honor; the guest-wind order stays a style.
- Riichi faced while not tenpai (490 of the player's, LuckyJ's 6,668 at the same declarer discard): genbutsu held
  1.84 vs 1.90, none 17.8% vs 18.1%, first reply live 20.2% vs 20.2%, dealt in to it 7.6% vs 6.0%. By the declarer's
  fourth discard: none 42.9% vs 42.6%.
- LuckyJ's cuts against one riichi within its first six discards (`mine_riichi_folds.py` rows, 1,079 Tokujou games):
  live honor with no other copy showing 3.81 per 100 (105 cuts), with one copy showing 1.11 (180).

## Correction: the honor order on the third discard (`analysis/honor-order-2026-09-29.txt`)

The user asked what to throw on the third discard, since chapter 17's exception said to keep the guest wind that
is out "from the third" and to let a live value honor go "from your fourth". LuckyJ, by the lone honors held
(quiet, non-dealer, `mine_early_safe_tiles.py honors`): on the third discard a live guest wind goes first against
one already out 59.1% (22), against a live value honor 78.9% (327), with all three 54.5% (33); with only a guest
wind already out and a live value honor, the guest wind goes first 63.2% (285) on the third and 40.0% (225) on
the fourth. From the fourth both live honors go before the guest wind that is out (all three held: it goes first
11.1% on the fourth, 0% on the fifth). Chapter 17's exception and evidence note were corrected and marked
(`mark#fix-17-honors`, `mark#fix-17-honor-evidence`).
