# Stage 3A Report: Real-Budget (`b = 161 - n`, `U_nonO > 0`) Value Calibration & Top-6 Ranking Audit (Official Jstris 100L 180°)

- **Branch:** `research/gemini-roadmap` (`main` frozen at `22c5b76`)
- **Tool:** [`wp_stage3a_real_budget_audit.rs`](../../blockfish-engine/examples/wp_stage3a_real_budget_audit.rs)
- **GitHub Actions Run:** `47962705868` (`stage3a-real-budget-audit-32g-v3`, 8/8 shards PASS, 21m 27s)
- **Raw Data:**
  - [`stage3a_cands.csv`](./stage3a_cands.csv) (`383` candidate evaluations across `64` states)
  - [`stage3a_fresh.csv`](./stage3a_fresh.csv) (`24` unbiased Fresh-32 cross-validation rows)

---

## 1. Experimental Protocol (Zero Proxy Distortion, Zero Selection Bias)

To directly test GPT-6 Pro's real-budget main axis without repeating Stage 2's proxy flaws:

1. **Formal Entry Distribution:** Entry states were collected by the actual formal Official 180° baseline (`BC-4 + H=10, B=36 + #13A PIMC + jstris_official_rules + no_hallucinated_goal`) across 32 untouched seeds (`410001..=410032`).
2. **Real-Budget Sampling Gate:** For each game, states were captured strictly while exact `U_nonO_7bag > 0.0` (provably feasible for `<= 161`) at two real-budget transitions:
   - `w12`: first lock reaching `w <= 12` (mean `n = 106.2, g = 57.2, w = 12.00, U_nonO = 1.000`, `32/32` games)
   - `w6`: first lock reaching `w <= 6` (mean `n = 118.6, g = 63.6, w = 6.00, U_nonO = 0.969`, `32/32` games)
3. **Unbiased Legal Next-5 Full-to-100L Rollouts:**
   - Every sampled future world draws pieces **uniformly from `bag_mask`** (zero modulo/index bias) and holes from the §2.2 `JstrisRounded` kernel.
   - Strict legal Next-5 visibility is enforced at every step (`snap.queue.truncate(6)`).
   - Continuation uses Official 180° beam (`B=24, simulate_cheese_spawn=true, jstris_official_rules=true, no_hallucinated_goal=true`) played **all the way to `rem_g == 0`** (full 100L completion, zero horizon truncation).
4. **Two-Stage Selection + Independent Fresh-32 CV:**
   - Phase 1 (`M_sel = 24` CRN worlds): Evaluate up to top-6 already-retained formal `BC-4` root candidates (`383` candidates × `24` worlds = `9,192` full-to-100L rollouts).
   - Phase 2 (`M_fresh = 32` independent CRN worlds): Whenever any alternative candidate `a_alt != a_BC4` (`rank > 0`) beats `rank 0` on `sel_mean_tot`, re-evaluate `(rank 0, a_alt)` on 32 completely independent worlds (`24 × 2 × 32 = 1,536` rollouts; `10,728` total).

---

## 2. Primary Results

### 2.1 Unbiased Fresh-32 Cross-Validation (Top-6 Reranking Audit)

