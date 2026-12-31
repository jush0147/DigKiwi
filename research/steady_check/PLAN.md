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

## Result of 1, boards of the games that go well (`results/good-games.txt`, picks `results/choices.tsv.gz`)

All 4,646 boards with a choice, four draws each, none left out. **The main reading passes: +0.388% [+0.248, +0.524] of the pace at T = 1.35** over V2 Wide 48 Net (predicted +0.25%), halves of the seeds +0.452% and +0.323%. T = 0: +0.443% [+0.339, +0.549] (predicted +0.40%). So what it saves is not only on ordinary boards: it should make records likelier too.

| Less V2 Wide 48 Net | T = 0 | T = 1.35 (165) | T = 1.67 (156) |
|---|---:|---:|---:|
| Cheap slow player | +0.443% [+0.339, +0.549] | +0.388% [+0.248, +0.524] | +0.379% [+0.221, +0.529] |
| Luck (flattered: fitted on such boards) | +0.712% [+0.562, +0.862] | +0.739% [+0.540, +0.936] | +0.745% [+0.523, +0.965] |

* Against Luck -0.350% [-0.501, -0.197] at T = 1.35: on these boards Luck stays ahead (predicted -0.4%).
* If every lock of a game were like these, +0.388% would make 165 1.48 [1.28, 1.70] times as likely. The same sum says 2.11 for Luck, whose whole games gave 1.57 [1.26, 1.95] (#285), so take well under 1.48.
* The cheap player starts from the word this exam was made with, which costs a little (`first minus net` -0.109% [-0.242, +0.019] at T = 1.35). Against that start it wins +0.497% [+0.313, +0.686].
* The scorer had a variable overwritten and stopped before any number of the cheap player; mended, nothing else changed.

Luck thinks only once a game is expected at 177 or fewer. Before that it plays like V2 Wide 48 Net. The two fit together: this player first, Luck behind the line. Not tried yet.

## Half as many trials (not registered, for the i5-1135G7)

At most 40 trials a decision instead of 80, the same boards and four draws: 15.1 trials a board with a choice instead of 23.0, and +0.308% [+0.184, +0.431] at T = 1.35, +0.341% [+0.242, +0.441] at T = 0 (`results/good-games-cap40.txt`). About four fifths of the gain stays, so a clock that cuts trials on a slower computer should not cost much. The two were not compared directly.

Time on four cloud cores, six games each (seeds 101 to 106), four threads, whole decision: V2 Wide 48 Net 65 ms a lock, longest 124; the cheap player without a clock 94, longest 381, 3.0% over 250; with no new round after 100 ms 87, longest 221. The i5-1135G7 is not measured.
