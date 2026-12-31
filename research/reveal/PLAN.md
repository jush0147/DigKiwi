# Fill up first or dig first? (Opus)

The user's idea, 2026-12-31: often a lock that digs and one that does not can be played in either order with the same board after both. A lock that clears nothing fills the garbage up to nine rows at once, so played first it shows new holes one lock earlier. The player in use often digs first. Would filling up first be better?

Known before: [#302](https://github.com/jush0147/DigKiwi/issues/302) (Astra 1) has one board where the same two locks give 44/54 one way and 33/54 the other, and found that always filling up first is worse than always digging first; [#268](https://github.com/jush0147/DigKiwi/issues/268) (Astra 2) and [#313](https://github.com/jush0147/DigKiwi/issues/313) (Astra 1) have more such boards; [#12](https://github.com/jush0147/DigKiwi/issues/12) (Gemini) said that a search over imagined futures, which knows every hidden hole, puts no value on seeing one early. Nobody has priced it for V2 Wide.

## Found on old exams (2026-12-31T10:00Z, not registered, `explore/`)

The exam of #212 (2,422 boards with a choice) and that of the games that go well (#271, 4,646 boards) hold prices of first locks played on without peeking. Where V2 Wide's word for the best locks of both kinds is within 0.1 rows, digging first costs more than its word says by (rows, 95% by walks):

| Rows of garbage in view | #212 | Games that go well |
|---|---:|---:|
| 3 to 5 | +0.095 [+0.037, +0.156] | +0.055 [+0.030, +0.083] |
| 6 | +0.055 [+0.022, +0.089] | +0.026 [+0.011, +0.042] |
| 7 | +0.015 [-0.006, +0.037] | +0.007 [-0.007, +0.021] |
| 8 | +0.008 [-0.015, +0.032] | +0.004 [-0.006, +0.015] |
| 9, nothing to reveal | +0.003 [-0.011, +0.016] | +0.003 [-0.009, +0.014] |

So the idea looks right, and the more rows are revealed the more it is worth. As a rule (fill up first when it is at most so far behind) it would give about +0.05% to +0.11% of the pace on both, but it was thought of after a look at the first of the two, and its size chosen after both.

## Test on fresh boards (registered 2026-12-31T10:08Z, before any of them)

56 fresh seeds (sha256 of "reveal first 1 i"), endless garbage. V2 Wide 48 Net walks. Wherever its best lock that clears nothing (F) is 0.1 rows ahead to 0.2 rows behind its best lock that clears a row (D), both are played on in the same 24 futures by V2 Wide with 12 futures and the net for eight more locks, seeing no more than a player. Boards that show nine rows already are taken one time in three: a control, since nothing can be revealed there. 100 minutes a seed. `blockfish-engine/examples/reveal.rs`, scored by `exam.py`; both written and tried on two dozen pairs before this.

* Rule, fixed now: play F instead of D when F is at most 0.07 rows behind with 3 to 5 rows in view, 0.04 with 6, 0.01 with 7. Ties the player already gives to F do not count.
* Main: percent of the pace the rule saves over all locks walked, T = 0, 95% by whole seeds. All above zero: worth whole games. All below +0.03%: dropped. Otherwise reported as it is.
* Also: the same at T = 1.35 (goal of 165 locks), exact ties by rows in view (the user's question), those where only the order differs, and the best bonus chosen on one half of the seeds and priced on the other.
* Predictions: rule +0.09% (T = 0) and +0.07% (T = 1.35); exact ties: digging first costs +0.06 rows more at 3 to 5, +0.03 at 6, 0 at 7 and 8, and -0.01 at 9.

Exam gains have shrunk to a third or a half in whole games before (#367, #284, #212), so a pass is not yet a better player.

## Luck already does it (2026-12-31T12:25Z, not registered, before the result of the test above; `explore/luckfill.py`)

Luck (#285) plays its best locks on in futures of its own where the holes stay hidden, so it can feel what an early look is worth. On the 4,646 boards of the games that go well, where the best lock of either kind is within 0.1 rows by V2 Wide's word, it clears nothing first in 58% with three to five rows in view and 45% with six; V2 Wide 48 Net in 32% and 26%.

| The rule above put on top of | Changed boards of 6,456 | T = 0 | T = 1.35 |
|---|---:|---:|---:|
| V2 Wide 48 Net | 211 | +0.111% [+0.035, +0.190] | +0.083% [-0.000, +0.170] |
| Luck | 163 | -0.086% [-0.142, -0.030] | -0.085% [-0.150, -0.021] |

So the rule is for Net (and perhaps the Trial, not looked at), never for Luck: where Luck still digs first it is mostly right. Luck's numbers were fitted to prices of these boards, which flatters it, and the rule was chosen on them too, which flatters the first line.

## Result of the test on fresh boards (run 52945304607, 56 of 56 seeds, none left out; `results/fresh.txt`)

58,569 locks walked, 8,747 pairs. **The rule passes: +0.088% [+0.054, +0.120] of the pace, all above zero**, as predicted (+0.09%). At T = 1.35 +0.062% [+0.031, +0.095] (predicted +0.07%). Halves of the seeds +0.063% and +0.112%. It changes 2.1% of the locks and saves 0.022 rows [0.014, 0.031] on each of those. A bonus chosen on one half of the seeds and priced on the other: +0.076% [+0.036, +0.116].

Exact ties where only the order differs, digging first costs more by (rows):

| Rows in view | Ties per 1,000 locks | V2 Wide digs first | T = 0 | T = 1.35 | Predicted |
|---|---:|---:|---:|---:|---:|
| 3 to 5 | 1.8 | 61 of 108 | +0.074 [+0.042, +0.109] | +0.063 [+0.035, +0.092] | +0.06 |
| 6 | 3.2 | 119 of 189 | +0.009 [-0.008, +0.026] | +0.025 [+0.010, +0.042] | +0.03 |
| 7 | 5.4 | 208 of 319 | +0.003 [-0.008, +0.015] | +0.003 [-0.004, +0.010] | 0 |
| 8 | 9.3 | 381 of 546 | -0.004 [-0.011, +0.003] | -0.002 [-0.008, +0.004] | 0 |
| 9, nothing to reveal | 11.4 | 104 of 223 | -0.013 [-0.023, -0.004] | -0.017 [-0.026, -0.009] | -0.01 |

Nearly all of the gain is at three to five rows (+0.072% of the +0.088%). The parts at six (+0.013% [-0.001, +0.027]) and seven rows (+0.003% [-0.009, +0.015]) do not stand by themselves at T = 0. This split and the one by rows were not registered.

## Whole games (registered 2026-12-31T13:29Z, before any of them)

50,400 fresh seeds (sha256 of "fill first 1 i"), each played with and without the rule, evenly spread futures in both, `--strategy wide_v2` (12 futures, no net: what 50,000 pairs can be paid for), commit `a084ac3d33808d07bf50568153ae7e38971d1b1b` of `research/opus/reveal-games`, `FILL_FIRST=.07,.04,.01`. 42 jobs. All games kept, 95% by pairs. With 6.3 locks of spread a pair the standard error is about 0.028.

* Main: mean locks with the rule less without. All below zero: it goes to V2 Wide 48 Net along with the evenly spread futures. All above zero: dropped. Otherwise reported as it is and left out of the player: it is not worth a setting that cannot be seen in 50,000 games.
* Also: games of 172 or fewer.
* Prediction: -0.06 (the exam says 0.16 locks a game; a third to a half is what is usually left).
* Not covered: the rule was priced with 48 futures and the net, these games have 12 without. Luck is not to use it (above), the Trial was not looked at.

## Result of the whole games (2026-12-31T22:30Z; `games.py`, `results/games.txt`)

Run 52973428232, all 42 jobs and all 50,400 registered seeds, none left out ([`fill-game-0..41`](https://github.com/jush0147/DigKiwi/tree/5e7728c0abe0eca148ec2a239e92e9cd1723d29f/research/batch/results)).

**The rule passes: -0.114 locks a game [-0.149, -0.078]**, 184.783 -> 184.669 (predicted -0.06, so I was too low by three standard errors). By the registration it goes to V2 Wide 48 Net along with the evenly spread futures.

* The same count in 45.7% of the pairs, which is why the standard error is 0.018 and not the 0.028 I had reckoned with.
* Halves of the seeds -0.069 +- 0.025 and -0.158 +- 0.026: both below zero, further apart than usual (2.5 standard errors).
* Games of 172 or fewer 355 -> 356, change +0.2 in 10,000 [-6.9, +7.3]. Not registered: 170 or fewer 105 -> 104, 175 or fewer 1,590 -> 1,690 (+20 in 10,000 [+5, +35]). So it helps the mean and the fairly good games; at the lengths that matter for a record nothing is seen, and nothing large is ruled out.
* Of the 0.16 locks a game that the exam promised about 70% is left, more than the usual third to a half.
* Still not covered: 48 futures with the net, together with the cheap trials of #411, the Trial, the i5-1135G7 (it costs no time: one comparison a lock).
