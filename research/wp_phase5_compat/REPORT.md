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
   - **Next Step (Phase 5C):** Test an **Online Receding-Horizon Real-Budget Feasibility Controller** (at every move `t`, directly maximize `Pr_ω(∃ verified <= b_t continuation)` over `M_online` CRN conditional futures consistent with current `(I_t, b_t)`!) on the exact same independent `M_test` conditional futures.

---

## 4. Phase 5C: Online Receding-Horizon Real-Budget Feasibility Controller (`max_a Pr(∃ <= b_t)`)

- **Tool:** [`wp_phase5c_online_budget.rs`](../../blockfish-engine/examples/wp_phase5c_online_budget.rs) — GH Actions Run [`48015716774`](https://github.com/jush0147/DigKiwi/actions/runs/48015716774) (4/4 shards PASS)
- **Archived Data:** [`phase5c_online_budget_4pref.csv`](./phase5c_online_budget_4pref.csv)
- **Protocol:** On the **exact same `M_test = 64` independent held-out conditional futures** per prefix (zero leakage, strict legal Next-5 at every ply), at each move `t` sample `M_online = 16` CRN conditional futures consistent with `(I_t, bag_mask_t, b_t)`, run ONE shared multi-root budget-bounded (`<= b_t`) beam per sampled world (`beam_w = 160` for `r10/r16`, `128` for `r24`, exact §2.1 `9/3` + lossless non-O pruning) to obtain the set `S_w` of feasible legal root actions, and select `a* = argmax_a |{w : a ∈ S_w}|` (tie-broken by 1-ply `BC-4`, fallback to 3-ply `legal_bc4_move` if `max_c == 0`).

| Prefix | $r$ | $b$ | $w$ | `beam_w` | `BC4_3ply` (`/64`) | **`Online_Budget`** (`/64`) | Both | Paired (`W / L`) | Exact McNemar $p$ | Wall (`s` / `s/w`, 4T) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: | ---: | ---: |
| `500425_r10` | 10 | 13 | 3 | 160 | 0 (0.0%) | **13 (20.3%)** | 0 | **13W / 0L** | **`2.44 × 10^-4`** | 81.4s (`1.27 s/w`) |
| `430004_r10` | 10 | 16 | 6 | 160 | 12 (18.8%) | **18 (28.1%)** | 11 | **7W / 1L** | `7.03 × 10^-2` | 298.2s (`4.66 s/w`) |
| `430004_r16` | 16 | 25 | 9 | 160 | 1 (1.6%) | **8 (12.5%)** | 0 | **8W / 1L** | **`3.91 × 10^-2`** | 708.1s (`11.06 s/w`) |
| `430004_r24` | 24 | 37 | 13 | 128 | 1 (1.6%) | 1 (1.6%) | 0 | `1W / 1L` | `1.00` | 1370.6s (`21.42 s/w`) |
| **Subtotal `r <= 16` (`N=192`)** | — | — | — | 160 | **13 (6.8%)** | **39 (20.3%, 3.00×)** | 11 | **28W / 2L** | **`8.68 × 10^-7`** | — |
| **Total All 4 (`N=256`)** | — | — | — | — | **14 (5.5%)** | **40 (15.6%, 2.86×)** | 11 | **29W / 3L** | **`2.56 × 10^-6`** | — |

### Phase 5C Findings & Necessary Fairness Control (Phase 5D)
1. **Online Real-Budget Feasibility Control Works Strongly at `r <= 16` (`[E]`):** On held-out conditional futures with `r <= 16` (`N = 192`), `Online_Budget` tripled `<= 161` completion from `6.8% → 20.3%` (`28W / 2L`, exact McNemar $p = 8.68 \times 10^{-7}$), including `0/64 → 13/64` (`13W / 0L`) on ultra-tight `500425_r10` (`w = 3`) and `1/64 → 8/64` (`8W / 1L`) on `430004_r16` (`w = 9`), where static offline exact-`ObsKey` tables failed (`1/64`).
2. **Horizon Attenuation at `r = 24, b = 37` (`[E]`):** At `b = 37` plies, a single width-128 multi-root beam (`max_per_root = 10`) rarely penetrates to `rem_g == 0`, collapsing to `1/64` (identical to fallback) at `21.4 s/w`.
3. **Baseline Fairness Audit (`§11.2 C` & `§11.4`, Motivating Phase 5D):** The Phase 5C baseline `legal_bc4_move` was a lightweight 4-world 3-ply beam (`width = 10`), NOT the full production `FastAI_Formal` (`BC-4 + H=10, B=36 + W=16 + #13A cvar=+25 + endgame_solver`). Before attributing the 3.0× gain solely to the `max_a Pr(∃ <= b_t)` objective, **Phase 5D** (`wp_phase5d_fair_head2head.rs`) runs a strictly fair head-to-head against production `FastAI_Formal` on the exact same `M_test = 64` held-out worlds for `r <= 16`, with exact per-arm CPU core-seconds and `ms/move` accounting.

---

## 5. Phase 5D: Strictly Fair Head-to-Head vs Production `FastAI_Formal` (`§11.2 C` & `§11.4`)

- **Tool:** [`wp_phase5d_fair_head2head.rs`](../../blockfish-engine/examples/wp_phase5d_fair_head2head.rs) — GH Actions Run [`48020474067`](https://github.com/jush0147/DigKiwi/actions/runs/48020474067) (6/6 shards PASS, 28m 14s wall)
- **Archived Data:** [`phase5d_fair_h2h_r16.csv`](./phase5d_fair_h2h_r16.csv)
- **Protocol:** On the **exact same `M_test = 64` independent held-out conditional futures** per prefix (`N = 192` total), directly compare:
  - **Arm A (`FastAI_Formal`)**: Production strict legal Next-5 `FastAI` (`BC-4 + H=10, B=36 + W=16 + #13A cvar=+25 + endgame_solver=true + bag_det_extend=true`).
  - **Arm B (`Online_Budget`)**: Online receding-horizon binary feasibility voting (`M_online = 16, beam_w = 160`, falling back to identical `FastAI_Formal` when `max_c == 0`).

| Prefix (`N=64`) | $r$ | $b$ | $w$ | **`FastAI_Formal`** | `Online_Budget` | Both | Paired (`Onl W / FA W`) | Exact McNemar $p$ | `FastAI` CPU (`s/mv`) | `Online` CPU (`s/mv`) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | :---: | ---: | ---: | ---: |
| `500425_r10` | 10 | 13 | 3 | **11 (17.2%)** | **11 (17.2%)** | 9 | `2W / 2L` | `1.000` | `2584.6s` (`3.90s`) | `1725.0s` (`2.59s`, `-33.3%`) |
| `430004_r10` | 10 | 16 | 6 | **22 (34.4%)** | 20 (31.2%) | 19 | `1W / 3L` | `0.625` | `3326.4s` (`3.71s`) | `2074.5s` (`2.39s`, `-37.6%`) |
| `430004_r16` | 16 | 25 | 9 | **15 (23.4%)** | 6 (9.4%) | 3 | `3W / 12L` | **`0.0352`** | `6247.8s` (`4.40s`) | `5736.6s` (`4.39s`, `-8.2%`) |
| **Total (`N=192`)** | — | — | — | **48 (25.0%)** | **37 (19.3%)** | 31 | **`6W / 17L`** | **`0.0347`** | `12158.8s` (`4.08s`) | `9536.1s` (`3.36s`, `-21.6%`) |

### Phase 5D Findings & Stopping Decision
1. **Phase 5C Confounder Exposed & Standalone Binary Feasibility Voting Stopped (`§11.2 C`, `[E]`):**
   - Phase 5C's `3.0×` jump (`13/192 → 39/192`) was an artifact of comparing against lightweight 3-ply `legal_bc4_move`. Against production `FastAI_Formal`, standalone shared-beam binary feasibility voting (`Online_Budget`) is **significantly worse** (`37/192` vs `48/192`, `6W / 17L`, exact McNemar $p = 0.0347$), especially at `430004_r16` (`6/64` vs `15/64`, `3W / 12L`, $p = 0.0352$), where a single shared width-160 multi-root beam (`max_per_root = 13`) is too narrow per root across 25 plies.
   - **Decision:** **STOP** standalone shared-beam binary feasibility voting (`wp_phase5c`/`5d`). (Note: this stops this specific narrow-beam binary-voting prototype, not all real-budget control formulations.)
2. **Critical Bottleneck Discovery (`[E]`):**
   - Production strict legal Next-5 `FastAI_Formal` already converts **`23.4%` (`15/64`)** of independent held-out conditional futures at `430004_r16` (`r=16, w=9`) and **`34.4%` (`22/64`)** at `430004_r10` (`r=10, w=6`) into `<= 161` wins (~60–68% of the Phase 5B finite-width oracle-feasible rates; note this does **not** prove endgame conversion is at the theoretical legal optimal ceiling).
   - Yet from move 1 (`r = 100`), `FastAI_Formal` averages `184.53` pieces (`Min = 172`) and hits `U_nonO == 0` at mean `g = 66.5` (`r = 33.5`), never reaching `r = 16` with `w >= 9`.
   - **Conclusion:** Phase 5D strongly supports **raising upstream (`r = 100 → 16`) research priority**, since `FastAI_Formal` (`H=10, B=36`) trails `430004` by ~19 pieces over the first 84 garbage lines (`155` vs `136`) and even under 100% full info (`F_both = 180.84`) trails `A2_oracle_16` (`H=16, B=256`, `171.50`) by `9.34` pieces.
   - **Next Step (Phase 6A):** Directly test **Strict Legal Next-5 Upstream Search-Architecture Scaling** (replacing `FastAI_Formal`'s Stage-0-pruned `H=10, B=36` with unpruned shared-root CRN-PIMC at `H=12/B160` and `H=16/B256` using the exact `beam.rs` `cvar=+25` formula and observable-state CRN seed) on full uninterrupted 100L games from move 1 (`430001..=430016`), measuring how much of the `-9.34`-piece `F_both → A2` search-architecture gap is genuinely recoverable under strict legal Next-5.


