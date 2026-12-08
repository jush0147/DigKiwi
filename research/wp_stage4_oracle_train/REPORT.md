# Stage 4 Report: Oracle-Guided Official 180° Value Training (`BC-5-o180`) & 32-Seed Strict Legal Next-5 A/B/C Evaluation

- **Branch:** `research/gemini-roadmap` (`main` frozen at `22c5b76`, `models/spatial_bc4.txt` untouched)
- **Data Collection (Stage 4A v2):** [`wp_stage4_oracle_collect.rs`](../../blockfish-engine/examples/wp_stage4_oracle_collect.rs) — GH Actions Run `47996588688` (8/8 shards PASS, 21m 08s)
- **Trainer:** [`bc5_train.rs`](../../blockfish-engine/examples/bc5_train.rs) (fixed to select best checkpoint by lowest `val_huber` when `w_rank <= 0.0`)
- **Evaluation (Stage 4B):** [`wp_stage4b_eval_ab.rs`](../../blockfish-engine/examples/wp_stage4b_eval_ab.rs) — GH Actions Run `47999830817` (8/8 shards PASS, 42m 33s)
- **Raw Data & Artifacts:**
  - 161-piece existence witness trajectory: [`../wp_stage3c_info_decomp/witness_430004_161pcs.csv`](../wp_stage3c_info_decomp/witness_430004_161pcs.csv) (`seed = 430004`, `A4_oracle_24`, 161 moves, bit-for-bit reproducible)
  - Trained models: [`models/spatial_bc5_o180_val.txt`](../../models/spatial_bc5_o180_val.txt), [`models/spatial_bc5_o180_joint.txt`](../../models/spatial_bc5_o180_joint.txt)
  - Stage 4B raw CSV: [`stage4b_abc_32g.csv`](./stage4b_abc_32g.csv) (`96` full uninterrupted legal Next-5 Official 180° games: `32` untouched seeds `450001..=450032` × `3` arms)

---

## 1. Stage 4A: Dataset & Training Summary

- **Oracle Data (`512` `A2_oracle_16` Official 180° games, seeds `500001..=500512`):**
  - `512 / 512` completed (`0` top-outs), Mean = **`172.25` (`SD = 3.61`)**, Min = **`160`**, Max = `181`, `<= 161`: `1`, `<= 165`: `15`, `<= 170`: `151`.
  - Extracted **`87,678` `VAL`** rows and **`17,452` `PAIR`** rows using exact `beam.rs::hand_piece` and `beam.rs::avail_mask_from_q` semantics + `BagTracker` + post-spawn `PAIR` boards (strictly legal Next-5 features, zero future-piece leakage).
- **Training Metrics (Game-disjoint 90/10 split, warm-started from `BC-4`):**
  - `BC-4` init: `val_huber = 4.6072`, `val_mae = 3.1522` pcs, `val_pair_acc = 71.18%`.
  - **`M1_o180_val`** (`w_val=1.0, w_rank=0.0, lr=5e-4, l2_anchor=2e-3`, best-`val_huber` epoch 8): `val_huber = 2.5805` (`val_mae = 2.0646` pcs, `-34.5%` MAE), `val_pair_acc = 65.01%`.
  - **`M2_o180_joint`** (`w_val=0.05, w_rank=1.0, lr=1.5e-4, l2_anchor=1e-2`): `val_huber = 3.1125` (`val_mae = 2.3690` pcs), `val_pair_acc = 68.90%` (never exceeded `BC-4`'s `71.18%` due to irreducible teacher-student information mismatch on Oracle pairs).

---

## 2. Stage 4B: Strict Legal Next-5 Official 180° Paired A/B/C Results (`N = 32` Untouched Seeds `450001..=450032`)

All three arms used the exact same formal Official 180° search (`H=10, B=36, W=16, #13A cvar=+25, jstris_official_rules=true, no_hallucinated_goal=true`):

| Arm | Completed | Top-outs / Stalls | Mean (Completed) | SD | Min | P10 | P50 | P90 | Max | `nonO_Z` | Paired `Δ` vs `M0_bc4` (`95% CI`) | W / L / T |
| --- | :---: | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| **`M0_bc4`** (Baseline) | **32 / 32** | 0 / 0 | **184.53** | **4.72** | **172** | 180.0 | 185.0 | **190.0** | **193** | 58.53 | — | — |
| `M1_o180_val` | 1 / 32 | 10 / 21 | 245.00 | — | 245 | — | — | — | 245 | 110.00 | Catastrophic collapse | — |
| `M2_o180_joint` | 32 / 32 | 0 / 0 | 184.66 | 5.99 | 175 | **176.1** | 185.0 | 191.9 | 200 | 58.50 | `+0.12 ± 2.76` (`t = +0.09`) | 14 / 17 / 1 |

---

## 3. Diagnosis & Stop Gate

1. **Off-Policy Distribution Shift Explains `M1_o180_val`'s Collapse (`1/32` Completed):**
   - Although `M1_o180_val` reduced validation MAE on `A2_oracle_16` states by `-34.5%`, `A2_oracle_16` almost exclusively visits clean, low-cap states where a 16-ply full-info beam can dig out cleanly.
   - Regressing purely on off-policy Oracle states eroded `BC-4`'s learned penalties on messy / high-cap states that a legal Next-5 agent inevitably encounters, causing severe stalling (`21/32`) and top-outs (`10/32`).
2. **Teacher-Student Information Mismatch Explains `M2_o180_joint`'s Null Result (`+0.12 ± 2.76` pcs):**
   - Even with strong `BC-4` L2 anchoring (`1e-2`) and `100%` completion, `A2_oracle_16` preference pairs depend on hidden pieces/holes beyond Next-5 and failed to improve over `BC-4` (`val_pair_acc` stayed below `BC-4`'s `71.18%`, and legal Next-5 play tied `BC-4` with higher variance `SD = 5.99` vs `4.72`).
3. **Decision Gate:** **STOP** off-policy Oracle-trajectory value distillation (`BC-5-o180`). Retain `BC-4 + H10/B36 + #13A` as the Official 180° legal Next-5 baseline (`main` remains frozen at `22c5b76`).
