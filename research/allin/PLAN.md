# The parts together, Opus

Three changes to V2 Wide 48 Net passed their whole games one at a time:

| Part | Whole games alone | Tested as |
|---|---:|---|
| Evenly spread futures (`--even`, [#400](https://github.com/jush0147/DigKiwi/issues/400)) | -0.193 [-0.288, -0.097] | 12 futures, no net, 16,800 pairs; with 48 and the net -0.056 [-0.187, +0.074], 7,000 pairs |
| Fill up first (`--fill`, [#410](https://github.com/jush0147/DigKiwi/issues/410)) | -0.114 [-0.149, -0.078] | 12 futures, no net, even, 50,400 pairs |
| Cheap trials (`--steady`, [#411](https://github.com/jush0147/DigKiwi/issues/411)) | -0.466 [-0.586, -0.343] | 48 futures and the net, 5,408 pairs |

They have never been played together. All three speak about the same choices between nearly equal locks, so the sum (0.64 to 0.77) may not be had, and one could spoil another. What would be installed is this branch, so this branch is what is tested: `digkiwi-play` of `research/opus/all-in`, no part of it written for the test only.

How they meet: the bonus of `--fill` goes into the list of first locks that the trials start from, so a lock that digs has to make up for it there too. The trials play on without peeking and may overrule it. `--fill` gives the same games as the switch used in the 50,400 pairs, every lock compared on 24 of those seeds. One and four threads give the same game (one seed).

Time on four cloud cores, seeds 101 and 102, four threads: V2 Wide 48 Net 48 ms a lock, longest 79; joined with the 100 ms clock 64, longest 174; without a clock 68, longest 245.

## Registered before any game of it (2026-12-31T23:12Z)

8,400 fresh seeds (sha256 of "all in 1 i", first 15 hex digits), 28 jobs of 300, each seed played by V2 Wide 48 Net (`--strategy wide_v2 --samples 4 --leaf`) and by the same with `--even --fill --steady 0`. All games that were played are kept; a job has 170 minutes, which should be enough on every machine (some 60 s a pair on one thread here). The luck is not read, so 95% by pairs. A pair of the cheap player spread by 5.7 locks, which gives a standard error of 0.062. `games.py`.

* Main: mean locks, joined less V2 Wide 48 Net. All below zero: the parts may be installed together, once the i5-1135G7 has been timed. All above -0.3: they get in each other's way, and which one has to be found. The cheap trials alone gave -0.40 as dealt and -0.47 with the luck off; this test cannot tell the joined player from them (that would take about 0.15).
* Also: 175 or fewer (5.5% before).
* Prediction: -0.55; 175 or fewer 5.5% -> 6.3%.
* Seen before: eight games on seeds 101 to 105 and four pairs on seeds of a trial of the job (not among the 8,400). They say nothing.
* Not covered: the clock of 100 ms, the wider beams of the last twelve rows (#416; they act where these three are silent, so they are left to their own test), the Trial, Luck.

Sent at once: run 53053719786, commit `ec11695c493ab690691b4fe736807975df4f3b23`. The time above was first written as 23:25Z, ahead of the clock; it is that of the commit now.

## Time on the i5-1135G7 (2027-01-01T02:30Z, `time.mjs`)

Offline games, six threads, the Windows build of run 53069335062 (the engine of `3ce2a218`), plugged in, nothing else running. Nothing was installed. Registered were 250 ms as the longest lock for #416, and a timing before anything is installed.

| Player | Locks | Mean | 95% | Longest | Over 250 ms |
|---|---:|---:|---:|---:|---:|
| V2 Wide 48 Net, even | 559 | 61 ms | 83 | 103 | 0 |
| even, fill, trials with a clock of 100 ms | 558 | 95 | 197 | 227 | 0 |
| the same without a clock | 554 | 103 | 289 | 503 | 42 |
| last 12 rows, usual width | 98 | 44 | 92 | 110 | 0 |
| last 12 rows, 2 times | 98 | 84 | 172 | 204 | 0 |
| last 12 rows, 4 times | 98 | 164 | 319 | 396 | 37 |
| Luck until it thinks (early restart on) | 219 | 92 | 128 | 149 | 0 |
| trials before it, clock 40 ms | 210 | 119 | 191 | 235 | 0 |
| clock 60 | 215 | 125 | 209 | 265 | 2 |
| clock 100 | 214 | 130 | 243 | 285 | 7 |
| no clock | 211 | 148 | 369 | 479 | 29 |

Everything measured in the cloud had no clock. The user does not insist on exactly 4 a second. For whole games that settles it: no clock, as tested, and 4 times as wide at the end, at some 3.6 a second.

**For records time counts as well.** A guess, not registered: the next lock comes 250 ms after the last, or when thinking and some 100 ms for the keys are over. 100 ms fits the one offline browser game of the Trial (3.89 a second against 3.94 of Net; the guess says 3.95 against 4.00). Then Luck makes 4.00 a second now, 3.90 with a clock of 40 ms, 3.83 with 60, 3.74 with 100, 3.52 without. A round live takes some 9 s, 2 of them to start (#330), so rounds get longer by 2%, 3%, 5% and 11%. Against the 1.12 times of the chance a game that leaves 1.01 times as many hits an hour without a clock, 1.06 with 100 ms if nothing of the gain is lost, and some 1.07 with 40 ms if four fifths of it stay (#411, half the trials). The interval of the 1.12 alone is +-0.04, so the clocks between 40 and 100 cannot be told apart here. Most rounds end at lock 12, so trials early in a game cost the most time.

## Result (2027-01-01T05:44Z, `results/games.txt`)

Run 53053719786, all 28 jobs collected ([`all-in-0..27`](https://github.com/jush0147/DigKiwi/tree/a56eab071651d145a59f6cdba5802d5a57b62afe/research/batch/results)). Five of them met their 170 minutes: 94 of the 8,400 seeds are missing, 74 never begun and 20 cut off while being played. 8,306 pairs, all kept.

**The main reading passes: -0.584 [-0.711, -0.456] locks, 183.186 -> 182.603** (predicted -0.55). Halves -0.53 and -0.64, standard error 0.09 each. All below zero, and not all above -0.3: the parts do not get in each other's way.

175 or fewer: 465 -> 563, 5.6% -> 6.8%, +1.18 points [+0.49, +1.86] (predicted 5.5% -> 6.3%). 170 or fewer: 39 -> 43, no difference seen. Spread of the games 4.83 -> 4.72.

The cheap trials alone gave -0.400 as dealt, the three apart sum to -0.64 to -0.77. So the joined player has about what could be hoped for, but this test cannot say how much the two smaller parts add.

Installed nowhere yet. What the console draft plays on top of this, 4 times as wide over the last twelve rows, has its own whole games (#416) and was not played together with the rest.
