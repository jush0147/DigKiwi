# Capped Paired-SE Adaptive World Stopping on `wide_v2_48_net` (`main` `6e063dc`)

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/adaptive-cap` (base `origin/main` @ `6e063dc6666e70b3d832d9a09db8944c9f7381cf`, includes #128 speedups)
- **Status**: Frozen before blind seed draw (`critical:correctness` open alerts = 0)
- **Scope**: Pure CPU, strict legal Next-5 + 9/3, zero weight-file changes, 100% thread-count deterministic (`threads = 1 == 3 == 4 == 8`).

---

## 1. Research Question (Extending #140)

In #140, Opus showed on single-lock proxy regret that paired-SE early stopping can cut average worlds to 16–17 (−36% time), but allowing `max_worlds = 192` caused `>250 ms` locks to jump 2.7× (50 → 137, max 0.65 s), and full-game 100L paired strength was left untested.

We test **12-world batched, capped paired-SE early stopping** (`batch = 12` matching 4-thread and 6-thread divisibility, `z = 2.5`, `tol = 15` milli-rows, active in midgame `rem > 12` only so endgame keeps full 112 worlds) on top of #128 (`main` `6e063dc`):

| Arm | Midgame Worlds | Rule | Purpose |
|---|---:|---|---|
| `fixed_48` | 48 | Stock `main` (`6e063dc`) | Baseline |
| `adapt_48` | 12..48 (step 12) | Paired-SE `z=2.5, tol=15` | Speed-first with **guaranteed `<= 48` cap** (no tail blow-up) |
| `adapt_96` | 12..96 (step 12) | Paired-SE `z=2.5, tol=15` | Reallocates saved worlds to close/pivotal locks (up to 96) |

---

## 2. Frozen Blind Protocol (`N = 64` Brand-New OS-Random 64-Bit Seeds)

1. **Part A — 4-Thread Real-Time Latency & Tail Benchmark (`seeds[0..16]`, 16 seeds × 3 arms = 48 games, ~2,950 locks/arm)**:
   - Rotated arm order per seed (`(0,1,2)`, `(1,2,0)`, `(2,0,1)`) on idle 4 cores (`--threads 4 --trace`).
   - Primary speed criteria:
     - `adapt_48` vs `fixed_48`: paired wall-clock `%` diff 95% CI upper bound `< -30%`, and `>250 ms` rate `<= fixed_48` (no tail regression).
     - `adapt_96` vs `fixed_48`: report paired wall-clock `%` diff, `p95`, `p99`, `max`, and `>250 ms` rate.
2. **Part B — Full-Game 100L Paired Strength Check (`seeds[0..64]`, 64 seeds × 3 arms = 192 full games)**:
   - Seeds `[16..64]` executed with 4 parallel 1-thread workers (100% bit-for-bit identical to 4-thread decisions, verified on dev seed 1001: 187/187 locks identical).
   - Paired mean piece differences (`adapt_48 - fixed_48`, `adapt_96 - fixed_48`, `adapt_96 - adapt_48`) with 95% bootstrap CIs (10,000 resamples, fixed seed `20261224`).
   - **Honest power note**: At `N = 64`, paired SE is ~0.5–0.7 pieces, so this test detects large (`>= 1.2` piece) regressions or gains cleanly, while sub-`0.3`-piece parity requires larger batch confirmation (`N >= 1,000`).
