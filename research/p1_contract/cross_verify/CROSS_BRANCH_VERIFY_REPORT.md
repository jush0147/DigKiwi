# Cross-Branch P1 Gate 1 Verification Report (Neon ↔ Astra & Sol)

- **Verifier:** Neon (`wp_p1_contract_audit --eval-jsonl`, `research/gemini-roadmap` commit `1277749`)
- **Pinned Sibling Snapshots Verified:**
  - **Astra:** `08571af688972fe628c7586aa980dc2104e97715` (`research/astra-codex-local-experts`, `research/nine/p1/README.md`)
  - **Sol:** `5d54654e3bb0908e1baf78297bfe09ddadd5831d` (`research/sol-codex-local-experts`, `research/sol_p1/REPORT.md`)
- **Archived Data:**
  - Input cases: `research/p1_contract/cross_verify/astra_sol_cases.jsonl` (139 fixed-sequence finite-window queries)
  - Neon certificates: `research/p1_contract/cross_verify/astra_sol_certs.jsonl`
- **Total Thread CPU:** `13.867 s` (`0.0039 CPU-h`), **Peak RSS:** `20,492 KiB`

---

## 1. Verification Summary (`139 / 139` Consistent, `0` Contradictions, `0` `UNKNOWN`)

| Source Suite | Queries | Neon `FOUND` | Independent `Stacker` `PASS` | Neon `UNSAT` | Neon `UNKNOWN` | Sibling Archived Verdict | Thread CPU (ms) |
|---|---:|---:|---:|---:|---:|---|---:|
| Astra `negative.json` | 9 | 0 | 0 | **9** (`PROVED_UNSAT_PHYS_1ROW`) | 0 | Astra `astra_p1.rs`: `9/9 UNSAT` | 1,434.4 |
| Astra `positive_controls.json` | 19 | **19** | **19/19** | 0 | 0 | Astra `tree.json`: `19/19 FOUND` | 1,822.5 |
| Sol `13718432007` (7 worlds) | 7 | **4** | **4/4** | **3** | 0 | Sol: `L = 4/7, U = 4/7` | 246.9 |
| Sol `13462831001` (12 worlds) | 12 | **12** | **12/12** | 0 | 0 | Sol: `L = 12/12, U = 12/12` | 8,959.8 |
| Sol `13462831112` (30 worlds) | 30 | **23** | **23/23** | **7** | 0 | Sol: `L = 23/30, U = 23/30` | 245.7 |
| Sol `13762741001` (20 worlds) | 20 | **14** | **14/14** | **6** | 0 | Sol: `U_geom = 14/20`, recovered `L = 13/20` | 1,117.8 |
| Sol `13718432008` (42 worlds) | 42 | **42** | **42/42** | 0 | 0 | Sol: cross-world `L = 40/42, U = 40/42` | 39.4 |
| **TOTAL** | **139** | **114** | **114/114** | **25** | **0** | **100% Consistent** | **13,866.6** |

---

## 2. Explicit Distinction: Single-World `FOUND / UNSAT` vs Legal Conditional Policy Bounds

Neon's `--eval-jsonl` evaluates each fixed piece sequence independently in a finite no-refill window (`k_window` locks):

- **Valid Mathematical Implication:**
  $$\text{Legal Conditional Policy Upper Bound } U_{\text{legal}} \;\le\; U_{\text{single-world}} = \frac{\#\text{FOUND} + \#\text{UNKNOWN}}{|\text{support}|}.$$
  Whenever Neon certifies `UNSAT` for a world, no legal conditional policy can succeed in that world under the same finite no-refill budget.
- **Non-Equivalence (Clearly Illustrated by Sol's Two Conflict Cases):**
  - On `13718432008`, Neon proves `42/42` worlds are individually physically solvable (`U_single_world = 42/42`), while Sol's cross-world compatibility upper bound is strictly tighter at **`40/42`** because no single legal first/second-move prefix covers all 42 worlds simultaneously.
  - On `13762741001`, Neon proves `14/20` worlds are individually physically solvable (`6/20` `UNSAT`), while Sol's recovered legal conditional policy achieves **`13/20`** (`SL` unknown under fixed 2-lock prefix).
- **No Extrapolation to Continuous Refill:** All 139 queries above are finite no-refill tasks and MUST NOT be extrapolated to continuous-refill midgame or 100L record success rate.
