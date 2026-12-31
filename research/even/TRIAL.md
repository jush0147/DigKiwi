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
