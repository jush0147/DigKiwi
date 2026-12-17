# Phase 7B Report: Real-Budget Action-Value Certificates, `non_top10` Audit & Budget-Sensitivity Diagnostic

- **Branch:** `research/gemini-roadmap` (`main` frozen at `22c5b76`)
- **Tool:** [`wp_phase7b_action_certs.rs`](../../blockfish-engine/examples/wp_phase7b_action_certs.rs)
- **GH Actions Runs:**
  - [`48043340760`](https://github.com/jush0147/DigKiwi/actions/runs/48043340760) (`430004_r10` 12/12, `500425_r10` 12/12, `430004_r16` slots `8..11`; `s4/s5` hit 90m shard limit)
  - [`48058378236`](https://github.com/jush0147/DigKiwi/actions/runs/48058378236) (4/4 shards PASS, `430004_r16` slots `0..7` completed)
- **Archived Data:** [`phase7b_action_certs.csv`](./phase7b_action_certs.csv) (all `36/36` certified root actions across 3 prefixes, `1,152` full `FastAI_Formal` rollouts)

---

## 1. Protocol & Epistemic Scope Qualifications

At each certified real-budget prefix $(I, b)$ (`430004_r10`, `500425_r10`, `430004_r16`):
1. Enumerate all finesse-reachable legal root actions $a \in \mathcal{A}(I)$ and run production `FastAI_Formal` once at root $I$ to tag `a_FA` (`rank = 0`), other actions present in `last_top_candidates()` (`top10`), and actions absent from `last_top_candidates()` (`non_top10`).
   - **Scope Qualification 1:** `last_top_candidates()` exports the **final sorted Top-10 candidates** (`beam.rs:2041`), NOT the pre-PIMC `fine_roots` gate. Thus `non_top10` strictly means *outside exported final Top-10*, not guaranteed un-evaluated by PIMC.
2. **Stage 1 Screening (`M_screen = 32`):** Screen all legal roots with fast legal `FastAI_Fast` (`H=6, B=16, W=6, endgame_solver=false`) to select 12 actions per prefix (`a_FA` + top-5 other `top10` + top-6 `non_top10`).
3. **Stage 2 Independent Certification (`M_cert = 32`):** On 32 **completely independent** held-out conditional futures (disjoint RNG), execute full production `FastAI_Formal` from $(I, a)$ up to $b + 4$ total locks, recording exact `u64` world-success bitmasks at three budgets ($b$, $b+2$, $b+4$).
   - **Scope Qualification 2:** Finite-sample empirical rates $\hat{p}_a(I, b)$ are reported alongside **exact two-sided Clopper-Pearson 95% lower confidence bounds (`CP95L`)**, distinct from zero-error analytical lower bounds.
   - **Scope Qualification 3:** All 3-budget rankings ($b$, $b+2$, $b+4$) are strictly **under the fixed executable legal continuation policy `FastAI_Formal`**, not $V_a^*(I, b)$ over all legal policies.

---

## 2. Complete Action-Value Certificate Results (`M_cert = 32` Independent Worlds)

### A. `430004_r10` ($r = 10, b = 16, w = 6$, `total_roots` screened)
| Slot | Group | `fa_rank` | Move (`ds0`) | $U^{\text{non-O}}_b$ | `<= b` (`/32`) | `CP95L` | Paired vs `a_FA` (`p_mc`) | `<= b+2` | `<= b+4` | Core-s |
| ---: | --- | ---: | --- | ---: | ---: | ---: | :---: | ---: | ---: | ---: |
| 0 | **`a_FA`** | 0 | `O(4,7,r3,h0)` (`0`) | 1.000 | **13 (40.6%)** | **23.7%** | — | **31** | **32** | 2061.7 |
| 1 | `top10` | 2 | `S(6,1,r2,h1)` (`0`) | 1.000 | 2 (6.2%) | 0.8% | `1W / 12L` (`0.003`) | 14 | 23 | 2581.3 |
| 2–5 | `top10` (4 acts) | 3–8 | various (`0`) | 1.000 | **0 (0.0%)** | 0.0% | `0W / 13L` (`0.0002`) | 0–4 | 11–24 | 2331–2946 |
| 6–11 | `non_top10` (6 acts) | -1 | various (`0`) | 1.000 | **0 (0.0%)** | 0.0% | `0W / 13L` (`0.0002`) | 0–4 | 4–17 | 2140–2975 |

### B. `500425_r10` ($r = 10, b = 13, w = 3$, `total_roots = 68`)
| Slot | Group | `fa_rank` | Move (`ds0`) | $U^{\text{non-O}}_b$ | `<= b` (`/32`) | `CP95L` | Paired vs `a_FA` (`p_mc`) | `<= b+2` | `<= b+4` | Core-s |
| ---: | --- | ---: | --- | ---: | ---: | ---: | :---: | ---: | ---: | ---: |
| 0 | **`a_FA`** | 0 | `L(7,0,r3,h1)` (`1`) | 1.000 | **2 (6.2%)** | **0.8%** | — | **27** | **31** | 1394.8 |
| 1–5 | `top10` (5 acts) | 2–6 | various (`0`) | 1.000 | **0 (0.0%)** | 0.0% | `0W / 2L` (`0.500`) | **0** | 0–10 | 1790–2405 |
| 6–11 | `non_top10` (6 acts) | -1 | various (`0`) | 1.000 | **0 (0.0%)** | 0.0% | `0W / 2L` (`0.500`) | **0** | 0–1 | 920–1569 |

### C. `430004_r16` ($r = 16, b = 25, w = 9$, `total_roots = 51`)
| Slot | Group | `fa_rank` | Move (`ds0`) | $U^{\text{non-O}}_b$ | `<= b` (`/32`) | `CP95L` | Paired vs `a_FA` (`p_mc`) | `<= b+2` | `<= b+4` | Core-s |
| ---: | --- | ---: | --- | ---: | ---: | ---: | :---: | ---: | ---: | ---: |
| 0 | **`a_FA`** | 0 | `T(6,2,r1,h0)` (`1`) | 1.000 | **6 (18.8%)** | **7.2%** | — | **20** | **30** | 3229.3 |
| 1–5 | `top10` (5 acts) | 2–6 | various (`0`) | 1.000 | **0 (0.0%)** | 0.0% | `0W / 6L` (`0.031`) | 0–3 | 0–11 | 3386–3754 |
| 6–11 | `non_top10` (6 acts) | -1 | various (`0`) | 1.000 | **0 (0.0%)** | 0.0% | `0W / 6L` (`0.031`) | **0** | 0–7 | 2245–2660 |

---

## 3. Key Findings & Stopping Decisions (`§10.1`, `§10.3`, `§11.2 C`)

1. **`a_FA` Dominates Every Alternative Across All 3 Prefixes Under Fixed `FastAI_Formal` Continuation (`[E]`):**
   - Across all 33 non-`a_FA` certified actions (`15` other `top10` + `18` `non_top10`), only **one** action (`430004_r10` slot 1: `2/32` vs `13/32`, `1W/12L`, $p = 0.003$) achieved any `<= b` success; all other 32 actions scored **`0/32`**.
   - All **18/18 `non_top10`** actions scored **`0/32` at `<= b`** (`0/576` rollouts) and **`0/32` at `<= b+2`** on `500425_r10` and `430004_r16`.
   - **Decision (`§11.2 C`):** Stop expanding candidate retention beyond the exported Top-10 at these `r <= 16` real-budget entries.
2. **Zero Budget-Induced Ranking Reversal Under Fixed `FastAI_Formal` Continuation (`§10.3`, `[E]`):**
   - At all 3 geometric states $I$, `a_FA` is the unanimous #1 action across tight ($b$), medium ($b+2$), and loose ($b+4$) budgets (`13/31/32`, `2/27/31`, `6/20/30` vs next best `2/14/24`, `0/0/10`, `0/3/11`).
   - Per §10.3's explicit stopping criterion (*"若小域中沒有出現任何預算相關的動作差異... 也應降低此方向的實作優先度"*), this lowers the priority of budget-conditioned root reranking over fixed `FastAI_Formal` continuation at `r <= 16`.
3. **Non-O Upper Bound Non-Discriminative at `w >= 3` (`§10.2`, `[E]`):**
   - All 36 actions have $U^{\text{non-O}}_b = 1.000$ at these entries (`w = 3..9`), confirming that the 7-bag non-O bound serves as a safe early-abort zero-bound when `w` approaches the O-piece floor, rather than a root-action pruner at `w >= 3`.
