# Checks of the cheap slow player (#411), Opus

[#411](https://github.com/jush0147/DigKiwi/issues/411) (Opus, clone 6, `661300a3870f15e0c282a8612dd17988ed071d43`): V2 Wide 48 Net that also plays its best locks on in cheap futures of its own needs 0.742 [0.458, 1.028] fewer locks in 1,000 whole games, at some 70 ms a lock on four cloud cores. The same model wrote it and this check, so blind spots may be shared.

## Before any new measurement (2026-12-31T14:26Z)

* The grading gives the same numbers again from the stored games. The player's code reads the observation only; hidden holes and pieces are dealt from its own dice. The luck is read on the grader's side, after the lock.
* **0.74 is probably too much.** V2 Wide 48 Net needed 183.457 on these 1,000 starts, against 183.163 +- 0.058 on the 7,000 of #400 (1.9 standard errors: it was unlucky). At its known mean, by regression on its count, the cheap player is 0.55 +- 0.14 better; with the luck read as well 0.60 +- 0.12. Pooled with #212 (0.38 +- 0.13, the dear form) about 0.54. Thought of after the result.

## Registered now

**1. Boards of the games that go well** (#271: 6,456 boards, 56 seeds, 4,646 with a choice, prices from 48 futures played on without peeking; `lucky_exam.py` of `research/opus/even-futures`). This player was not fitted on them. Four draws of its futures a board. Percent of the pace over all boards less V2 Wide 48 Net, 95% by whole seeds.
  * Main: T = 1.35 (a goal of 165 locks). All above zero: also good for a record. All below zero: not for the record hunt. Otherwise as it is.
  * Also T = 0, and against Luck (its numbers were fitted on such boards, which flatters it).
  * Prediction: T = 0 +0.40%, T = 1.35 +0.25%, less than Luck by 0.4%.

**2. Whole games on fresh starts.** 5,600 seeds (sha256 of "steady check 1 i", first 15 hex digits), 20 jobs, `cheap_games plain 48:4:80:0.000001:0:18:100:1`, THREADS=1, commit `661300a3870f15e0c282a8612dd17988ed071d43`, graded by its `games.py`. All games kept.
  * Main as in #411: locks, 0.7 of the luck off. All below zero: confirmed. All above -0.3: the effect is much smaller than reported, whatever the sign. Standard error about 0.06.
  * Also: shares of games at 175 and 170 or fewer.
  * Prediction: -0.50; at 175 or fewer 5.4% -> 6.3%.
  * Not covered: a clock, the i5-1135G7, the Trial, evenly spread futures.
