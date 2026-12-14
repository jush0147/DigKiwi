# Neon P1 Final Natural-Entry Validation Report (Dev-24 + Locked Val-24)

- **Branch:** `research/gemini-roadmap` (`main` frozen at `22c5b76`)
- **Pre-Registered Protocol Commit:** `a22333a` (`research/p1_shared/VAL_PROTOCOL_FROZEN.md`, `blockfish-engine/examples/wp_p1_val_protocol.rs`) — committed **BEFORE** opening `panel_v1_val24.jsonl`.
- **Canonical Panel:** `research/p1_shared/panel_v1_dev24.jsonl` (24 Dev) + `panel_v1_val24.jsonl` (24 Locked Val) = 48 fresh unseen sources (`082eacb`).
- **Frozen Incumbent Evaluated:** `BC-4` (`models/spatial_bc4.txt`, SHA-256 `d99ae1f07e629e95e115f30fb3e46fecee20eb3d14c5b9e2a94dc52da1238412`), `L0_Formal` (CVaR=+25%).

---

## 1. Executive Verdict (Unspun P1 Gate Outcome for Neon / `BC-4`)

1. **Zero Move-2 Replanning Losses on Locked Val (`0 / 24`):**
   - Across all 24 Locked Val sources (`12 true_endgame_finite` + `12 midgame_continuous_refill`), frozen `BC-4` (`L0_Formal`) had **`0 / 24` certified Move-2 replanning losses** (`L_1_compat > U_2`).
   - Even on Dev-24, the single `BC-4` Move-2 finite-proxy loss (**`p1_dev_04`**, `4/42 → 2/42`, `L`/`T` = `SCORING_PREFERENCE_IN_TOP10`, independently reproducing Astra Nine's `4/42 → 1/42` finding) **reversed under TRUE Official Jstris 9/3 continuous refill** (`16` paired CRN worlds, `R = BC-4 Beam-24`):
     - `e_1 = L`: `alt ["L","L","HD"]` vs `inc ["L","L","L","HD"]` → 6L `13.56 vs 11.38` (`inc` better by `-2.19 pcs`), 10L `21.06 vs 20.56` (`inc` better by `-0.50 pcs`).
     - `e_1 = T`: `alt ["L","L","HD"]` vs `inc ["L","L","L","HD"]` → 6L `13.13 vs 11.56` (`inc` better by `-1.56 pcs`), 10L `22.13 vs 18.81` (**`inc` better by `-3.31 pcs`, 14–1–1 wins**).
   - **Takeaway:** Finite-proxy `k = 8` no-refill replanning losses on midgame snapshots do **NOT** automatically correspond to real continuous-refill midgame losses.
2. **At Most `1 / 24` Move-1 Root Loss on Locked Val (Budget-Dead Endgame Only):**
   - On Locked Val, `BC-4` achieved the **exact single-world upper bound `U_sw`** on **`8 / 9`** non-zero entries (`2/2` midgame finite-proxy + `6/7` true endgame).
   - The sole exception is **`p1_val_11_2026121011`** (`true_endgame_finite`, `g=5, cap=3, r=5, w=-27, denom=30`), where `sw_found=4, sw_unsat=6, sw_unknown=20` (`U_sw = 24/30`) while `BC-4` Move-1 got `L_1 = U_1 = 0/30` (a Move-1 root loss on a **budget-dead endgame `w = -27`**, paralleling `p1_dev_15` `10/30 → 0/30` at `w = -42`).
3. **P1 → P2 Stop/Go Judgment (Per Sixth Review §12):**
   - Under frozen `BC-4` (`L0_Formal`), Locked Val yields **`0 / 12`** midgame losses and at most **`1 / 12`** budget-dead endgame Move-1 loss — **below the `>= 3` independent Val sources threshold required to advance to P2 on `BC-4` finite-window replanning**.
   - **Do NOT force a positive result or tune on Val.** All 24 Locked Val policies & bounds are archived in `research/p1_shared/val_protocol_out/` for **Sol** (independent cross-world checker) and **Astra** (Nine comparison on the exact same 24 Locked Val sources) to complete the joint three-branch P1 verdict.

---

## 2. Locked Val-24 Full Denominator Results (`research/p1_shared/val_protocol_out/`)

- **Execution Cost (Frozen Binary from `a22333a`):** `192.59 s` Thread CPU (`0.0535 CPU-h`), Wall `148.52 s`, Peak RSS `91,344 KiB`.
- **Regime Summary (All 24 Sources Retained in Denominator):**
  - **`true_endgame_finite` (`12` sources, ALL budget-dead `w_true ∈ [-59, -27]`):** `5/12` certified `U_sw = 0`; `6/12` `BC-4` achieves `L_2 = U_2 = U_sw`; `1/12` (`p1_val_11`) `BC-4` Move-1 `0/30` vs `sw_found = 4/30` (`20 UNKNOWN`).
  - **`midgame_continuous_refill` (`12` sources, ALL alive `w_true ∈ [+42, +61]`, `FINITE_PROXY_ONLY`):** `10/12` certified `U_sw = 0`; `2/12` (`p1_val_02`, `p1_val_06`) `BC-4` achieves `L_2 = U_2 = U_sw` (`0` Move-1 loss, `0` Move-2 loss).

| `case_id` | Regime | `g` | `cap` | `r` | `w` | Denom | `sw_FND` | `sw_UNS` | `sw_UNK` | `L1` | `U1` | `L2` | `U2` | Move-2 Gap | Status / Note | CPU (ms) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|
| `p1_val_01_2026121001` | `ENDGAME` | 6 | 1 | 6 | -43 | 20 | 0 | 20 | 0 | 0 | 0 | 0 | 0 | 0 | `ZERO_SW_UPPER` | 745.1 |
| `p1_val_02_2026121002` | `MID_PRX` | 6 | 3 | 86 | +50 | 6 | 4 | 2 | 0 | 4 | 4 | 4 | 4 | 0 | Exact match (`4/6`) | 24,196.4 |
| `p1_val_03_2026121003` | `ENDGAME` | 6 | 3 | 6 | -35 | 30 | 0 | 30 | 0 | 0 | 0 | 0 | 0 | 0 | `ZERO_SW_UPPER` | 3,308.2 |
| `p1_val_04_2026121004` | `MID_PRX` | 6 | 2 | 95 | +59 | 42 | 0 | 42 | 0 | 0 | 0 | 0 | 0 | 0 | `ZERO_SW_UPPER` | 436.7 |
| `p1_val_05_2026121005` | `ENDGAME` | 6 | 3 | 6 | -40 | 7 | 2 | 5 | 0 | 2 | 2 | 2 | 2 | 0 | Exact match (`2/7`) | 13,575.8 |
| `p1_val_06_2026121006` | `MID_PRX` | 6 | 3 | 97 | +61 | 12 | 4 | 8 | 0 | 4 | 4 | 4 | 4 | 0 | Exact match (`4/12`) | 17,568.6 |
| `p1_val_07_2026121007` | `ENDGAME` | 6 | 3 | 6 | -39 | 2 | 0 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | `ZERO_SW_UPPER` | 268.8 |
| `p1_val_08_2026121008` | `MID_PRX` | 6 | 3 | 96 | +58 | 42 | 0 | 42 | 0 | 0 | 0 | 0 | 0 | 0 | `ZERO_SW_UPPER` | 630.0 |
| `p1_val_09_2026121009` | `ENDGAME` | 6 | 3 | 6 | -48 | 42 | 0 | 42 | 0 | 0 | 0 | 0 | 0 | 0 | `ZERO_SW_UPPER` | 1,216.6 |
| `p1_val_10_2026121010` | `MID_PRX` | 6 | 3 | 89 | +53 | 2 | 0 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | `ZERO_SW_UPPER` | 53.0 |
| **`p1_val_11_2026121011`** | **`ENDGAME`** | **5** | **3** | **5** | **-27** | **30** | **4** | **6** | **20** | **0** | **0** | **0** | **0** | **0** | **Move-1 loss (`0/30` vs `>=4/30`, `w=-27`)** | **54,282.3** |
| `p1_val_12_2026121012` | `MID_PRX` | 6 | 3 | 97 | +59 | 2 | 0 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | `ZERO_SW_UPPER` | 18.5 |
| `p1_val_13_2026121013` | `ENDGAME` | 5 | 3 | 5 | -34 | 30 | 30 | 0 | 0 | 30 | 30 | 30 | 30 | 0 | Exact match (`30/30`) | 4,087.8 |
| `p1_val_14_2026121014` | `MID_PRX` | 6 | 3 | 93 | +53 | 30 | 0 | 30 | 0 | 0 | 0 | 0 | 0 | 0 | `ZERO_SW_UPPER` | 242.1 |
| `p1_val_15_2026121015` | `ENDGAME` | 6 | 3 | 6 | -33 | 7 | 5 | 2 | 0 | 4 | 5 | 5 | 5 | -1 | `BC-4` Move-2 achieves `5/7 = U_sw` | 20,224.3 |
| `p1_val_16_2026121016` | `MID_PRX` | 6 | 2 | 86 | +42 | 2 | 0 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | `ZERO_SW_UPPER` | 19.6 |
| `p1_val_17_2026121017` | `ENDGAME` | 6 | 2 | 6 | -41 | 42 | 40 | 2 | 0 | 40 | 40 | 40 | 40 | 0 | Exact match (`40/42`) | 32,230.2 |
| `p1_val_18_2026121018` | `MID_PRX` | 6 | 3 | 93 | +54 | 42 | 0 | 42 | 0 | 0 | 0 | 0 | 0 | 0 | `ZERO_SW_UPPER` | 1,026.7 |
| `p1_val_19_2026121019` | `ENDGAME` | 6 | 3 | 6 | -59 | 6 | 6 | 0 | 0 | 6 | 6 | 6 | 6 | 0 | Exact match (`6/6`) | 15,353.9 |
| `p1_val_20_2026121020` | `MID_PRX` | 6 | 1 | 97 | +59 | 2 | 0 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | `ZERO_SW_UPPER` | 6.2 |
| `p1_val_21_2026121021` | `ENDGAME` | 4 | 3 | 4 | -50 | 6 | 6 | 0 | 0 | 6 | 6 | 6 | 6 | 0 | Exact match (`6/6`) | 1,931.5 |
| `p1_val_22_2026121022` | `MID_PRX` | 6 | 3 | 95 | +58 | 30 | 0 | 30 | 0 | 0 | 0 | 0 | 0 | 0 | `ZERO_SW_UPPER` | 785.6 |
| `p1_val_23_2026121023` | `ENDGAME` | 6 | 3 | 6 | -28 | 30 | 0 | 30 | 0 | 0 | 0 | 0 | 0 | 0 | `ZERO_SW_UPPER` | 185.1 |
| `p1_val_24_2026121024` | `MID_PRX` | 6 | 3 | 88 | +49 | 12 | 0 | 12 | 0 | 0 | 0 | 0 | 0 | 0 | `ZERO_SW_UPPER` | 196.9 |

---

## 3. Neon Complete P1 CPU Accounting

| Stage | Thread CPU (s) | Thread CPU (h) | Notes |
|---|---:|---:|---|
| P1 Gate 1 (Audit + Phase 10 Post-Fix Re-Archival, `1277749`) | ~1,658.04 | ~0.4606 | Includes aborted 1-thread run + completed 2-thread run |
| P1 Gate 2 (Cross-Verify 139 + 48-Source Panel + Dev-24 Certs, `082eacb`) | 252.50 | 0.0701 | 13.87s cross-verify + 151.48s panel + 87.15s Dev-24 |
| P1 Final Validation: Dev-24 Protocol Calibration (`a22333a`, incl. 1 aborted 600s run) | ~1,006.67 | ~0.2796 | ~800s aborted L0-refill run + 206.67s frozen Beam-24-refill run |
| P1 Final Validation: **Locked Val-24 Execution** | **192.59** | **0.0535** | **148.52s wall, Peak RSS 91,344 KiB** |
| **Neon Total P1 Cumulative** | **~3,109.80** | **~0.8638** | **~21.6% of shared 4.0000 CPU-h budget** |

---

## 4. Archived Deliverables Ready for Sol & Astra

- `research/p1_shared/val_protocol_out/summary.csv` — Full 24-entry Locked Val table
- `research/p1_shared/val_protocol_out/policies_sol_compat.jsonl` — Complete conditional policies (`first_policy_nodes`, `two_policy_nodes`, `fallback = HD_TO_DEADLINE`) for all 9 non-zero Locked Val entries, ready for Sol's independent checker
- `research/p1_shared/dev_protocol_out/refill_check.jsonl` — `dev-04` paired 16-world true 9/3 continuous-refill reversal evidence
- `research/p1_shared/val_protocol_out/SHA256SUMS.txt` — Integrity manifest
