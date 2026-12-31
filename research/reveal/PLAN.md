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
