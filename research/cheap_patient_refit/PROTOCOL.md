# Research Protocol: Refitting `Cheap Patient` 14-Parameter Priors for `lite.bin` (`CHEAP_NEAR` / `CHEAP_FAR`)

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/cheap-patient-refit`
- **Base Commit**: `623cfe346ae4b7be0af5070d6ed4b72a52095b9b` (`#450` `research/neon/cheap-patient-4pps`, built on `#430` `all-in` `d90f7210`)
- **Open `critical:correctness` Alerts Checked**: `0` (verified via `gh issue list --label critical:correctness --state open` before freeze)
- **Game Boundaries**: Offline Jstris 100L, pure CPU, strict Next-5, legal inputs only, 4 PPS (`250 ms/lock`) deployment budget.

## 1. Question & Hypothesis
In `#450`, replacing `Patient`'s `USUAL` (`net.bin`) trial engine with `CHEAP` (`lite.bin`) cut `Luck` worst-case latency 15.7× (`3,498 -> 223 ms`, `0.00% >250ms`), and ran always-on at `90.2 ms/lock` (`cap = 36`). However, `#450` reused `#285`'s unrefitted `USUAL` `NEAR` prior, and in `N = 128` full-100L blind games trailed `steady_36` by `+0.344 [−0.578, +1.273]` pcs in mean (while showing a directional tail hint `Tail0.72 = −1.761`, `min = 170 vs 173`).

**Hypothesis**: Refitting `Patient`'s trial-dependent parameters `p[2..14]` (`E[X | w]`, `g = Cov(r_Y, r_X)`, lasting covariance `W`, and single-future noise covariance `N`) specifically to `lite.bin` `CHEAP` trials (while anchoring trial-independent `p[0..2]` to `#285`'s 6,456-board `NEAR`/`FAR` prior) corrects the `~37–100%` lasting-variance and `~60–90%` noise-covariance mismatch, improving both mean and exponential-tilt tail score under a 4 PPS (`cap = 36`) budget.

## 2. Calibration (Dev Seeds Only, Pre-Freeze)
- **Dev Seeds**: `2027010200..2027010223` (`24` games, `STRIDE = 8`, `locked >= 12`, `remaining >= 18` -> `422` boards, `325` with `>= 2` candidates, `1,002` candidate pairs: `[103, 204, 695]` across the 3 word-gap classes).
- **Independent Reference**: Each candidate lock is evaluated on `48` `CHEAP` (`lite.bin`) futures (salt `s`) and `16` **independent** `USUAL` (`net.bin`) futures (salt `s ^ 0xA5A5_5A5A_F0F0_0F0F`), guaranteeing zero sampling-noise correlation between trial signals and reference target `Y`.
- **5-Fold OOF Exam (`T = 1.35`, `cap = 36`, `results/fit_cv_422.txt`)**:
  - `cheap_refit_anch_36` (`9.8` plays/board, exact same as `steady_36`) improved `tilt1.35` over unrefitted `NEAR` (`+0.44%` vs `+0.11%`, paired `+0.33% [−0.26, +0.97]`) while cutting plays `−15%` (`11.5 -> 9.8`).
  - `CHEAP_NEAR` (`T = 1.35`) and `CHEAP_FAR` (`T = 1.67`) are frozen into `blockfish-engine/src/ai/flux/patient.rs`.

## 3. Frozen Blind Verification Design (Drawn AFTER Freeze Commit)
- **Blind Seeds**: `N = 128` fresh OS-random 64-bit seeds generated strictly AFTER the freeze commit (zero overlap with dev seeds or `#450` seeds).
- **Arms (Paired 2-Way Full-100L, `THREADS = 1` per worker across 4 parallel workers, `0` clock for determinism)**:
  1. `steady_36`: `#430` 4 PPS baseline (`SteadySpend { cap: 36, ..CHEAP }`).
  2. `cheap_refit_36`: Refitted `Cheap Patient` (`CHEAP_NEAR`, `T = 1.35`, `step = 4, cap = 36, line = 999`).
- **Pre-Registered Metrics & Decision Criteria**:
  - **Primary 1 (Mean)**: Paired mean difference `cheap_refit_36 - steady_36` (pcs/100L, 10,000-bootstrap 95% CI).
  - **Primary 2 (Tail)**: Paired exponential-tilt tail score `Tail0.72` (`−(1/0.72) ln mean exp(−0.72 * locks)`, corresponding to `T = 1.35 * 0.535`) and counts `<= 170`, `<= 175`, `<= 180`, `min`.
  - **Go / No-Go**:
    - **Go (always-on replacement)**: `Mean` 95% CI upper bound `<= +0.10` pcs AND `Tail0.72` 95% CI upper bound `< 0`.
    - **No-Go (always-on)**: `Mean` 95% CI lower bound `> 0` (hurts average) OR both `Mean` and `Tail0.72` point estimates `>= 0` (no gain over `steady_36`).
    - Otherwise: report honestly as inconclusive / directional, retaining all 128 pairs.
- **Verification**: `--verify` checks `#265` parity (`plain(7846402816084111374) == 184` locks) and `1t == 4t` bit-exact determinism for `cheap_refit_36(101)`.