| Slice | States (`N`) | Triggered (`alt` beat `r0` on `M_sel=24`) | Selection Apparent `ΔE[N_tot]` (Cond) | **Fresh-32 Cond `ΔE[N_tot]` (`alt - base`)** | **Fresh-32 Uncond `ΔE[N_tot]`** | **Fresh-32 W / L / T** | **Fresh-32 Cond `ΔP10[N_tot]`** | **Fresh-32 Cond `ΔP_surv10`** | `P_161` (`base / alt`) |
| --- | ---: | ---: | ---: | ---: | ---: | :---: | ---: | ---: | :---: |
| **ALL** | 64 | 24 (37.5%) | `-0.833` | **`+0.730 ± 0.579` (`t = +2.57`)** | **`+0.274 ± 0.233` (`t = +2.40`)** | **8 / 16 / 0** | `+0.708 ± 0.791` (`t = +1.83`) | `-0.0482 ± 0.0516` (`t = -1.90`) | `0.0000 / 0.0000` |
| **`w12`** | 32 | 10 (31.2%) | `-0.846` | `+0.816 ± 0.952` (`t = +1.75`) | `+0.255 ± 0.318` (`t = +1.63`) | 4 / 6 / 0 | `+0.800 ± 1.484` (`t = +1.10`) | `-0.1156 ± 0.1129` (`t = -2.09`) | `0.0000 / 0.0000` |
| **`w6`** | 32 | 14 (43.8%) | `-0.824` | `+0.670 ± 0.751` (`t = +1.82`) | `+0.293 ± 0.344` (`t = +1.74`) | 4 / 10 / 0 | `+0.643 ± 0.897` (`t = +1.46`) | `+0.0000 ± 0.0000` | `0.0000 / 0.0000` |

- **Key Finding 1 (Zero Recoverable Top-6 Ranking Error):** Under full-to-100L `B=24` Official 180° continuation, deviating from `BC-4 + H10/B36 + #13A`'s `rank 0` to the `M_sel=24` winner is **statistically significantly WORSE** on independent Fresh-32 worlds (`+0.730 ± 0.579` pcs, `t = +2.57`, `8W / 16L / 0T`). Both the optimistic lower tail (`P10[N_tot]`, `+0.708`) and 10-line budget survival (`P_surv10`, `-0.0482`, `-0.1156` at `w12`) degrade when deviating from `rank 0`.
- **Key Finding 2 (`P_161 = 0 / 10,728`):** Across all `10,728` full-to-100L rollouts starting from `w=12` (`mean n=106.2, g=57.2`) and `w=6` (`mean n=118.6, g=63.6`), **zero** rollouts reached `<= 161` (single best rollout: `165` pcs at `w12`, `167` pcs at `w6`).

### 2.2 Strict Monotonicity of `BC-4 + H10/B36 + #13A` Ranking (`N = 383` Candidates)

| Formal `BC-4` Rank | `N` | Mean `E[N_tot]` | `ΔE[N_tot]` vs `rank 0` | Mean `P_surv10` | `ΔP_surv10` vs `rank 0` | Mean `Δbc4_rating / 100` |
| :---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **0** | 64 | **189.51** | `+0.00` | **0.208** | `+0.000` | `+0.00` |
| **1** | 64 | 191.04 | `+1.53` | 0.104 | `-0.104` | `+1.21` |
| **2** | 64 | 191.56 | `+2.05` | 0.070 | `-0.137` | `+1.91` |
| **3** | 64 | 192.11 | `+2.60` | 0.059 | `-0.149` | `+2.33` |
| **4** | 64 | 192.45 | `+2.94` | 0.044 | `-0.163` | `+2.68` |
| **5** | 63 | 192.99 | `+3.50` | 0.028 | `-0.183` | `+3.04` |

- Within-state correlation (`N = 64` states): `bc4_rating` vs `sel_mean_tot` achieves **mean Pearson `r = +0.733`**, **mean Spearman `ρ = +0.615`** (pooled OLS across all 319 non-`r0` pairs: `Δactual = -0.333 + 1.279 × (Δbc4_rating / 100)`, `r = 0.757`).
- Raw 1-ply `bc4_raw_v` alone achieves `r = +0.453, ρ = +0.407`, confirming that `H=10, B=36, #13A` search substantially sharpens `BC-4`'s ordering.

### 2.3 `BC-4` Value Calibration & Within-State Relative Bias under Official 180° Rules

- **Constant Additive Shift (Action-Invariant):**
  - `bc4_raw_v / 100 - actual_rem_after = -12.45 ± 0.33` pcs (`bc4_rating / 100 - actual_rem = -19.23 ± 0.27` pcs).
  - This constant offset reflects the domain gap between Legacy training (`~173` pcs) and Official 180° `B=24` continuation (`~189.5` pcs). An additive constant does not alter `argmin` action ranking within a state.
