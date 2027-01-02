# Research Protocol: Unbiased Guided SMC Rare-Tail Evaluation (`<=165` / `<=164..161`) of 4 PPS `Cheap Luck` (`#451 CHEAP_NEAR`) vs `#430 all-in Net`

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/tail-cheap-luck-165`
- **Base Commit**: `16e21a8f0e7ec3b3e41afc00517658c35beebdcb` (`#451` `research/neon/cheap-patient-refit`, built on `#430 all-in` `d90f7210`)
- **Open `critical:correctness` Alerts Checked**: `0` (verified via `gh issue list --label critical:correctness --state open` before freeze)
- **Game Boundaries**: Offline Jstris 100L, pure CPU, strict Next-5 public observations only for all players, 4 PPS (`250 ms/lock`) live deployment budget. Offline guiding (`Guide::forecast`) affects ONLY reveal proposals and cancels identically via exact importance weights.

## 1. Research Question & Motivation
- In `#285` Step 11, `USUAL Luck` (`net.bin` `Patient`, `T=1.35`, `line=177`) beat **old plain `V2 Wide 48 Net`** (no `steady`, no `even`, no `fill`) by **`1.57× [1.26, 1.95]`** on `P(<=165)` (`1.05e-4 -> 1.65e-4`), at a heavy speed cost (`0.92–2.5 s/lock`, violating 4 PPS).
- Since `#430` (`origin/main` `80c11d53`), `V2 Wide 48 Net` (`all-in`: `even + fill + steady`) ALREADY includes `lite.bin` trials (`-0.584` pcs on average, which in the `<=165` tail corresponds to `~1.6×` on its own!). Meanwhile, `#450`/`#451` created **15× faster `Cheap Patient` (`lite.bin`, refitted `CHEAP_NEAR`, `T=1.35`)** that runs in strict 4 PPS (`73.9 ms/lock`, `max 223 ms`, `0.00% >250ms`), **but** naive `N=128` 100L games could not measure `<=165` (`~1 in 6,000` games).
- **Two Unanswered Questions**:
  1. What is the **true unbiased full-game `P(<=165)`** (and `<=164..161`) of the NEW `#430 all-in Net` (`even + fill + steady`)? (First-ever unbiased rare-tail measurement of `#430 all-in`!)
  2. On top of `#430 all-in`, does switching after `expected <= 177` from `#411 Steady` (mean objective) to **`#451 Cheap Luck` (`CHEAP_NEAR`, `T=1.35` exponential-tilt objective, strict 4 PPS)** still produce a real `P(<=165)` / `P(<=164)` lift at essentially identical speed (`+3.6%` time)?

## 2. Harness Verification & Calibration (Pre-Freeze)
1. **Engine Parity & Determinism**: `--verify` checks `#265` parity (`plain(7846402816084111374) == 184` locks) and `1t == 4t` bit-exact SMC determinism (`seed=42, allin -> cheap_luck`).
2. **Unbiased Calibration Check (`target = 175`)**: On 3 dev groups (`1001, 1002, 2001`), `tail_cheap_luck` estimated `P(<=175) = 6.77%` for `#430 all-in`, closely matching `#430`'s 8,306-game empirical rate of `6.8%` (`#449`: `6.12%`).
3. **1-Group Timing & Weight Noise Check (`seed=3001`, `16:177:16`, `target=165`)**: `allin` `0.365 s/lock` (1t) vs `cheap_luck` `0.378 s/lock` (1t, `+3.6%`); `start` reached `line=177` at avg lock `43.1` (`26.7` rows dug, `noise=2.78`); `cheap_luck` switched `12.5%` (`173/1,380`) with `14.9` plays/call.

## 3. Frozen Blind Experimental Design (Drawn AFTER Freeze Commit)
- **Method**: `#285` Guided Sequential Monte Carlo (`tail_cheap_luck`), `Fit = (-8.92, 1.8660, 1.363, 0.7540, 0.5299)`, `GUIDE_LITE=1`, `GUIDE_W=16:8`, `target = 165`, `line = 177.0`, `many = 12`, `keep = 12`, `threads = 4`.
- **Sample Size**: **`N = 20` fresh OS-random 64-bit group seeds** (`240` SMC trajectories per arm), drawn strictly AFTER the freeze commit. All 20 groups will be retained without cherry-picking.
- **Paired Arms (Sharing Exact Same `allin` Split States at `expected <= 177`)**:
  1. `allin`: `#430 all-in` (`even + fill + steady(cap=80, ms=0) + aim(165)`).
  2. `cheap_luck`: `#430 all-in` + `#451` refitted `Cheap Patient` (`CHEAP_NEAR`, `T=1.35`, `lite.bin`, `line=177, step=4, cap=80, limit=0 + steady fallback + aim(165)`).
- **Pre-Registered Predictions**:
  - `allin` full-game `P(<=165)`: **`~1.6e-4`** (~`1.5×` higher than `#285`'s `1.05e-4` for old plain `V2 Wide 48 Net`, matching `#430`'s `-0.584` pcs mean gain).
  - `cheap_luck / allin` at `<=165`: **`~1.15×–1.25×`** (modest positive lift from the pure `T=1.35` tilt alone once trials are already present in `allin`, smaller than `#285`'s `1.57×` over trial-free `plain`).
- **Pre-Registered Metrics & Decision Criteria (20,000-draw whole-group bootstrap 95% CI)**:
  - **Primary**: `P(<=165)` ratio `cheap_luck / allin`.
    - **Go (recommend 4 PPS `Cheap Luck` upgrade over `all-in Net` for `<=165` hunting)**: 95% CI lower bound `> 1.00` AND point estimate `>= 1.15×`.
    - **No-Go (no tail benefit over `all-in Net` at `<=165`)**: 95% CI upper bound `< 1.10` OR point estimate `<= 1.00`.
    - Otherwise: report honestly as inconclusive / directional, with full per-group CSV preserved.
  - **Secondary**: `P(<=164..<=161)` ratios, absolute `P(<=165)` of `allin` vs `#285` (`1.05e-4` plain / `1.65e-4` USUAL Luck), switch rate, plays/call, and 1t speed ratio.
