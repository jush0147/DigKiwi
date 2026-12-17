# DigKiwi v0.2 paired release check

[Overview](../../README.md) · [Protocol](PLAN.md) · [Draw](results/draw.json) · [Paired games](results/paired.csv) · [Summary](results/summary.json) · [Physics](results/physics.json) · [Trace hashes](results/hashes.json)

## What was compared

We froze the [implementation and protocol](https://github.com/jush0147/DigKiwi/commit/12642c4a4323fd32dacda5e6d91dda66721c98c5) locally, then drew ten 64-bit seeds from the operating system. There is no independent timestamp for the draw. Each seed went to every player in a fresh process with the same CPU binary. There was no screening, replacement or tuning. We disabled Bound and continued to a finish, failure or 300 locks. The 159-piece Flux game and legacy BC-4 replay are separate regression fixtures.

The simulator used [Neon’s corrections](../neon_baseline/README.md), 180° rotations, 3/9 refill, rounded non-repeating garbage holes, independent PCG streams and first-bag SZ/ZS rejection. Pairing fixes the piece and hole streams. Hold choices and line clears can change when each player sees the next piece or hole. The policy receives only the [public observation](../../docs/decision.md).

BC-4 retains its original model and H8/B28, 16-world search. It uses the corrected rules, exact MLP pruning and a per-decision landing cache. Flux keeps its original table and H10/B36 fallback. Kite and Tilt use that same table and retain their original continuation scoring and 161-lock objective. No weights were retrained.

## Ten matched starts

Every player finished every game. Each had **0/10** finishes within 161 pieces. The following counts are paired by draw index. Fewer, equal and more refer to total locks compared with BC-4 on the same seed.

| Player | Mean locks | Median | Range | Mean digs at 161 | Fewer / equal / more | Mean extra locks vs BC-4 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| BC-4 | 184.1 | 184.0 | 178–191 | 86.2 | — | — |
| Flux | 192.0 | 193.5 | 182–202 | 82.5 | 1 / 0 / 9 | +7.9 |
| Kite | 187.0 | 185.5 | 180–203 | 86.5 | 4 / 0 / 6 | +2.9 |
| Tilt | 187.2 | 187.0 | 180–196 | 85.2 | 4 / 0 / 6 | +3.1 |

BC-4 used the fewest pieces on average. Kite dug 0.3 more rows on average at lock 161 but used fewer pieces overall on just four paired starts. The two metrics reward different behavior. Ten paired starts cannot establish a reliable ranking for rare finishes. BC-4 remains the default for continuity.

## Decision latency through lock 161

| Player | Median | P95 | P99 | Over 250 ms |
| --- | ---: | ---: | ---: | ---: |
| BC-4 | 3,633.49 ms | 8,649.89 ms | 11,182.53 ms | 1,604/1,610 |
| Flux | 1.53 ms | 22.40 ms | 34.16 ms | 0/1,610 |
| Kite | 10.38 ms | 19.71 ms | 29.26 ms | 0/1,610 |
| Tilt | 6.40 ms | 16.07 ms | 47.40 ms | 0/1,610 |

An independent replay of all 6,440 locks through the cutoff reported zero ignored inputs and zero landing mismatches.

Times cover only the decision call through lock 161. Linux x86-64, Intel Xeon Platinum 8573C, four CPU cores of quota, Rust 1.100.1 and `-C target-cpu=native`. Up to four games ran concurrently. Builds and other verification jobs shared the machine for part of the run. Player groups ran in order, so load differed. Treat timings as a deployment warning. They cannot resolve small speed differences or predict Windows latency. After lock 161, the finish-length metric includes the original strategies’ behavior beyond their intended target.

## Time budget

For each player, we replayed the first five starts and then the last five starts as two independent 180-second sessions. Each start costs 3 seconds. Each lock costs the greater of 250 ms and the measured decision time plus 40 ms for observation and 5 ms per input. A run ends at 161 locks or earlier on a terminal outcome, timeout or optional Bound certificate. Bound is evaluated from the state **before** each move. The underlying trajectories were retained even when the simulated controller would have stopped.

All combinations scored **0/2 successful sessions**. BC-4 ran out of time during its first start in each session. Flux, Kite and Tilt each reached four starts per session with no stop rule and five with Bound. All five ended with a certificate in each Bound session. No success probability can be inferred from this difference in starts alone.

## Reproduce

Use Python 3.10 or later from the repository root. The saved JSON Lines files are gzip-compressed. Their names contain the zero-based index in the draw and the player name. Keep seeds as text when importing CSV. The following analysis only reads the evidence.

```sh
work=$(mktemp -d)
d=research/release_02
python3 -B "$d/analyze.py" "$d/results" "$work/tables"
for f in paired.csv hashes.json summary.json; do cmp "$work/tables/$f" "$d/results/$f"; done
```

For a full rerun, reuse the draw and preserve the original files. BC-4 can take many minutes per game. Compilers and CPU features can affect tie breaking. The comparison ignores timing and checks the outcome and per-lock state, bound, landing and input path.

```sh
export CARGO_TARGET_DIR="$work/build"
RUSTFLAGS="-C target-cpu=native" cargo build --release --locked -p blockfish --features decision,block-stacker --bin digkiwi-play
python3 -B "$d/collect.py" "$work/build/release/digkiwi-play" "$work/games" --draw "$d/results/draw.json"
python3 -B "$d/analyze.py" "$work/games" "$work/recomputed" --compare "$d/results"
```

See [independent physics verification](../../docs/testing.md#independent-physics-and-rules) for the pinned replay model and `--independent` procedure. The independent check uses recorded inputs and external piece geometry through lock 161. The later portion of each game is covered by the local simulator.

## Compatibility controls

* The original `102015` BC-4 game finishes in 168 locks with 156 total lines. Applying the new finesse solver to the old CLI changed 110 of its 168 input sequences. The isolated v0.1 path reproduced all 168 move objects exactly. Its historical I kick, spawn search, path ordering, refill and RNG rules are confined to that compatibility workflow. The release decision interface uses the corrected rules.
* In the original `uniform` setting, the historical Flux Runner and the new player both finished seed `15818451016100473251` in 159 locks. Neon’s version uses 729 inputs. All boards and placements agree with the [1,011-input original](../flux/evidence/159.tsv). The [fixture check](regression.py) also compares all 161 turns of Flux, Kite and Tilt on archived start 0 and the corrected Tilt high-board case on start 92.
* The unmodified Chinese reports document their own environments. The [original budget study](../bounded/README.md), the [900-game corrected regression](../neon_baseline/README.md) and this ten-seed check must be analyzed separately.