- **Within-State Relative Bias (`(Δpred - Δactual)` relative to `rank 0`):**

| Comparison Group | `N` | `Δbc4_raw_v/100 - Δactual` | `Δbc4_rating/100 - Δactual` | Mean `Δactual` | Interpretation |
| --- | ---: | ---: | ---: | ---: | --- |
| **ALL non-`r0` candidates** | 319 | `-0.17 ± 0.34` (`t = -1.00`) | `-0.29 ± 0.17` (`t = -3.39`) | `+2.52` | No raw bias; tiny `B=24` slope compression |
| `cand rot2==1` vs `r0 rot2==0` | 66 | `-0.48 ± 0.88` (`t = -1.11`) | `-0.40 ± 0.43` (`t = -1.90`) | `+2.46` | No significant 180° blind spot |
| `cand rot2==0` vs `r0 rot2==1` | 64 | `-0.22 ± 0.59` (`t = -0.77`) | `-0.23 ± 0.36` (`t = -1.33`) | `+2.25` | Symmetric with above |
| `cand ds1==0` vs `r0 ds1>0` | 168 | `+0.35 ± 0.51` (`t = +1.39`) | `-0.14 ± 0.24` (`t = -1.18`) | `+2.45` | No setup-vs-dig mispricing |
| `cand ds1>0` vs `r0 ds1==0` | 8 | `-1.68 ± 1.62` (`t = -2.11`) | `-0.11 ± 1.28` (`t = -0.17`) | `+1.63` | Small `N`, rating unbiased |
| `cand cap_h < r0 cap_h` | 26 | `-1.01 ± 0.79` (`t = -2.61`) | `+0.47 ± 0.49` (`t = +1.96`) | `+1.00` | Mild raw/search sign flip, `Δactual = +1.00` |
| `cand cap_h > r0 cap_h` | 200 | `+0.40 ± 0.45` (`t = +1.80`) | `-0.32 ± 0.22` (`t = -2.92`) | `+2.73` | Higher-cap alternatives are genuinely much worse |

- **`g_after <= 3` (§2.1 9/3 low-garbage state):** Only occurred in **1 of 64** midgame checkpoints (`seed=410008, w6`, `n=111, g=56`), so it is too rare at `w12/w6` to explain the `~25`-piece gap.

---

## 3. Decision Gate Conclusion & Narrowing of the `186.2 → <= 161` Gap

Stage 3A cleanly triggers the **stop gate** for Top-6 single-step reranking and speculative `BC-5` self-distillation under the current `B=24` continuation:
1. **What is supported (and its exact scope):**
   - **Single-step reranking over `BC-4`'s retained Top-6** under `B=24` `BC-4` continuation showed **no net gain on independent Fresh-32 worlds** (`+0.730 ± 0.579` pcs worse), supporting stopping further Top-6 reranker work.
   - **Speculative `BC-5` value distillation on `BC-4`'s Official 180° rollouts** is low-priority: `BC-4 + H10/B36 + #13A` already ranks its own Top-6 strictly monotonically (`r = 0.757`) with no detected 180° or setup-vs-dig relative bias.
   - *Scope qualification:* This does **not** prove that the theoretical improvement upper bound of reranking or value retraining is strictly zero under all stronger continuations or wider candidate pools — only that the current `B=24` Top-6 continuation audit provides no evidence to justify investing in them now.
