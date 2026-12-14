# Neon P1 Frozen Validation Protocol (`VAL_PROTOCOL_FROZEN.md`)

**Pre-Registration Notice:** This protocol and its implementation (`blockfish-engine/examples/wp_p1_val_protocol.rs`) are frozen and committed **BEFORE** opening `research/p1_shared/panel_v1_val24.jsonl` (Locked Val, 24 fresh unseen sources `2026121001..=2026121024`).

---

## 1. Frozen 3-Layer Protocol (Applied Identically to All 24 Locked Val Entries)

1. **Full Denominator & Strict Regime Separation:**
   - All 24 Locked Val entries are retained in the denominator (`12 true_endgame_finite` + `12 midgame_continuous_refill`); zero entries are dropped.
   - Results are reported separately for:
     1. **Budget-dead true endgames** (`true_endgame_finite`, `r_true == g_vis`, `w_true < 0`),
     2. **Finite-proxy midgame projections** (`midgame_continuous_refill`, `k_window = 8` no-refill diagnostic ONLY),
     3. **True continuous-refill midgame** (Official Jstris 9/3 refill, `simulate_cheese_spawn = true`).
2. **Layer 1 — Exact Single-World Finite-Window Bounds (`k_window = 8`, `<= 2` Reveals):**
   - Run Neon's audited `solve_exact` (`spawn_i0 = 19 - o0.offset.0`, `QUERY_CPU_LIMIT_US = 10s`, `MAX_TT_STATES = 250k`, `ceiling_touched`, `bfs_overflow`, `distinct_adjacent_holes`, TT-clean `restart_layer`, independent `Stacker` replay) across every event in `support_2reveal`.
   - Single-world upper bound: $U_{\text{sw}} = (\#\text{FOUND} + \#\text{UNKNOWN}) / |\text{support}|$. If $U_{\text{sw}} = 0$, certified `0 / denom` for all legal policies.
3. **Layer 2 — Frozen `BC-4` (`L0_Formal`, CVaR=+25%) 1-Step & 2-Step Replanning Loss Audit:**
   - On every entry with $U_{\text{sw}} > 0$:
     - Query frozen `BC-4` (`L0_Formal`, `simulate_cheese_spawn = false`) at root → `a_1`; evaluate all 7-lock subproblems → exact `U_1` and maximum-coverage compatible conditional policy lower bound `L_1_compat` (exported with `HD` fallback in `policies_sol_compat.jsonl` for Sol's independent checker).
     - For every first reveal `e_1` with remaining `u1(e_1) > 0`, query frozen `BC-4` on the legal post-`a_1` observation (seeing `e_1` in Next-5) → `a_2(e_1)`; evaluate all 6-lock subproblems → exact `U_2` and `L_2_compat`.
     - **Certified 2nd-Decision Replanning Loss:** $L_{1,\text{compat}} > U_2$. Classify mechanism as `SCORING_PREFERENCE_IN_TOP10` vs `NOT_IN_EXPORTED_TOP10` using `last_top_candidates()`.
4. **Layer 3 — True Continuous-Refill Reality Check (Midgame Entries with `L_1_compat > U_2`):**
   - For every `midgame_continuous_refill` entry with certified Move-2 finite-proxy loss ($L_{1,\text{compat}} > U_2$), run paired 16-world CRN rollouts under **TRUE Official Jstris 9/3 continuous refill** comparing `a_2*(e_1)` (finite-proxy winner) vs `a_2(e_1)` (incumbent) followed by identical deterministic continuation `R = BC-4 Beam-24` (`simulate_cheese_spawn = true`), measuring pieces to clear 6L and 10L.
   - Conclusions from Layer 3 are explicitly scoped to `R = BC-4 Beam-24` and do not substitute for full 100L record probability.

---

## 2. Dev-24 Calibration Summary (`research/p1_shared/dev_protocol_out/`, `206.67 s` Thread CPU)

- **18 / 24 entries:** certified `U_sw = 0` at `k = 8` (`9/12` `true_endgame_finite`, `9/12` `midgame_continuous_refill`).
- **6 / 24 entries with `U_sw > 0`:**
  - `p1_dev_01` (`ENDGAME`, `g=5, w=-38`): `U_sw=2/2`, `L1=U1=2/2`, `L2=U2=2/2` (no loss).
  - `p1_dev_02` (`MID_PRX`, `g=6, w=+53`): `U_sw=3/20`, `L1=U1=3/20`, `L2=U2=3/20` (no loss).
  - **`p1_dev_04` (`MID_PRX`, `g=6, w=+49`):** `U_sw=7/42`, `L1=U1=4/42`, **`L2=U2=2/42` → Certified Move-2 Loss `2/42`** (`L=SCORING_PREFERENCE_IN_TOP10; T=SCORING_PREFERENCE_IN_TOP10`), independently reproducing Astra's Nine `dev-04` scoring-preference replanning loss on `BC-4`!
    - **Layer 3 True Continuous-Refill Check (`16` paired CRN worlds, `R = BC-4 Beam-24`):**
      - `e_1 = L`: `alt ["L","L","HD"]` vs `inc ["L","L","L","HD"]` → **6L: `13.56 vs 11.38`** (`inc` better by `-2.19 pcs`); **10L: `21.06 vs 20.56`** (`inc` better by `-0.50 pcs`, 7–9–0).
      - `e_1 = T`: `alt ["L","L","HD"]` vs `inc ["L","L","L","HD"]` → **6L: `13.13 vs 11.56`** (`inc` better by `-1.56 pcs`); **10L: `22.13 vs 18.81`** (**`inc` better by `-3.31 pcs`, 14–1–1 wins!**).
      - **Key Dev Finding:** On `dev-04`, the finite-proxy 8-lock Move-2 "loss" **reverses under true 9/3 continuous refill** — confirming that finite-proxy midgame losses MUST NOT be extrapolated to continuous-refill midgame!
  - **`p1_dev_15` (`ENDGAME`, `g=6, w=-42`):** `U_sw=10/30`, **`BC-4` Move-1 `L1=U1=0/30`** (Move-1 root loss of `10/30` compared to Astra's Nine `10/30`, on a budget-dead endgame `w=-42`).
  - `p1_dev_17` (`ENDGAME`, `g=4, w=-40`): `U_sw=30/30` (`10 FOUND, 20 UNKNOWN` at root `z=4`), `L1=U1=30/30`, `L2=U2=30/30` (post-Move-1 `z` drops and all 30/30 close!).
  - `p1_dev_18` (`MID_PRX`, `g=6, w=+57`): `U_sw=6/6`, `L1=U1=6/6`, `L2=U2=6/6` (no loss).

---

## 3. Go / Stop Criteria for Locked Val (`panel_v1_val24.jsonl`)

Per Sixth Review §12 P1:
- **Proceed to P2 ONLY IF** at least **3 independent Locked Val sources** show a certified positive legal gap (`L_new > U_old`, e.g. `>= 1/14`) **with deployable cost** AND without reversing under true continuous refill (for midgame entries) or being confined solely to budget-dead endgames (`w < 0`).
- Zero or insufficient positive Val sources is an informative negative result; do NOT tune on Val or force a positive outcome.
