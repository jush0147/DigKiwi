# Neon New Direction Minimal Diagnostic Report: Paired-CRN Best-Arm Identification (Racing) in `root_pimc`

- **Branch:** `research/gemini-roadmap` (`main` frozen at `22c5b76`)
- **Code:** `blockfish-engine/examples/wp_crn_bai_diag.rs` (diagnostic hook `last_pimc_world_scores()` in `blockfish-engine/src/ai/beam.rs` & `mod.rs`, zero impact on `L0_Formal` decisions)
- **Data:** `research/dir_crn_bai/bai_diag_summary.txt`, `research/dir_crn_bai/SHA256SUMS.txt`
- **Diagnostic Cost:** `742.05 s` Thread CPU (`0.2061 CPU-h`), `433.21 s` Wall (2 cores), Peak RSS `12,356 KiB`

---

## 1. Motivation & Measured Bottleneck

After closing Direction B2 (cross-step `FastBoard` transition-graph caching was `0.78×–0.87×` slower with `303 MiB` bloat), we directly profiled frozen `BC-4` (`L0_Formal`, CVaR=+25%) on **2 fresh Official Jstris 100L Cheese Race games** (`seed = 2026140001, 2026140002`, 75 turns each = **150 consecutive real `s1_plus_pimc` turns**, with safe early-stop `n + r > 161` active):

- **`root_pimc` accounts for `96.2%` of all evaluated search nodes** (`S1 = 2,605,121` vs `PIMC = 66,218,630`).
- Mean `eval_k = 7.65` (max `14`) candidate roots are evaluated **uniformly** across all `16` Common Random Numbers (CRN) worlds, even when dominated roots trail by large paired-CRN margins after just `4` worlds.
- Meanwhile, **`69 / 150` (`46.0%`)** of turns have a tight top-2 margin (`<= 50` CVaR score points after 16 worlds).

---

## 2. Exact Offline Replay of Strictly Causal Paired-CRN Racing Policies (150 Real Turns)

All policies are **strictly causal** (checkpoint `w = 4` sees only worlds `0..4`; checkpoint `w = 8` sees only worlds `0..8`; final selection uses exact `L0_Formal` 16-world CVaR=+25% score among surviving roots):

| Strictly Causal Racing Policy | `root_pimc` World-Evals Saved | `root_pimc` Speedup | Exact Top-1 Agreement w/ Uniform-16 | Non-Zero Regret Turns | 16-World CVaR Regret (`mean / p95 / max`) |
|---|---:|---:|---:|---:|---:|
| `SH_4_8_top8_top4` | 25.9% | 1.35× | 100.00% | 0 / 150 | `0.00 / 0 / 0` |
| `SH_4_8_top6_top3` | 36.3% | 1.57× | 100.00% | 0 / 150 | `0.00 / 0 / 0` |
| `SH_4_8_top4_top2` | **48.9%** | **1.96×** | **100.00%** | **0 / 150** | **`0.00 / 0 / 0`** |
| `CRN_M_4_8_300_150` | 38.9% | 1.64× | 100.00% | 0 / 150 | `0.00 / 0 / 0` |
| `CRN_M_4_8_200_100` | **50.8%** | **2.03×** | **100.00%** | **0 / 150** | **`0.00 / 0 / 0`** |
| **`CRN_M_4_8_120_60`** | **59.9%** | **2.49×** | **100.00%** | **0 / 150** | **`0.00 / 0 / 0`** |
| `CRN_SE_4_8_t2.0_1.5` | 62.8% | 2.69× | 99.33% | 1 / 150 | `0.01 / 0 / 1` |
| **`CRN_SE_4_8_t1.5_1.2`** | **65.8%** | **2.92×** | **99.33%** | **1 / 150** | **`0.01 / 0 / 1`** |
| `CRN_SE_4_8_t1.0_1.0` | 68.5% | 3.17× | 96.67% | 5 / 150 | `0.23 / 0 / 16` |

---

## 3. Methodological Scope & Next Step

1. **Honest Classification:** Paired-CRN Best-Arm Identification is an **adaptive racing policy** (NOT a mathematically proved 100% bit-identical pruning theorem; e.g. `CRN_SE_4_8_t1.5_1.2` had `1/150` 1-point swap). Per Sixth Followup Review §9, end-to-end 100L validation MUST treat it as a candidate policy and measure both **real end-to-end Thread CPU** and **paired 100L piece count / left-tail distribution** on fresh unseen seeds.
2. **Why This Passed the Minimal Gate:**
   - Cuts `60% – 66%` of `root_pimc` world evaluations (`~2.3× – 2.7×` projected end-to-end `L0_Formal` speedup since `root_pimc` is `96.2%` of nodes) with **99.3% – 100.0% top-1 agreement**, **`<= 1` score-point max regret**, and **zero memory bloat** (`12.3 MiB` Peak RSS).
   - Strictly orthogonal to **Astra's A1 geometric placement cache** and **Sol's non-O + geometric lower bound** (gains multiply rather than overlap).
   - Also opens a second adaptive lever: reallocating a fraction of saved worlds (`24–32` worlds) ONLY to the `46%` of turns with tight top-2 margins (`<= 50` pts).
3. **Proposed Next Step (Step 2 — Clean End-to-End 100L A/B Validation):**
   - Implement opt-in World-Major Paired-CRN Racing (`CRN_M_4_8_120_60` and `CRN_SE_4_8_t1.5_1.2`) behind a `BeamConfig` flag (default `false`), and run a locked paired 16-game Official Jstris 100L Cheese Race A/B test on fresh unseen seeds (`2026150001..=2026150016`) measuring real end-to-end Thread CPU, Peak RSS, mean/median/best/left-tail pieces, and turn-level agreement.
