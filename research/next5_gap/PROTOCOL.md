# Strict Next-5 vs Omniscient Single-Step Gap Decomposition (`next5-bayes-gap`) — Pre-Registered Protocol

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/next5-bayes-gap`
- **Base Commit**: `80c9f57a94ba6cb16e5a27436a9f6639163487f6` (`origin/main`)
- **Pre-Freeze Correctness Check**: Checked open `critical:correctness` issues on 2026-12-30; only `#146` is open (unrelated).

## 1. Research Question & Motivation

Opus `#386` established that omniscient optimal play averages `~1.63 pcs/hole` (`~159` pcs/100L), leaving a `~24` piece gap below shipped `WideV2 (48w)` (`~183.2` pcs/100L). In `#379`, Opus measured that `WideV2`'s first-hole choice costs `+0.17 [0.15, 0.19]` extra pieces over 6-hole omniscient play and explicitly noted:
> *"多花的 0.17 顆裡，多少是看不到未來、多少是判斷錯，這裡分不出來。"*

Meanwhile, across `#324`, `#325`, `#369`, `#370`, `#371`, `#333`, and `#341`, scaling clairvoyant search, native prefix anti-strategy-fusion, endgame chasing, playstyle shifts, and 8-hole/spatial `ColNet` leaf valuation all plateaued within `~0.1–0.2%` of shipped `WideV2 (48w)`.

This study directly measures **how much single-step policy-improvement headroom remains above shipped `WideV2 (48w)` under strict Next-5 observability**, and decomposes the omniscient single-step gap into:
1. **Strict Next-5 Decision Error ($\Delta_{\text{Next-5}}$)**: Unbiased split-half cross-validated gain of picking $\arg\min_k \bar{Q}_A(s, k)$ evaluated on independent split $B$ (and symmetrically $B \to A$, averaged), across all distinct `WideV2` top-$K$ (`K <= 6`, within `1.0` row) root moves.
2. **Next-6 (1-Extra-Piece) Value ($\Delta_{\text{Next-6}} - \Delta_{\text{Next-5}}$)**: Unbiased split-half gain when conditioning move selection on the first unseen piece $q_7$ (stratified across remaining bag `raw_mask`).
3. **Omniscient 1-Step Gap ($\Delta_{\text{omni}}$)**: Mean per-world gain $\frac{1}{M} \sum_w \big(Q(s, 0; w) - \min_k Q(s, k; w)\big)$ when the full future piece & hole stream $w$ is known.

## 2. Experimental Design (Frozen Before Drawing Blind Seeds)

- **Sample**: `N = 64` fresh OS-random 64-bit 100L seeds (`blind_seeds_64.txt`, drawn from `/dev/urandom` AFTER committing this freeze snapshot).
- **Board Selection**: In each game, shipped `WideV2 (48w)` plays from `rem = 100` down to deterministic `rem_target = 25 + (seed % 51)` (`25..=75`), recording `mid_locks` and `mid_choice` (`K >= 2` distinct moves within `1.0` row) across `rem in 20..=85` to measure empirical `p_choice`. The first choice board with `rem <= rem_target` (`>= 20`) is evaluated (1 independent board per game).
- **CRN Rollout Specification**:
  - Two completely independent CRN splits (`SPEC_A`, `SPEC_B`), each `M = 24` futures (`48` total CRN futures per board), stratified over the first unseen piece `q[7]`.
  - Follower: `steps = 4` strict non-clairvoyant Next-5 steps (`inner_w=96, inner_worlds=8, inner_width=48, inner_h=8, inner_final=12`) followed by strictly visible terminal settlement (`settle_w=192, settle_worlds=16, settle_width=96, settle_h=10, settle_final=24`), effective horizon `14` locks.
  - Zero peeking at hidden pieces/holes inside any rollout step or terminal settle.
- **Statistics**: All CIs are 10,000-resample bootstrap 95% CIs across the 64 independent games; full-game `% pace` and `pcs/100L` equivalents scale choice-board `rows/lock` by empirical `p_choice` and `PACE = 0.535` (`RATE = 183.2`).

## 3. Pre-Registered Interpretation Thresholds

- **Near-Optimal Wall**: If full-game-scaled $\Delta_{\text{Next-5}} < +0.35\%$ (`< 0.65` pcs/100L) AND Decision Share $\Delta_{\text{Next-5}} / \Delta_{\text{omni}} < 15\%$, then `WideV2 (48w)` is quantitatively close to the strict Next-5 single-step Bayes optimum, and `> 85%` of the omniscient single-step gap is irreducible hidden-information cost.
- **Substantial Reducible Headroom**: If $\Delta_{\text{Next-5}} \ge +0.50\%$ with lower 95% CI `> +0.20%`, we inspect the confirmed blunder boards (`Δ_A > 0.05` and `Δ_B > 0.05` rows) to identify the exact exploitable failure mode.