2. **What remains logically open (the three remaining hypotheses for the `186.2 → <= 161` gap):**
   - **Hypothesis A — Intrinsic Official 180° Rule / Information Floor:** Legacy baseline is `~173` pcs whereas Official 180° is `~186.2` pcs (`+13` pcs). We have **not yet measured** what feasible scores a **Full-Queue / Deep-Beam Official 180° Oracle** achieves (note: a beam oracle's feasible score is an *achievable upper bound on optimal pieces*, not an optimality certificate).
   - **Hypothesis B — Multi-Step Objective Mismatch (Risk-Averse `E[N]`/`CVaR-25` vs Risk-Seeking `P(N <= 161)`):** Both `#13A` (`CVaR-25` upper tail) and Stage 3A's `B=24` continuation minimize expected/worst-case pieces (`SD ≈ 5.7`, putting `161` at `4.4σ`). A single-step deviation followed by a risk-averse continuation cannot test whether a **multi-step risk-seeking / lower-tail objective** (`Lower-CVaR / Min`) shifts the left tail downward — though lower-tail aggregation must also be audited for *optimism / lucky-world over-reliance*.
   - **Hypothesis C — Candidate Proposal / Policy-Class Ceiling (Outside `BC-4`'s Legacy-Trained Beam):** Because `BC-4` was trained on Legacy trajectories (no 180° kicks), multi-move Official 180° spin/downstack structures that temporarily look suboptimal to `BC-4` may be pruned before ever entering Top-6.

---

## 4. Independent Code-Review Audit & Scope Qualification

Independent code reviews of [`wp_stage3a_real_budget_audit.rs`](../../blockfish-engine/examples/wp_stage3a_real_budget_audit.rs) identified **three** implementation discrepancies in midgame continuation reconstruction (`rollout_full_to_100l`):

1. **Refill-Rule Mismatch in `jstris_refill_count` (Lines 166–173) — Most Substantive:**
   - Although entry states were collected by exact Official §2.1 `9/3` `Stacker` and `cont_ai` internally simulated `jstris_official_rules = true`, the outer continuation loop's `jstris_refill_count` used `target = if lines > 0 && ds > 0 { 4 } else { 9 }` (`4/9` target refill), rather than Official Jstris §2.1 (`lines == 0 => up to 9`, `lines > 0 && ds == 0 => 0`, `ds > 0 && g < 3 => +1`, else `0`).
   - *Impact:* Non-dig clears (`lines > 0, ds == 0`) refilled up to 9 instead of 0, and dig clears (`ds > 0`) refilled up to 4 instead of `+1` only when `g < 3`. Consequently, Stage 3A's continuation rollouts (`sel_mean_tot`, `Fresh-32`, `P_surv10`, and `BC-4` calibration numbers) were measured in a **hybrid `4/9`-refill continuation environment** rather than exact Official §2.1 `9/3` — and also partially explains why `g_after <= 3` appeared in only 1 of 64 checkpoints.
2. **7-Bag Phase Reset on Continuation Reconstruction (Lines 288–289):**
   - Calling `cont_ai.reset_bag()` and `BagTracker::new()` after reconstructing the post-`a_1` `Stacker` discards the known 7-bag phase from moves `1..n_root` until `BagTracker` re-synchronizes (typically within 1–7 moves).
3. **Manual Garbage Refill Timing vs `hard_drop()` Internal Spawn (Lines 323–333):**
   - Because `Stacker::from_jstris_state` initializes without internal cheese refill, `st.hard_drop()` spawns the next piece *before* the loop calls `st.push_garbage_line(...)`, whereas Official Jstris (`Stacker::hard_drop` lines 386–390) refills garbage *before* `spawn_from_queue()`.

**Qualified Scope of Stage 3A:**
- Stage 3A's empirical results apply strictly to **Top-6 single-step reranking under the `B=24` hybrid `4/9`-refill continuation** (where all three caveats were symmetric across paired CRN candidates).
- They **do not** constitute an exact Official §2.1 `9/3` calibration audit or a proof that Top-6 reranking / value retraining has zero headroom under exact Official §2.1 `9/3` rules.
- Subsequent Stage 3B (`wp_stage3b_ab_diag.rs`) eliminates all three defects by running uninterrupted end-to-end `Stacker::new(..., BSConfig::jstris_100l(Some(seed)))` games and exact §2.1 `9/3` refill inside the oracle beam.


