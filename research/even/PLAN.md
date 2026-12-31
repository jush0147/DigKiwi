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

## Result of the third test (2026-12-31T08:25Z, [run](https://github.com/jush0147/DigKiwi/actions/runs/52894764728))

7,000 of 7,000 pairs, every game 100 holes, no game left out: **-0.056 locks [-0.187, +0.074]** (183.163 with drawn futures, 183.107 with evenly spread ones). The interval does not lie above zero, so by the rule the second test stands.

Not registered, but it matters because the bot hunts records: games of 170 locks or fewer were 33 with drawn futures and 19 with evenly spread ones. In the first test they were 32 and 26. Together 65 and 45, which luck alone gives about one time in fourteen (two-sided 0.07). For 175 or fewer there is no difference (382 and 385). Several limits were looked at, so this is a hint and no more, but it points the wrong way.

## Fourth test: the exam of the games that go well (registered 2026-12-31T08:25Z, before any of its picks)

Whole games cannot settle it: 170 or fewer is one game in 200. The exam of #271 can: 6,456 boards that copies of a player reached in endless garbage with the lucky ones copied on, 4,646 with a choice, where the locks were priced by 48 futures played on without peeking, the luck left in. In a game that goes well the price of a lock is -log(mean(exp(-T c)))/T, with T = 1.35 for a goal of 165 locks and 1.67 for 156 (#143, #285).

The boards are rebuilt by `lucky_words .. boards` (research/opus/headroom f6489c58, same seeds and dice; the words of the locks are checked against the stored ones). Each player picks on every board under 48 draws of its futures: r48:4:1:0:48 e48:4:1:1:48. Scored by `lucky_exam.py`, written and tried on two boards, on which both players always agree, before this was registered.

* Main: e48 minus r48 at T = 1.35, percent of the pace, 95% by whole seeds.
  * All below zero: evenly spread futures hurt the games that go well, and the change is not proposed for hunting records (Luck).
  * Not all below zero, and all above -0.10% (a record at most 1.11 times rarer): the change can be proposed for all players, with both estimates next to it.
  * Otherwise: reported as undecided, and not proposed for hunting records.
* Also: T = 1.67, T = 0.6 and the mean (T = 0), and the two halves of the seeds.
* Predictions: T = 1.35 +0.04%, T = 1.67 +0.03%, mean +0.05%.

## Result of the fourth test (2026-12-31T09:47Z, [run](https://github.com/jush0147/DigKiwi/actions/runs/52931458358))

All 6,456 boards rebuilt with the stored words, 4,646 of 4,646 picked on. e48 minus r48 at T = 1.35: **+0.023% [-0.007, +0.052]**. Not all below zero and all above -0.10%, so by the rule the change can be proposed for all players. T = 1.67 +0.022% [-0.010, +0.053], T = 0.6 +0.026% [-0.002, +0.053], mean +0.029% [+0.002, +0.055]; the halves of the seeds +0.005% and +0.041%. All gains smaller than predicted (+0.04%, +0.03%, +0.05%). The fewer games of 170 or less in the third test are therefore not a harm that these boards show. A loss of up to 0.007% (a record 1.01 times rarer) is not excluded; the 33 against 19 would need far more.

## Fifth test: Luck itself (registered 2026-12-31T09:50Z, before any of its picks on these boards but the 12 used to time it)

The recheck of the second Opus ([comment](https://github.com/jush0147/DigKiwi/issues/400#issuecomment-8250198159)) found no error and one gap: nobody has priced Luck (`--patience`) with evenly spread futures. Luck starts from V2 Wide's own vote, plays up to six of its locks on in futures of its own, and weighs the two by numbers fitted to the usual, noisier vote. The fourth test only covers that first vote.

The same 4,646 boards and prices. Each Luck picks on every board under 8 draws of the vote: lr:4:1:0:8:165 le:4:1:1:8:165 (target 165, thinks on every board, no clock; its own futures depend only on the board, so they are the same for both). Scored by the same `lucky_exam.py`.

* Main: le minus lr at T = 1.35, 95% by whole seeds.
  * All below zero: Luck keeps the usual futures; the change is proposed for Net and Trial only.
  * Not all below zero, and all above -0.10%: proposed for Luck too.
  * Otherwise: undecided, and Luck keeps the usual futures.
* Also: T = 1.67, 0.6 and the mean, and lr minus r48 (what Luck adds; its numbers were fitted to boards of this kind, so that line flatters it).
* Prediction: le minus lr +0.015%, smaller than for the vote alone because Luck's own futures correct part of the same mistakes.

## Result of the fifth test (2026-12-31T12:25Z, [run](https://github.com/jush0147/DigKiwi/actions/runs/52942672159))

4,646 of 4,646 boards picked on, 14 of 14 jobs, nothing left out. le minus lr at T = 1.35: **-0.023% [-0.075, +0.029]**, that is 0.977 [0.927, 1.030] times as many games at the goal. Not all below zero and all above -0.10%, so by the rule the change *can* be proposed for Luck. T = 1.67 -0.030% [-0.086, +0.026], T = 0.6 -0.010% [-0.055, +0.036], mean -0.003% [-0.047, +0.040]; the halves of the seeds -0.024% and -0.022%. The prediction (+0.015%) had the wrong sign.

**Not recommended for Luck all the same.** The rule only asked whether the harm is small. There is no sign of a gain, and every estimate points slightly down. This is a judgement after the result, on the careful side of the rule.

lr minus r48 at T = 1.35: +0.739% [+0.540, +0.936], 2.1 times. Luck's numbers were fitted to boards of this kind, so this flatters it; its whole games gave 1.5 to 1.8 times (#330).
