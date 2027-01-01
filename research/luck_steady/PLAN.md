# Cheap trials before Luck takes over, Opus

Joins two players: the cheap slow player of [#411](https://github.com/jush0147/DigKiwi/issues/411) from the first lock, and Luck ([#285](https://github.com/jush0147/DigKiwi/issues/285)) once a game is expected at 177 pieces or fewer. Until now Luck played like V2 Wide 48 Net before that line. `--patience 177:MS --steady MS` in the programs; `Patient::near` decides which of the two may speak. With only one of them on, the games are the old ones (four games, every lock compared).

## Question

Does it make 165 pieces likelier than Luck alone?

## Registered before any number (2026-12-31T15:00Z)

`blockfish-engine/examples/tail_whole.rs`, the guided simulation of #95 and #285 (offline: it chooses the reveals and undoes that by weights), now with each player playing from the first lock.

* Players `luck` and `both`, goal 165, judge fit `-8.370,1.8660,1.363,0.7540,0.5299`, 64 copies until the judge expects 177, no clock, 112 seeds (sha256 of "luck steady i", first 15 hex digits), 28 jobs.
* **Main: the chance at the line** (`luck:start` and `both:start`), ratio of the means, 95% by whole seeds (10,000 draws). After the line both are the same player, so what they reach there decides. Weak point: the judge must be equally right about the boards of both. It was fitted on V2 Wide 48 Net.
  * All above 1: the joined player replaces Luck in the plan for the console, after whole games and the time on the i5-1135G7. The time costs no games: a lock stays under the 250 ms of 4 PPS.
  * All below 1.05: not worth it. Otherwise reported and left open.
* Prediction: 1.09. The line comes after 59 locks and 36 rows of such games (#285), so only a third of the game changes; the boards of the good games gave +0.388% at T = 1.35 (#411), and such exams shrink to about half in whole games.
* Expected standard error 0.03: #285 had a spread of 20% a seed there.
* If the main reading passes: the same seeds played to the end with 36 copies, as a check that the gain does not vanish behind the line. Its error is about 0.17, so it can only catch a large failure.
* Seen before this was written: one trial of the program with 4 copies (seed 12, `luck` 2.8e-4 at the line, near the 2.56e-4 of #285), nothing of `both`.
* Not covered: the clock (100 ms in the console draft), the rule that leaves games early, goals other than 165.

Sent 15:04Z: run 52987105718, jobs `luck-steady-line-0..27`, commit `8493c4e7a81e95acb4f88a06c66475b7fbedf0f2`. Two trials of the program came before: 4 copies (seeds 11 and 12, `luck` only) and 2 copies (seed 13: `luck` 2.0e-4, `both` 5.5e-4, the same with one thread and with two for `luck`). They say nothing about the answer and are not counted.

## Result at the line (2027-01-01T01:18Z, `results/line.txt`)

All 28 jobs, all 112 seeds, none left out ([`luck-steady-line-0..27`](https://github.com/jush0147/DigKiwi/tree/405d5e4341f6b5113f591de58db91f65c165dd28/research/batch/results)).

**The main reading passes: the chance of 165 at the line is 1.119 times that of Luck [1.076, 1.164]** (predicted 1.09), 2.88e-4 against 2.58e-4, 85 of 112 seeds in favour. Halves of the seeds 1.10 and 1.14; without the five heaviest seeds 1.13. The line comes after 61.5 locks and 36.6 rows (Luck alone 61.1 and 36.5). Luck alone was 2.56e-4 in #285.

So the joined player goes into the plan for the console in place of Luck. Still to come, as registered: the same 112 seeds played to the end with 36 copies, and the time on the i5-1135G7. The games to the end cost some two hours a seed on four cores, so they wait until the runs in the cloud now are through; they can only catch a large failure.

## The games to the end, written down before they are sent (2027-01-01T07:24Z)

As registered: the same 112 seeds, 36 copies from the line on, no clock. One small change: a job holds one seed and one player (224 jobs), since a slow machine would not get through both within the time limit. The numbers at the line stay the same, which is a check; behind the line both players now draw the same dice, not different ones.

* Read by `read.py`, `both` against `luck`, games of at most 165 pieces, 95% by whole seeds.
* All below 1: the gain is lost behind the line, and the cheap trials leave the lucky player of the console. Otherwise the result at the line stands, with this one beside it. The error is about 0.17, so this cannot confirm the gain.
* Prediction: 1.10. Nothing of these seeds behind the line has been seen. One timing trial came before (seed 777, 8 and 4 copies, not counted): about an hour a player and seed here.
* A job that runs into the time limit loses its seed for both players, and is reported.

## Result of the games to the end (2027-01-01T20:02Z, `results/end.txt`)

All 224 jobs, all 112 seeds, no job ran into the time limit ([`luck-steady-end-{luck,both}-0..111`](https://github.com/jush0147/DigKiwi/tree/9d8b2155ca476cc8b5c19ffddd74a0ec35d3bf2c/research/batch/results)). At the line the numbers are the earlier ones (1.119 [1.076, 1.164], 85 of 112).

**Games of at most 165 pieces: 1.242 times Luck alone [1.030, 1.488]**, 1.757e-4 against 1.414e-4, 68 of 112 seeds in favour (predicted 1.10). By the registered rule the gain is not lost behind the line, and the result at the line stands with this one beside it.

* The size is uncertain. Halves of the seeds 1.20 and 1.28; without the five heaviest seeds 1.15, without the ten heaviest 1.08. Behind the line alone the ratio is 1.11 [0.93, 1.32], which is no evidence of a further gain: both are the same player there. The line, 1.12, is the better estimate.
* Offline, guided simulation with weights, no clock, no games left early, goal 165 only.
