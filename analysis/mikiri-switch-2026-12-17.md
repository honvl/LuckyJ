# Mikiri becomes the project's reviewer

17 December 2026. From here on the scripts review with Mikiri, the engine of Miai Mahjong by nanomena
(https://riichi.miai.moe/, engine github.com/nanomena/mikiri, MIT; weights under the Miai Model License 1.0), in
place of Mortal-S42. `scripts/mortal_engines.default_engine()` returns `mikiri_engine.MikiriReviewer("B")`, and
every script that made a libriichi `Bot` now calls `mortal_engines.new_bot()`, which hands back a `MikiriBot` with
the same reaction format (probabilities over Mortal's 46 actions in `meta.q_values`). Where Mikiri is not installed
the reviewer falls back to S42 and says so on stderr. `MORTAL_REVIEWER=s42` (or `policy`) still picks a Mortal.

## Install

- `~/Downloads/mikiri` (`MIKIRI_DIR`): `libmikiri_c.dylib`, `mikiri.json`, the `mikiri` Python package from
  `bindings/python`, `riichi-4p-2612.safetensors` and `riichi-4p-H-2612.safetensors` (release v2612, checksums in
  `SHA256SUMS`), engine commit in `COMMIT` (b60a57b7).
- On Apple silicon Mikiri has only its portable GEMM (the AVX2 and AVX-512 kernels are x86). Built with
  `-O3 -fassociative-math -fno-signed-zeros -fno-trapping-math -ffp-contract=fast` clang vectorises it: 6.3 times
  faster, the same rankings, largest probability change 0.0002. `-ffast-math` breaks the `-inf` action masks.
  A replay takes about 14 seconds a game.
- The source has no network or process calls.

## Strength

`scripts/mortal_duel.py`, GitHub run 50177909048: each Mikiri bot sat with three copies of Mortal-S42 for 1,000
seeds, four rotations each (4,000 hanchan per bot, `mikiri-duel-2026-12-17.json`). Equal strength is an average
rank of 2.5.

| Bot (placement payoff) | 1st | 2nd | 3rd | 4th | Average rank (95% CI) | Tenhou pt per game |
|---|---|---|---|---|---|---|
| B (+45 / +15 / -15 / -45) | 27.6% | 26.9% | 24.7% | 20.8% | **2.388** (2.359 to 2.418) | +8.8 |
| C (+30 / +15 / 0 / -45) | 25.0% | 26.8% | 28.6% | 19.6% | 2.429 (2.401 to 2.459) | +8.0 |
| H (C's payoff, H weights) | 25.8% | 26.6% | 28.4% | 19.2% | 2.410 (2.381 to 2.439) | +9.3 |

Every bot is ahead of S42 by about a tenth of a place a game, more than twice the 0.04 that S42 held over the
earlier policy model (`mortal-s42-switch-2026-11-20.md`). B beats C by 0.041 places (paired CI 0.008 to 0.074);
B and H cannot be told apart. B is the default: it is the strongest seat and its payoff is the shape of Celestial
points (+50 / +20 / -20 / -50). `MIKIRI_BOT` changes it.

## Agreement with real players

`scripts/mikiri_compare.py` replays the same decisions through both models and checks the move actually played.

| Who | Decisions | S42 first choice | Mikiri first choice | Played move under 5%: S42 | Mikiri |
|---|---|---|---|---|---|
| LuckyJ, 70 Tokujou games | 11,588 | 78.0% | 78.0% | 5.6% | 7.2% |
| The user, last 80 Mahjong Soul games | 12,461 | 81.0% | 70.5% | 4.0% | 12.8% |
| Tokujou humans at LuckyJ's tables (20 games) | 10,356 | 77.0% | 66.8% | 6.2% | 16.8% |
| Opponents in the user's games (20 games) | 9,326 | 77.7% | 66.4% | 5.7% | 16.1% |

The two models name the same first choice on about 74% of decisions. S42 agrees with every strong player about
equally and with the user most of all: it plays like a strong human. Mikiri agrees with LuckyJ as often as S42
does and with humans much less, so it puts LuckyJ first, the user second and the field last. Both are self-play
AIs, and that is the reviewer the book wants: it tells LuckyJ's play from good human play, where S42 could not.
The opponent rows rule out a converter problem: Tenhou and Mahjong Soul humans score 66.8% and 66.4% under Mikiri.

Corrected later on 17 December: the first version of this table left out every chance to call the left player's
discard that the seat passed before drawing (about a tenth of all decisions, nearly all of them agreed passes), so
its agreement was about three points low and its under-5% shares too high for both models. It also called the
humans at LuckyJ's tables Houou players; those games are Tokujou. The script now counts those passes and leaves out
a pass made under another seat's higher claim, which the log cannot tell from a lost claim. With that it judges the
same decisions as the Miai viewer's own review code on a test game (137 decisions, the same 4 under 1%, every
probability within 0.0002). The ordering did not change.

Under the stricter 1% line the Miai site uses for a blunder, the shares are LuckyJ 4.9%, the user 8.8%, the
opponents in the user's games 11.6% and the Tokujou humans 13.0% (S42: 1.9%, 1.3%, 2.4%, 2.8%).

Mikiri's percentages are no flatter than S42's (mean top probability 0.834 against 0.858, entropy 0.397 against
0.353 on the user's decisions), so the extra flags are disagreement, not spread. No temperature is applied: its
policy head gives probabilities directly.

## What changes in the numbers

- A count of the user's moves under a threshold is higher at every line: under 1% from 1.3% to 8.8%, under 5%
  from 4.0% to 12.8%, under 10% from 6.2% to 15.5%, under 25% from 11.7% to 22.5%. Thresholds and counts in chapters up to 56 belong to the model named
  there (the earlier policy model or S42). New work states its counts with Mikiri and does not compare them with
  S42-era counts.
- New replays flag about three times as many choices as the S42 replays. The replay page names the model per game.
- Riichi is one option in Mikiri (declare and discard together). The adapter reports it as Mortal's riichi action
  and gives the discard's split on the next step, as Mortal does.

## What stays on the old models

- Published replays: `build_replays.py` leaves a game that already has a replay alone and records the model in the
  game file and in `site/replays/index.json`. New games get Mikiri.
- Chapters 1 to 56 and their data files.
- Scripts that name their model: `mine_importance.py` (S42), `mine_ladder_skill.py`, `mortal_two_models.py`.
- The tutor's sandbox (closed since 11 December): below Celestial the earlier policy model, Celestials S42.

## Credit

Analyses that use Mikiri credit "Miai Mahjong by nanomena" with a link to https://riichi.miai.moe/, as the model
licence asks of any redistribution of the weights. The weights are not in this repository or on the site.

## Files

- `mikiri-duel-2026-12-17.json`: the duel report.
- `mikiri-vs-s42-luckyj-2026-12-17.jsonl`, `mikiri-vs-s42-honver-2026-12-17.jsonl`,
  `mikiri-vs-s42-tokujou-opponents-2026-12-17.jsonl`, `mikiri-vs-s42-majsoul-opponents-2026-12-17.jsonl`: one row a
  decision, with the played move and both models' choice and probabilities.
