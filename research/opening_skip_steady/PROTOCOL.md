# Skipping `steady` Trials in Opening Locks (`min_locked = 12 / 20`) for 4 PPS 5-Second Record Hunting — Pre-Registered Protocol

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/opening-skip-steady`
- **Base Commit**: `d90f72106879a15cc060dbc02ee67b06df063602` (`origin/research/opus/all-in`, `#430`)
- **Pre-Freeze Correctness Check**: Checked open `critical:correctness` issues on 2027-01-01 (`[]`, zero open alerts).

## 1. Motivation & Hypothesis

In `#430` (`allin/PLAN.md`), Opus noted that under early-leave record hunting, *"Most rounds end at lock 12, so trials early in a game cost the most time"*, cutting the net hourly record-hunting gain of `steady` trials from `1.12×` per game down to `1.01–1.07×` per hour. Meanwhile, `#398` Part A showed that opening locks `1..11` have essentially zero Next-5 blunder pool (`−0.0033 [−0.0108, +0.0026]` r/choice).

**Hypothesis**: Setting `min_locked = 12` (skipping `steady` trials during locks `0..11`, running pure `WideV2 48 Net + --even + --fill` at full 4.00 PPS during the opening screening window) eliminates almost all trial time wasted on aborted games (~80%+ of rounds under the 5-second restart floor) at negligible full-game piece cost (`~0.0` pcs).

## 2. Experimental Design (Frozen Before Drawing Seeds)

1. **Part A — Real 5-Second Record-Hunting Early-Leave Benchmark (`N = 256` fresh OS-random seeds, `leave(165, 4.0, 5.0)`, `THREADS=1` × 4 workers)**:
   - Arms: `skip0_c36` (`min_locked = 0`), `skip12_c36` (`min_locked = 12`), `skip20_c36` (`min_locked = 20`).
   - Metrics: fraction of games aborted (`status == "left"`), mean locks per aborted round, steady plays spent on aborted rounds vs kept rounds, and exact share of total record-hunt steady compute saved!
2. **Part B — 4-Thread Exclusive-CPU Round-Time Benchmark (`N = 32` fresh OS-random seeds, `leave(165, 4.0, 5.0)`, `THREADS=4`)**:
   - Arms: `skip0_100ms` (`min_locked = 0, ms = 100`) vs `skip12_100ms` (`min_locked = 12, ms = 100`).
   - Metrics: mean opening-12 wall-clock ms/lock, mean total wall-clock seconds per round, and `> 250 ms` lock rate during locks `0..11`.
3. **Part C — Full-100L Piece-Cost Audit (`N = 64` fresh OS-random seeds, NO early-leave, `cap = 36`)**:
   - Arms: `skip0_c36`, `skip12_c36`, `skip20_c36`.
   - Metrics: paired piece difference (`skip12 - skip0`, `skip20 - skip0`) with 10,000-resample bootstrap 95% CI, exact fraction of games with **identical hash** (`skip12 == skip0`, zero move divergence in locks `0..11`), and total steady plays saved.

## 3. Pre-Registered Interpretation Criteria

- **Go (Recommended for 4 PPS Record-Hunting)**: `skip12` cuts steady plays on aborted 5s-leave rounds by `>= 80%`, reduces opening-12 wall-clock time on `THREADS=4` by `>= 25%`, AND shows no measurable full-game piece penalty (upper 95% CI of `skip12 - skip0` `< +0.50` pcs, or point estimate `<= +0.15` pcs).
- **No-Go**: If `skip12` causes a statistically significant full-game piece penalty (lower 95% CI `> 0`) OR saves `< 15%` opening-12 wall-clock time.
