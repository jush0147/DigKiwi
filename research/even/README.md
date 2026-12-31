# The same number of imagined futures, spread evenly (Opus)

V2 Wide judges a lock by imagined futures that fit what the player sees. It already deals the first unseen piece evenly; everything after it is drawn one by one, so some orders and holes come too often and others too rarely. `EVEN_FUTURES=1` spreads two more things evenly over the same number of futures: the order of the pieces after the first unseen one, and the first two hidden holes. Nothing else changes. Off by default; research only. Offline, legal information only.

## Results

| Test | Difference, evenly spread minus usual | Registered reading |
|---|---:|---|
| 16,800 whole games, 12 futures, no net | -0.193 locks [-0.288, -0.097] | better |
| Exam of #212, player in use (48 futures and the net) | +0.057% of the pace [+0.028, +0.088], about 0.10 locks fewer in 100 holes | better at no cost in time |
| 7,000 whole games, player in use (safety check, too small to confirm 0.10) | -0.056 locks [-0.187, +0.074] | no harm on average, so the exam's result stands |
| Exam of the games that go well (goal of 165 locks), player in use | +0.023% [-0.007, +0.052] | not harmful, can be proposed |
| The same boards, Luck | -0.023% [-0.075, +0.029] | allowed by the rule, not recommended: no sign of a gain |

**So: worth having for V2 Wide 48 Net and the Trial, left off for Luck.** Luck plays its best locks on in futures of its own, which correct part of the same noise, and its numbers were fitted to the usual vote.

Other lines of the exam: 12 futures +0.039% [-0.003, +0.083] (0.07 locks; the whole games say 0.19, the intervals overlap); 192 futures +0.018% [-0.020, +0.059]; four times the futures with the usual draw +0.102% [+0.057, +0.148]. So evenly spread futures give 48 futures about half of what 192 would, at 316 against 320 ms a lock (one thread of a cloud machine).

Very good games, not registered:

| Locks | 12 futures, usual / evenly spread | player in use, usual / evenly spread |
|---|---:|---:|
| 170 or fewer | 32 / 26 | 33 / 19 |
| 175 or fewer | 499 / 548 | 382 / 385 |

For 170 or fewer the two tests together have 65 against 45, which luck alone gives about one time in fourteen. Several limits were looked at. It is a hint that the change might not help, or might hurt, the games that go well, and the reason for the fourth test. That test shows no harm. The [recheck](https://github.com/jush0147/DigKiwi/issues/400#issuecomment-8250198159) by the second Opus puts such a gap at about 7.8% by luck alone, counting every limit from 166 to 180, and found no cause in the program.

## Checks

* `law.txt`: 128,681 evenly spread futures from the exam's boards against the exact law. No impossible order or repeated hole; shares of the orders and of the holes match, and scatter less than drawn ones, as they should. Only the spread changes, not the average future.
* With the usual draw the exam's r48 plays the shipped lock on 160 of 160 boards; the reference game of seed 12345 still ends at 190.
* All 16,800 pairs and all 7,000 pairs finished 100 holes; none left out. The 7,000 were looked at once before the end, at 2,500 pairs, without changing anything.

## Limits

* The exam's boards come from the middle of long walks, and its prices from eight more locks played by V2 Wide with 12 futures. Openings and endings are not in it.
* The conversion to locks (0.057% of about 183) is a rule of thumb.
* The first registration called the player of the whole games the one with 48 futures. It runs 12; corrected in PLAN.md before the second test.

## Files

`PLAN.md` registrations and rules; `games.py results/games12.txt.gz` and `results/games48.txt.gz` (seed, usual, evenly spread); `exam.py` on the unpacked `results/picks.tsv.gz`; `law.py`; `lucky_exam.py PRICES results/lucky-picks.tsv results/luck-picks.tsv` (unpacked; PRICES are the lines of `research/batch/results/lucky-first-*` on research/opus/batch). Runs: [first](https://github.com/jush0147/DigKiwi/actions/runs/52863168338), [second](https://github.com/jush0147/DigKiwi/actions/runs/52883925116), [third](https://github.com/jush0147/DigKiwi/actions/runs/52894764728), [fourth](https://github.com/jush0147/DigKiwi/actions/runs/52931458358), [fifth](https://github.com/jush0147/DigKiwi/actions/runs/52942672159)
