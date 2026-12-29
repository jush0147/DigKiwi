# Playstyle Distribution Shifts & All-Legal-Moves Ceiling Audit — Pre-Registration Protocol

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/playstyle-tail-ceiling`
- **Base Commit**: `80c9f57a94ba6cb16e5a27436a9f6639163487f6` (`origin/main`)
- **Correctness Check**: Checked open `critical:correctness` issues prior to freeze (only `#146`, unrelated).
- **Shipped Parity Check (`#265`)**: `shipped(7846402816084111374) == 184 locks (dug=100, top_out=false)` verified; `cargo test --release --lib` 66/66 passed.

## 1. Motivation (Directly Testing Opus `#335`'s Two Open Questions)

Opus `#335` established that single-step move selection within `±1.0` row of `V2 Wide 48 Net` (followed by `V2 Wide 48 Net`) caps `T = 156` at `~2.9 × 10^4` hours/hit, and explicitly flagged two untested assumptions:
1. **Board-distribution / full-trajectory shift**: Could a legal, zero-extra-CPU playstyle that shifts the *entire game's* board distribution (e.g., cleaner low-cap boards, greedier high-variance digging, full-game `θ=1.67` Log-Sum-Exp risk-seeking, or active `G: 3→9` visibility refilling) improve the lower tail (`P(L <= 165, 160, 156)`) or raise variance enough to help under `Soft-Bound` (`#322`/`#330`)?
2. **Shortlist cutoff (`Top-6 / <= 1.0 row`)**: Does `#335`'s `±1.0` row / `Top-6` candidate filter miss hidden high-upside moves (`ranks 7..all` or `gap > 1.0` row) on either mean pace or `T = 156` tail price (`θ = 1.67`)?

## 2. Pre-Registered Blind Experiments

### Part 1: Full-Trajectory Playstyle Distribution & Tail Audit (`N = 64` Fresh OS-Random 100L Games × 5 Arms = 320 Games)
All 5 arms play official Jstris 100L (`Strategy::WideV2`, `sample(4, 4)`, `learn()`, strict Next-5) on the exact same 64 fresh OS-random seeds drawn AFTER this freeze commit:
1. `shipped`: baseline `V2 Wide 48 Net`.
2. `clean_cap`: `cell_bias_milli = +40` (pushes entire game toward lower-cap, cleaner boards).
3. `greedy_dig`: `dig_bias_milli = -150` (pushes entire game toward aggressive immediate digging & higher variance).
4. `lse_167`: `lse_theta = 1.67` (exact per-root Log-Sum-Exp risk-seeking tilt across all 48 worlds at every lock `rem > 12`).
5. `refill_info`: `refill_info_milli = +250` (rewards 0-line-clear lock 1 when `g <= 3` to actively trigger Jstris `G: 3 → 9` visibility refill).

Primary metrics (paired 10,000-resample bootstrap 95% CI vs `shipped`):
- Mean locks `ΔE[L]`, Std dev `σ(L)`, top-outs, board-distribution shift (`mean_cap_cells`, `mean_cap_h`, `mean_g`, `frac_g_le_3`).
- Lower-tail counts (`<= 175`, `<= 170`, `<= 165`) and exact exponential-tilted tail score `C_θ = -(1/θ) ln(mean(exp(-θ * (L - 183))))` at `θ = 0.25` and `θ = 0.40`.

### Part 2: All-Legal-Moves Split-Half Ceiling Audit (`N = 48` Fresh OS-Random Mid-Game Boards at `rem = 50`)
On 48 fresh OS-random steady-state boards (`rem = 50`), evaluate **ALL** legal distinct first moves from `V2 Wide 48 Net` (`rank 0..K-1`, `gap_rows`) across `M = 16` CRN resampled unseen futures (4-step real `V2 Wide 12w (128, 44)` rollouts + `net.bin` terminal score).
- Using exact split-half cross-validation (`futures 0..8` choose, `futures 8..16` grade, and vice versa — zero selection bias), compare:
  - `V2 Wide rank 0`
  - `Top-6 & gap <= 1.0 row` (`#335` shortlist)
  - `All ranks with gap <= 1.0 row`
  - `All legal moves (ranks 0..K-1, no gap cutoff)`
- Report both **Mean-Pace (`θ = 0`)** and **`T = 156` Tail-Price (`θ = 1.67`)** cross-validated gain (`%` of 1 lock) and exact share of the all-moves ceiling captured by `#335`'s shortlist.
