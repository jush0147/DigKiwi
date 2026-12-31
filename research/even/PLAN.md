# Plan (Opus): the same number of imagined futures, spread evenly

2026-12-30T23:45Z, before any whole game was compared.

Found on short games (research/ties/strict, branch research/opus/strict-front): a player that averages the fewest locks over drawn futures needs four times fewer futures when they are spread evenly over all orders of the unseen pieces instead of drawn one by one (16 evenly spread are as good as 64 drawn, 1000 games of six holes).

V2 Wide Net draws 48 futures a lock and already deals the first unseen piece evenly. `EVEN_FUTURES=1` also spreads the pieces after it and the first two hidden holes. Nothing else changes: same number of futures, same time.

Test: 16,800 fresh seeds (sha256 of "even futures 1 i"), both ways on each, offline, `--strategy wide_v2`, one thread. All games kept.
Prediction: 0.1 locks fewer over 100 holes (four times the futures give 0.63, #107, and the first piece is even already). Two-sided 95% interval by pairs. Better only if the interval is below zero; otherwise reported as no gain found.

## Correction and second test: the player in use (2026-12-31T02:07Z, before any price was looked at)

The first test runs `--strategy wide_v2`, which draws **12** futures and has no net. The text above calls it the player with 48, which is wrong. At the time of writing 12 of its 14 jobs are done and show about -0.2 locks; the two others still run. The player in use (V2 Wide 48 Net) draws 48, so its noise is smaller and the gain should be too.

Second test, on the exam of #212 (3,206 boards, 2,422 with a choice, prices from play without peeking): each player picks on every board under many draws of its futures, and its value is the mean price over the draws. That takes the luck of one draw out, so small differences can be seen. Arms (`name:times:net:even:draws`): r12:1:0:0:64 e12:1:0:1:64 r48:4:1:0:96 e48:4:1:1:96 r192:16:1:0:8 e192:16:1:1:8.

* Main: e48 minus r48, percent of the pace, 95% by whole walks. Above zero: evenly spread futures make the player in use better at no cost in time. Below +0.05% throughout: not worth a change. Otherwise the estimate is reported.
* Also: e12 minus r12 (should agree in sign with the whole games), r192 minus r48 (what four times the futures would give), e192 minus r192.
* Predictions: e12 - r12 +0.15%, e48 - r48 +0.04%, r192 - r48 +0.08%, e192 - r192 +0.01%.
* Checked first: with the usual draw r48 plays the lock of the shipped player on 160 of 160 boards, and the seed 12345 game still gives 190.

## Third test: whole games with the player in use (registered 2026-12-31T03:40Z, after the second test, before any of these games)

The second test came out at e48 - r48 = +0.057% of the pace [+0.028, +0.088]: above zero, so by its rule evenly spread futures make the player in use better at no cost in time. That is worth about 0.10 locks over 100 holes, half of what four times the futures give (+0.102%).

7,000 fresh seeds (sha256 of "even futures 3 i"), both ways on each, offline, `--strategy wide_v2 --samples 4 --leaf` (V2 Wide 48 Net). All games kept. With 6.3 locks of spread per pair the standard error is about 0.075, so this **cannot** confirm a gain of 0.10 by itself. It is a safety check of the whole program: a bug or a harm that boards from the middle of the game do not show.
* Rule: if the 95% interval lies above zero (more locks), the change is not proposed. Otherwise the second test stands and the change can be proposed to the user, with this estimate next to it.
* Prediction: -0.10.
