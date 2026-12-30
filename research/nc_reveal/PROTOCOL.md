# Native Anti-Strategy-Fusion Prefix-Ancestor Sandwich (`NC-Reveal`) — Pre-Registered Protocol

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/native-nc-reveal-tree`
- **Base Commit**: `80c9f57a7bfaf0f057f613f6e49ec9546148e5e6` (`origin/main`)
- **Pre-Freeze Correctness Check**: Checked open `critical:correctness` issues on 2026-12-30; only `#146` is open (unrelated).

## 1. Research Question & Motivation

Our 4-axis saturation map (`#324`, `#325`, `#369`) established that stock `WideV2 (48w, H=10, FINAL=64, 768/256)` is saturated along every clairvoyant search axis, and scaling deeper (`H=12, 14`) or wider (`2x`) slightly *hurts* performance via strategy-fusion amplification. Meanwhile, `#360` proved that `V_mean` and `V_tail(1.67)` are 98.2% collinear (`rho_true = 0.9911`), so genuine mean-pace improvements automatically improve tail pace.

In `blockfish-engine/src/ai/flux/kite.rs`, `Pilot::plan` first expands the known prefix `k = 0..n` (where `n` is the number of visible queue pieces, `<= 6`) into up to `FINAL <= 64` (at most 256) deterministic prefix boards `b` reachable from each root move `r`, and then expands each of the `S = 48` sampled futures `w` from `k = n..H` (clairvoyantly choosing the best `b` separately for each world `w`):

$$V_{\text{clairvoyant}}(r) = \frac{1}{S} \sum_{w=1}^{S} \max_{b \in \mathcal{B}(r)} V(b, w)$$

Because the player actually commits to the known prefix `k = 0..n` *before* observing the hidden future `w` (or observes only the first hidden piece `q[n]` before committing the last prefix step), clairvoyant voting suffers from **strategy fusion**: a root move `r` that reaches incompatible prefix boards `b_1` (good in world `w_1`) and `b_2` (good in world `w_2`) receives inflated credit even though no non-clairvoyant policy can play both.

## 2. Exact Jensen Sandwich Operators (Zero Extra Search Nodes)

By attaching a 256-bit ancestor bitmask `anc: [u64; 4]` to every `Item` in `kite.rs` (initialized to bit `b_idx` at `k = n`, propagated in `layer_inner`, and bitwise-OR'd in `dedup_into`), every terminal leaf at `k = H` in world `w` records which prefix boards `b` can reach it, allowing us to compute `V(b, w)` for all `(b, w)` pairs from the **exact same 48-world beam search** at ~0 extra CPU:

1. **`nc_commit` (Full-Prefix Commitment Lower Bound)**:
   $$V_{\text{commit}}(r) = \max_{b \in \mathcal{B}(r)} \frac{1}{S} \sum_{w=1}^{S} V(b, w)$$
2. **`nc_reveal1` (1-Piece Reveal Upper-Inner Bound)**:
   Grouping the `S = 48` worlds by their first unseen piece `c = q[n]` (up to 7 piece types):
   $$V_{\text{reveal1}}(r) = \frac{1}{S} \sum_{c} |W_c| \max_{b \in \mathcal{B}(r)} \frac{1}{|W_c|} \sum_{w \in W_c} V(b, w)$$
3. **`blend50_commit`**:
   $$V_{\text{blend50-commit}}(r) = \frac{1}{2} V_{\text{clairvoyant}}(r) + \frac{1}{2} V_{\text{commit}}(r)$$
4. **`blend50_reveal1`**:
   $$V_{\text{blend50-reveal1}}(r) = \frac{1}{2} V_{\text{clairvoyant}}(r) + \frac{1}{2} V_{\text{reveal1}}(r)$$

By Jensen's inequality, for every root move `r`:
$$V_{\text{commit}}(r) \le V_{\text{reveal1}}(r) \le V_{\text{clairvoyant}}(r)$$
All 4 operators operate on the exact same `0..S*MARGIN` integer scale as stock `WideV2` (`MARGIN = 2000`, `S = 48`).

## 3. Hypotheses & Falsification Criteria

- **Hypothesis H1**: Replacing or blending clairvoyant root aggregation with prefix-ancestor non-clairvoyant aggregation (`nc_commit`, `nc_reveal1`, `blend50_commit`, or `blend50_reveal1`) reduces strategy fusion on `WideV2 (48w)` and improves exam Mean-Pace by `>= +0.15%` (with seed-clustered 95% bootstrap lower bound `> 0%`) while preserving strict 4 PPS (`mean <= 100 ms/lock`, `p95 <= 250 ms/lock`).
- **Falsification (No-Go) Criterion**: If none of the 4 pre-registered arms achieves both Mean-Pace gain `>= +0.15%` and lower 95% CI `> 0%` on the 2,422-board exam (or if an exam winner fails independent fresh-seed validation), we classify native prefix-ancestor NC aggregation as **No-Go** and publish all 4 arm results.

## 4. Evaluation Plan

1. **Parity & Unit Verification** (completed pre-freeze):
   - `nc_reveal_exam --verify`: `shipped(7846402816084111374) == 184 locks, dug=100, top_out=false` (PASS).
   - `cargo test --release --lib`: `66 passed; 0 failed` (PASS).
2. **Stage 1 — 2,422-Board Choice Exam** (all 4 arms, fixed 48 worlds on 4 threads):
   - Primary metric: **Mean-Pace (`%`)** vs stock `WideV2 (48w)` baseline (`main.csv`), with seed-clustered 95% bootstrap CI (`10,000` resamples).
   - Secondary metrics: **`Tail-156 LSE (θ=1.67)`**, disagreement rate (`changed / 2,422`), wall-clock latency (`mean / p95 / max ms`, `>250ms` rate).
3. **Stage 2 — Independent Validation Gate (Anti-Winner's-Curse, per `#367`)**:
   - Only triggered if any arm clears Stage 1 (`>= +0.15%` and lower 95% CI `> 0%`).
   - Run independent paired fresh-seed evaluation (unseen OS-random seeds, full 100L games or steady-state `48w H=20` disagreement test) before claiming any real-game gain.
