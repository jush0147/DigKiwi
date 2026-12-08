# Phase 5A & 5B Report: Independent Physical Witness Certification (`161` / `160` pcs) & Multi-Path Non-Anticipative Compatibility / Static Policy Synthesis

- **Branch:** `research/gemini-roadmap` (`main` frozen at `22c5b76`)
- **Phase 5A Tool:** [`wp_phase5a_witness_cert.rs`](../../blockfish-engine/examples/wp_phase5a_witness_cert.rs) (local deterministic execution)
- **Phase 5B Tool:** [`wp_phase5b_path_compat.rs`](../../blockfish-engine/examples/wp_phase5b_path_compat.rs) — GH Actions Run [`48014701055`](https://github.com/jush0147/DigKiwi/actions/runs/48014701055) (6/6 shards PASS, 3m 27s)
- **Archived Artifacts:**
  - Phase 5A physical certificates: [`cert_430004_161pcs.csv`](./cert_430004_161pcs.csv), [`witness_500425_160pcs.csv`](./witness_500425_160pcs.csv), [`cert_500425_160pcs.csv`](./cert_500425_160pcs.csv)
  - Phase 5B 6-prefix data: [`phase5b_compat_6pref.csv`](./phase5b_compat_6pref.csv)

---

## 1. Phase 5A: Independent Physical Replay Certificates (`161` & `160` Pieces)

Both Oracle witnesses were independently replayed from move 1 on brand-new `Stacker::new(Ruleset::jstris_180().into(), BSConfig::jstris_100l(Some(seed)))` instances, asserting exact step-by-step piece lock, Hold, lines, garbage cleared, §2.1 `9/3` refill, cap height, zero top-out, and exact cell conservation $4n = g + 10c + A + \ell$:

| Seed | Generator | Pieces ($n$) | $g$ | O Locks | Non-O $Z$ | Normal Clears ($c$) | Holds | 180° Inputs | Max $H$ | Final Cells ($A$) | Lost ($\ell$) | Final Bitmap | Cell Accounting |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |
| `430004` | `A4_oracle_24` | **161** | 100 | 23 | 38 | 54 | 48 | 57 | 16 | 4 | **0** | `99` | $644 = 100 + 540 + 4 + 0$ |
| `500425` | `A2_oracle_16` | **160** | 100 | 22 | 38 | 53 | 50 | 52 | 15 | 10 | **0** | `ef:e` | $640 = 100 + 530 + 10 + 0$ |

- **Scope Qualification (per GPT-6 Pro §11.2 A):** Both are **simulator-verified physical rule certificates** (`Ruleset::jstris_180` + `BSConfig::jstris_100l`, PCG PRNG). Official Jstris client PRNG seed support and client-side key-timing replay remain separately uncertified.

---

## 2. Phase 5B: Multi-Path Non-Anticipative Compatibility & Exact §9.2 Static Policy Synthesis

Six real-budget prefixes (`r10`, `r16`, `r24`) were extracted uninterrupted from move 1 of certified `430004` and `500425` (exact continuous `BagTracker` phase preserved). For each prefix, `M_train = 64` training and `M_test = 64` completely independent held-out conditional futures were sampled consistent with exact `(board, hold, Next-5, bag_mask, bottom_hole)`.
Per-world catalogs used a budget-bounded (`<= b`) exact-§2.1-`9/3` beam (`width = 192/256`) with lossless non-O pruning (up to `K = 16` diverse verified paths per world; worlds with sufficient non-O but 0 found paths are explicitly marked `UNKNOWN`, never infeasible). The §9.2 MIP was solved **exactly** via bottom-up tree DP over strict legal observation histories (zero scenario ID / hidden future leakage).

| Prefix | $n$ | $r$ | $b$ | $w$ | `Dead` | `Unk` | `Feas` (`/64`) | `AvgP` | `K1` | `K4` | `K16` (`K16/Feas`) | `PolN` | `ShrN` (`Shr/Pol`) | `BC4_tr` | `CAT_tr` | **`BC4_te`** | **`CAT_te`** | `TeHit` (`/64`) | `sec` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: | ---: | :---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `430004_r10` | 145 | 10 | 16 | 6 | 0 | 27 | **37** (57.8%) | 10.00 | 24 | 25 | **25** (67.6%) | 348 | **3** (0.9%) | 14 | 25 | **12** | **12** | 64 | 40.4 |
| `430004_r16` | 136 | 16 | 25 | 9 | 0 | 42 | **22** (34.4%) | 10.18 | 15 | 15 | **15** (68.2%) | 342 | **8** (2.3%) | 0 | 15 | **1** | **1** | 64 | 81.3 |
| `430004_r24` | 124 | 24 | 37 | 13 | 0 | 44 | **20** (31.2%) | 11.55 | 6 | 8 | **9** (45.0%) | 303 | **5** (1.7%) | 0 | 9 | **1** | **1** | 64 | 157.2 |
| `500425_r10` | 148 | 10 | 13 | 3 | 0 | 56 | **8** (12.5%) | 8.38 | 8 | 8 | **8** (100.0%) | 92 | **4** (4.3%) | 0 | 8 | **0** | **1** | 46 | 42.3 |
| `500425_r16` | 139 | 16 | 22 | 6 | 0 | 63 | **1** (1.6%) | 11.00 | 1 | 1 | **1** (100.0%) | 22 | **0** (0.0%) | 1 | 2 | **0** | **0** | 64 | 65.9 |
| `500425_r24` | 124 | 24 | 37 | 13 | 0 | 64 | **0** (0.0%) | 0.00 | 0 | 0 | **0** | 0 | 0 | 0 | 0 | **0** | **0** | 0 | 123.5 |

---

## 3. Key Findings & §11.2 B Stopping Decision

1. **Shared Legal Early Decisions Exist & Multi-Path Reduces Arbitrary Conflict (`[E]`):**
   - At `430004_r10` and `430004_r16`, a single non-anticipative legal policy covers **67.6% (`25/37`)** and **68.2% (`15/22`)** of oracle-feasible training futures; at `500425_r10` (`w = 3`), **100% (`8/8`)**.
   - At `430004_r24`, expanding per-world catalog diversity from `K = 1 → 4 → 16` increased exact legal coverage from **`6 → 8 → 9`** (`+50%`), directly confirming GPT-6 Pro §8.2's point that part of single-teacher conflict is arbitrary multi-solution selection.
2. **§11.2 B Stopping Condition Triggered for Static Offline Exact-`ObsKey` Policy Tables (`[E]`):**
   - Across all non-trivial prefixes, **`shared_nodes / policy_nodes` is only `0.9%–4.3%`** (`3/348`, `8/342`, `5/303`, `4/92`): after 1–2 moves, revealing 1 piece (`~4–7` choices) × 0–1 hole (`~9` choices) fans out the exact observation key into singleton 1-world-per-branch leaves.
   - Consequently, on **independent held-out `M_test = 64` conditional futures**, the static lookup policy + `BC-4` fallback achieved **`15 / 384`** vs pure `BC-4` **`14 / 384`** (virtually zero out-of-sample gain despite `64/64` root/ply-1 hits), because test futures exit the static table after ply 1–2 into `BC-4` fallback.
   - **Decision:** **STOP** expanding static offline exact-`ObsKey` lookup tables (directly honoring §11.2 B).
3. **Sharp New Quantitative Target Exposed for Online Real-Budget Control (`[E]`):**
   - On `430004_r10`, `430004_r16`, and `430004_r24`, the oracle-feasible rate on conditional futures is **`57.8%`, `34.4%`, `31.2%`**, whereas the legal `BC-4` fallback only converts **`18.8%` (`12/64`), `1.6%` (`1/64`), `1.6%` (`1/64`)**!
   - **Next Step (Phase 5C):** Test an **Online Receding-Horizon Real-Budget Feasibility Controller** (at every move `t`, directly maximize `Pr_ω(∃ verified <= b_t continuation)` over `M_online` CRN conditional futures consistent with current `(I_t, b_t)`!) on the exact same independent `M_test` conditional futures to test how much of that `1.6% → 34.4%` (`r16`) and `18.8% → 57.8%` (`r10`) gap is genuinely recoverable online under strict legal Next-5!
