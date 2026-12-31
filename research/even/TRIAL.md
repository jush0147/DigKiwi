# Plan (Opus): evenly spread futures inside the Trial

Written 2026-12-31, committed 05:40Z, before any price was looked at. (The first version said 05:45Z, which was a guess at the clock.)

The Trial (#284, in the console as V2 Wide 48 Trial) plays its two best first locks on for two more locks in 16 imagined futures when they are less than 0.25 rows apart. In each of these it draws 6 futures for each lock played on and 8 to settle the end. It deals the first unseen piece evenly and draws the rest, like V2 Wide did. Sixteen is few, and #212 found that the choice between close locks is mostly lost in noise. So the same change as in #400 may help more here, again at no cost in time.

Exam of #212 (3,206 boards, 2,422 with a choice), 48 draws of all futures a board. Players, all with 48 futures and the net:
* t0: the Trial as it is on main (checked: the same lock on 121 of 121 boards with the usual draw).
* t1: its main search spread evenly (`--even`).
* t3: also the 16 futures of the trial.
* t7: also the 6 and the 8.

Main: t7 - t0, percent of the pace, 95% by whole walks. Above zero: better, worth whole games. Otherwise the estimate is reported. Also: t1 - t0, t3 - t1, t7 - t3.
Predictions: t7 - t0 +0.12%; t1 - t0 +0.04%; t3 - t1 +0.06%; t7 - t3 +0.02%.

## Result (2026-12-31, 08:10Z)

All 14 jobs finished ([run](https://github.com/jush0147/DigKiwi/actions/runs/52910253863)), 2,422 of 2,422 boards, none left out. Raw lines: `results/trial-picks.tsv.gz`; `python3 research/even/exam.py FILE` (unpacked) prints `results/trial.txt`.

| | saves, % of the pace [95%] | predicted |
|---|---:|---:|
| **t7 - t0, all of the Trial's draws spread (main)** | **+0.070 [+0.037, +0.104]** | +0.12 |
| t1 - t0, the main search only (what `--even` does) | +0.047 [+0.024, +0.072] | +0.04 |
| t3 - t1, also the 16 futures of the trial | +0.023 [-0.003, +0.049] | +0.06 |
| t7 - t3, also the 6 and the 8 | -0.000 [-0.014, +0.014] | +0.02 |

* By the rule: better. It is about 0.13 locks per 100 rows on the exam; whole games kept a third to a half of such gains before (#367).
* Two thirds of it come from the main search, which `--even` already does. Spreading the Trial's own futures adds 0.02, 0.05 at most, not told apart from zero, and the 6 and 8 add nothing. So the clean version needs no more code.
* No cost in time: 530, 519, 522 and 517 ms a lock (one thread, four at a time).
* I expected more from the 16 futures, because 16 is few. The first unseen piece was dealt evenly already, and that seems to be most of what there is.
* Whole games of t7 against t0 are not run: seeing 0.1 locks takes some 30,000 pairs, seeing 0.05 four times that.
