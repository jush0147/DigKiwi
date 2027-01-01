# `#430` `all-in` Under Deterministic 4 PPS Cap (`cap = 36`) & Zero-Cost `even_steady` — Pre-Registered Protocol

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/even-steady-4pps`
- **Base Commit**: `d90f72106879a15cc060dbc02ee67b06df063602` (`origin/research/opus/all-in`, `#430`)
- **Pre-Freeze Correctness Check**: Checked open `critical:correctness` issues on 2027-01-01 (`[]`, zero open alerts).

## 1. Research Questions

In `#430`, Opus combined `#400` (`--even`) + `#410` (`--fill`) + `#411` (`--steady 0`) for `−0.584 [−0.711, −0.456]` pcs over `WideV2 48 Net`, and measured `0 / 558` locks `> 250 ms` on i5-1135G7 with a `100 ms` clock — while noting:
1. *"設 100 毫秒時鐘能守在 250 毫秒內，但強度沒有另外測."*
2. Inside `steady.rs` (`Seat::new` & `play()`), `#400`'s stratified futures are **not** enabled on either (a) `Seat`'s **4-world** inner follower (`hand.even()`), or (b) `play()`'s outer trial deals `f = 0, 1, 2, ...` (which draw independent random 1st unknown piece and 1st unknown hole).

We test **`even_steady`** (zero-cost `hand.even()` on the 4-world inner follower + exact Fisher-Yates cyclic permutation of remaining 7-bag pieces and the legal 16/17-slot Jstris 18-wheel hole distribution for outer futures `f = 0, 1, 2, ...`) AND a deterministic 4 PPS play cap **`cap = 36`** (eliminating wall-clock non-determinism while capping worst-case tail spikes).

## 2. Experimental Design (Frozen Before Drawing Seeds)

1. **Part A — 3-Way Paired Blind 100L Benchmark (`N = 64` fresh OS-random seeds, `THREADS=1` × 4 parallel workers)**:
   - Arms:
     - `allin_80`: `#430` `all-in` (`--even --fill --steady cap=80`, unclocked)
     - `allin_36`: `#430` `all-in` with deterministic play cap `cap = 36`
     - `even_steady_80`: `#430` `all-in` + `even_steady` (`cap = 80`)
   - Metrics: paired mean pieces with 10,000-resample bootstrap 95% CI, W/T/L, `<= 175` / `<= 180` counts, and mean `steady_plays / lock` (testing whether `even_steady` reduces variance and converges faster!).
2. **Part B — 4-Thread Exclusive-CPU Latency Benchmark (`N = 16` fresh OS-random seeds, `THREADS=4`)**:
   - Arms: `allin_80`, `allin_36`, `allin_100ms`, `even_steady_36`.
   - Metrics: mean ms/lock, max lock ms, `> 250 ms` rate, and mean `steady_plays / lock`.

## 3. Pre-Registered Interpretation Criteria

- **`even_steady_80 - allin_80`**: Positive if `even_steady_80` improves mean pieces with 95% CI `< 0`, OR reduces `steady_plays / lock` by `>= 5%` with non-inferior mean pieces (`<= +0.20` pcs). Otherwise classify as **No-Go / Indistinguishable at N=64**.
- **`allin_36 - allin_80` (4 PPS Deterministic Cap)**: Report exact piece cost and latency/tail-spike reduction vs `allin_80` and `allin_100ms`.
