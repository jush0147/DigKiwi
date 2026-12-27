# Strong-Policy 2–3 Step Non-Clairvoyant Lookahead via `V2-Lite` — Results (Negative / No-Go)

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/strong-2step-lookahead`
- **Baseline**: `aa5d0274418f78776b827754af707f13d8f6adf7` (`origin/main`)
- **Pre-publish `critical:correctness` Check**: Only #146 open (unrelated).

## 1. Motivation & Go/No-Go Bar
- #234 (`ONCR`, `N = 148`) showed that a 4-PPS-feasible weak policy (`L4_w32_leaf_h4`, `216.6` inf-100L) is too weak (~34 pieces below `wide_v2_48_net`) to deliver a real 100L gain (`-0.080 ± 0.590` confirm / `-0.446 ± 0.477` pooled).
- Opus #212 showed that **2–3 legal steps of a strong policy (`V2 Wide 12`) + settlement, blended with `V2 Wide`'s score**, yields `+0.71%` to `+0.86%` offline.
- **Question**: Can we compress `V2 Wide 12` by 6–14× into a `V2-Lite` policy (`<= 10 ms/step` 1-core, same strength) and run 2–3 step strong-policy non-clairvoyant lookahead inside 4-PPS (`< 250 ms`)?
- **Go/No-Go Bar**: Must achieve positive 5-fold OOF flip gain on an independent strong non-clairvoyant Eval Oracle within 4-PPS latency before spending compute on a blind 100L benchmark.

## 2. Stage 1: `V2-Lite` Strength vs Speed Pareto Frontier (32 Calibration Games, inf-100L, strict Next-5 + `h4`)
| Config | Overflows | Pieces/100L | 1-core ms/step | Speedup vs `w12_b128_h10` |
|---|---:|---:|---:|---:|
| **`V2L_w4_b32_h7_f12`** | 0/32 | **200.03** | **3.86 ms** | **13.7×** |
| `V2L_w4_b48_h8_f16` | 0/32 | 200.22 | 6.25 ms | 8.5× |
| **`V2L_w6_b48_h8_f16`** | 0/32 | **197.88** | **8.57 ms** | **6.2×** |
| `V2L_w6_b64_h8_f16` | 0/32 | 198.78 | 10.92 ms | 4.9× |
| **`V2L_w8_b64_h8_f16`** | 0/32 | **196.50** | **14.11 ms** | **3.8×** |
| `V2L_w8_b96_h9_f24` | 0/32 | 197.62 | 23.79 ms | 2.2× |
| `V2L_w12_b96_h9_f24` | 0/32 | 196.62 | 34.20 ms | 1.5× |
| `V2L_w12_b128_h10` | 0/32 | 198.12 | 53.01 ms | 1.0× |

*Note*: `V2L_w6_b48_h8_f16` matches full `V2L_w12_b128_h10` strength (`197.88` vs `198.12`, **18.7 pieces stronger** than #234's `L4_w32_leaf_h4` `216.62`) at **6.2× the speed**.

## 3. Stage 2: 80-Board Close-Move Audit (`rem > 18`, `gap < 150` milli-rows, disjoint CRN futures)
- **Eval Oracle**: Strictly non-clairvoyant `V2L_w8_b64_h8_f16` (`196.50` inf-100L), `T = 6` steps, `K = 32` (split 16+16), `0/5,120` overflows.
- **Exact step-1 deduplication** enabled when `dug == 0` (at most 7 distinct visible states instead of `K`).

### 3a. Mechanistic Discovery: 0-Ply Next-5-Blind Settlement Fails Catastrophically (`diag_80.jsonl`)
Settling at `T = 2..3` with raw 0-ply `flux+leaf+net` (blind to visible Next-5 pieces) produced massive `±1.0–1.5`-row combo-setup artifacts and **negative correlation** with the 6-step oracle across all 4 configs (`r = -0.079` to `-0.221`, direct flip `-0.019` to `-0.027` rows/dec).

### 3b. Fixed with Next-5-Aware 4-Ply Non-Clairvoyant Settlement (`settle_known4_milli`, `diag_80_s4.jsonl`)
Replacing 0-ply settlement with a 4-ply known-pieces-only beam (`w=32, top-8 net`, `~+7 ms`) immediately fixed the correlation sign (`r` jumped from `-0.221` to **`+0.346`** on 3-step `S2`), **but all 4 4-PPS-feasible configs still failed 5-fold OOF**:

| Config | 4-core ms (max) | `r(dv, Oracle)` | Direct `dv > 0` | **5F-OOF Blend (`dv` + `gap`)** |
|---|---:|---:|---:|---:|
| `S1_fast_2step_K24` | 76.7 (117.5) | +0.0915 | 19f `+0.0061 [-0.0218, +0.0338]` | 9f **`-0.0134 [-0.0344, +0.0009]`** |
| `S2_fast_3step_K20` | 101.4 (164.6) | **+0.3462** | 19f `+0.0067 [-0.0149, +0.0299]` | 9f **`-0.0109 [-0.0248, +0.0002]`** |
| `S3_med_2step_K16` | 104.8 (178.7) | +0.0895 | 20f `+0.0070 [-0.0196, +0.0327]` | 10f **`-0.0113 [-0.0325, +0.0021]`** |
| `S4_med_3step_K12` | 126.7 (250.7) | **+0.3143** | 18f `+0.0011 [-0.0217, +0.0255]` | 10f **`-0.0152 [-0.0305, -0.0027]`** |

*(Oracle split-half `16 vs 16`: `r = +0.5115`, direct flip `+0.0020 [-0.0227, +0.0272]`.)*

## 4. Decision & Takeaway
- **No-Go (blind 100L test skipped)**: None of the 4-PPS-feasible `V2-Lite` 2–3 step lookahead configs pass 5-fold OOF, while adding `77–127 ms` on close moves (pushing combined latency to `162–212 ms`, max `>250 ms`).
- **Complete Map of Online Search-Side De-Clairvoyance under 4-PPS Pure CPU**:
  1. 0-step non-clairvoyant (#230): too shallow (`+0.312 ± 0.745`).
  2. 1-step replan (#177/#180): still clairvoyant on steps 2..10 (`+0.083 ± 0.736`).
  3. 8-step weak-policy rollout (#234, `N=148`): policy gap (~34 pieces) cancels gain (`-0.080 ± 0.590` confirm / `-0.446 ± 0.477` pooled).
  4. 2–3 step strong-policy `V2-Lite` lookahead (this study): 6–14× speedup is still insufficient to reach low-variance `K >= 36` inside 4-PPS (`5F-OOF < 0` at `K = 12..24`, `77–127 ms`).
- **Conclusion**: Online search-side de-clairvoyance hits a hard compute-vs-variance wall at 4-PPS pure CPU; de-clairvoyance must be amortized offline into learned weights (aligning with Opus's #212 TD(n) direction).
