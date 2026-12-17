# Phase 6 Report: Strict Legal Next-5 Upstream (`r = 100 → 16`) Search-Architecture Scaling

- **Branch:** `research/gemini-roadmap` (`main` frozen at `22c5b76`)
- **Reference Baseline (`430001..=430016`, 16 seeds, Official Jstris 180°, uninterrupted 100L):**
  - `B0_cvar_p25` (`FastAI_Formal`: `H=10, B=36, W=16, fine_roots=10, cvar=+25, endgame_solver=true`): Mean **`183.25`** (Min `176`, Max `192`), `dead_g = 68.4`, `685.1 s/game`
  - `F_both` (`FastAI_Formal` + 100% full info): Mean **`182.38`** (Min `174`, Max `196`)
  - `A2_oracle_16` (unpruned shared-root `H=16, B=256` + 100% full info): Mean **`171.50`** (Min `165`, Max `180`), `dead_g = 80.2`, `65.3 s/game`

---

## 1. Phase 6A v2: Unpruned Shared-Root CRN-PIMC (`H12/B160` & `H16/B256`, `W=10`)

- **Tool:** [`wp_phase6a_legal_scale.rs`](../../blockfish-engine/examples/wp_phase6a_legal_scale.rs) — GH Actions Run [`48026808618`](https://github.com/jush0147/DigKiwi/actions/runs/48026808618) (8/8 shards PASS, 13m 35s wall; v1 Run `48025941901` cancelled after code review caught inverted CVaR and game-seed-coupled RNG, both fixed in commit `26d7e05`).
- **Archived Data:** [`phase6a_legal_scale_16g.csv`](./phase6a_legal_scale_16g.csv)
- **Strict Legality:** Exact `beam.rs` `cvar=+25` (`75% mean + 25% worst quartile`), CRN RNG derived purely from observable legal state (`legal_obs_crn_seed`), zero hidden future access.

| Arm (`N=16`, `430001..=430016`) | Comp | Mean Pcs | Min / Max | `dead_g` | Mean `s/game` | $\Delta$ vs `B0` (95% CI) | Paired (`W/L/T`) |
| --- | ---: | ---: | :---: | ---: | ---: | :---: | :---: |
| `B0_cvar_p25` (`FastAI_Formal`, `H10/B36/W16`) | 16/16 | **183.25** | 176 / 192 | **68.4** | 685.1s | — | — |
| `S1_H12_B160_W10` (Shared-Root PIMC) | 16/16 | 187.25 | 173 / 196 | 63.4 | 397.2s | `+4.00 ± 3.45` | `4W / 10L / 2T` |
| `S2_H16_B256_W10` (Shared-Root PIMC) | 16/16 | 188.88 | 181 / 200 | 63.6 | 711.7s | `+5.62 ± 3.18` | `2W / 14L / 0T` |

### Findings & Stopping Decision for Shared-Beam Censored PIMC
1. **STOP Shared-Beam Censored PIMC (`[E]`):** Replacing `FastAI_Formal` with a single shared-root beam across CRN worlds regressed significantly (`+4.00` at `H12/B160`, worsening to `+5.62` at `H16/B256`, `2W/14L`), despite `S2` matching `A2_oracle_16`'s exact `H=16, B=256` geometry and CPU budget (`712s` vs `685s`).
2. **Two Confounded Mechanisms To Disentangle (Phase 6B):**
   - **(a) Shared-beam censoring noise:** pruning different roots in different worlds replaces exact paired CRN comparison with a synthetic `worst_surviving + 50` censor value.
   - **(b) Deep-horizon PIMC Strategy Fusion:** extending clairvoyant per-world rollouts from `H=10` (4 hallucinated plies) to `H=16` (10 hallucinated plies) rewards fragile moves that rely on knowing unseen pieces/holes.
3. **Next Step (Phase 6B):** Directly ablate **pure width scaling (`W1: H=10, B=72, fine_roots=14, beam_w=160`)** vs **pure horizon scaling (`H1: H=14, B=36, fine_roots=10`)** *inside* `FastAI_Formal`'s own uncensored per-root CRN-PIMC (`beam.rs`) on the exact same 16 seeds (`430001..=430016`).

---

## 2. Phase 6B: Uncensored `FastAI_Formal` Pure Width vs Pure Horizon Ablation

- **Tool:** [`wp_phase6b_formal_scale.rs`](../../blockfish-engine/examples/wp_phase6b_formal_scale.rs) — GH Actions Run [`48029479057`](https://github.com/jush0147/DigKiwi/actions/runs/48029479057) (8/8 shards PASS, 24m 14s wall)
- **Archived Data:** [`phase6b_formal_scale_16g.csv`](./phase6b_formal_scale_16g.csv)
- **Protocol:** Direct `BeamConfig` scaling inside production `FastAI_Formal` (`beam.rs`, zero shared-beam censoring, exact `cvar=+25`, `endgame_solver=true`, strictly legal Next-5, identical `BC-4` model) on `430001..=430016` (`N = 16`).

| Arm (`N=16`, `430001..=430016`) | Comp | Mean Pcs | Min / Max | `dead_g` | Mean `s/game` | $\Delta$ vs `B0` (95% CI, $t$) | Paired (`W/L/T`) |
| --- | ---: | ---: | :---: | ---: | ---: | :---: | :---: |
| `B0_cvar_p25` (`H10/B36/F10/W16`) | 16/16 | 183.25 | 176 / 192 | 68.4 | 685.1s | — | — |
| `W1_H10_B72_F14` (2× width, 1.4× roots, `H=10`) | 16/16 | **182.62** | 177 / 187 | **69.2** | 1260.4s (`1.84×`) | `-0.62 ± 2.47` ($t = -0.50$) | `6W / 8L / 2T` |
| `H1_H14_B36_F10` (deeper `H=14`, `B=36`) | 16/16 | 186.00 | 176 / 197 | 64.6 | 925.2s (`1.35×`) | **`+2.75 ± 2.21`** ($t = +2.44$) | `5W / 10L / 1T` |

### Phase 6B Findings & Stopping Decisions
1. **Pure Horizon Scaling (`H=10 → 14`) Regresses Significantly (`+2.75 ± 2.21`, $t = +2.44$, `[E]`):**
   - Even with zero shared-beam censoring inside production `FastAI_Formal`, extending single-world clairvoyant PIMC rollouts from `H=10` (4 unseen plies) to `H=14` (8 unseen plies) worsens legal Next-5 play by `+2.75` pieces (`dead_g: 68.4 → 64.6`).
   - **Conclusion:** Directly confirms **PIMC Strategy Fusion / Hallucinated-Horizon Overfitting** under strict legal Next-5. **STOP** scaling single-world clairvoyant PIMC horizon beyond `H=10`.
2. **Pure Width Scaling at Fixed `H=10` Is Statistically Flat (`-0.62 ± 2.47`, $t = -0.50$, `[E]`):**
   - Doubling Stage-0 width (`80 → 160`), doubling per-root PIMC width (`36 → 72`), and expanding `fine_roots` (`10 → 14`) costs `1.84×` CPU (`1260s` vs `685s`) for a statistically insignificant `-0.62` pieces (`6W / 8L / 2T`, Min `177` vs `176`).
   - **Conclusion:** Production `FastAI_Formal` (`H=10, B=36, F=10`) is **already width-saturated at `H=10`** under `BC-4` and single-step PIMC. **STOP** pure width scaling of `H=10` single-step PIMC.
3. **Implication for the Stage 3C `F_both → A2` (`-9.34`-Piece) Gap (`[E]`):**
   - Together, Phase 6A and 6B empirically establish that Stage 3C's `-9.34`-piece `F_both (180.84) → A2 (171.50)` search-architecture gap (measured under 100% full info) is **NOT recoverable** by widening (`W1: -0.62`), deepening (`H1: +2.75`), or unpruning (`S1/S2: +4.00/+5.62`) single-world clairvoyant PIMC under strict legal Next-5 with `BC-4`.

---

## 3. Phase 7A: Complete Horizon U-Curve (`H ∈ {6, 8, 10, 14}`) Inside `FastAI_Formal`

- **Tool:** [`wp_phase6b_formal_scale.rs`](../../blockfish-engine/examples/wp_phase6b_formal_scale.rs) — GH Actions Run [`48041084197`](https://github.com/jush0147/DigKiwi/actions/runs/48041084197) (8/8 shards PASS, ~11m wall; `root_pimc_d2_top_k` NOT enabled).
- **Archived Data:** [`phase7a_h6_h8_16g.csv`](./phase7a_h6_h8_16g.csv)

| Horizon (`FastAI_Formal`, `B=36, F=10, W=16`, `N=16`) | Unseen Plies | Mean Pcs | Min / Max | `dead_g` | Mean `s/game` | $\Delta$ vs `H=10` (95% CI, $t$) | Paired (`W/L/T`) |
| --- | ---: | ---: | :---: | ---: | ---: | :---: | :---: |
| `H0_H6_B36_F10` (`H=6`) | 0 | 189.56 | 183 / 209 | 62.9 | `346.8s` (`0.51×`) | **`+6.31 ± 2.79`** ($t = +4.43$) | `0W / 14L / 2T` |
| `H0_H8_B36_F10` (`H=8`) | 2 | 183.88 | 175 / 194 | 66.6 | `543.6s` (`0.79×`) | `+0.62 ± 2.38` ($t = +0.51$) | `8W / 8L / 0T` |
| `B0_cvar_p25` (`H=10`, baseline) | 4 | **183.25** | 176 / 192 | **68.4** | `685.1s` (`1.00×`) | — | — |
| `H1_H14_B36_F10` (`H=14`) | 8 | 186.00 | 176 / 197 | 64.6 | `925.2s` (`1.35×`) | **`+2.75 ± 2.21`** ($t = +2.44$) | `5W / 10L / 1T` |

- **Conclusion (`[E]`):** Under strict legal Next-5 with `BC-4`, single-step PIMC exhibits a textbook U-shaped horizon curve: `H=6` suffers severe horizon truncation (`+6.31`, `0W/14L`), `H=14` suffers Strategy Fusion (`+2.75`), and **`H=8..10`** is the interior optimum (with `H=8` statistically tied with `H=10` at 21% lower CPU).

---

## 4. §9.5 Low-Cap Geometric Interface Reuse Measurement on Certified `161` / `160` Witnesses

- **Data:** [`cert_430004_161pcs.csv`](../wp_phase5_compat/cert_430004_161pcs.csv) (`161` pcs) and [`cert_500425_160pcs.csv`](../wp_phase5_compat/cert_500425_160pcs.csv) (`160` pcs).
- **Return Frequency:** `cap <= 3` occurs on `70.8%` (`114/161`) and `75.0%` (`120/160`) of locks; `cap <= 4` on `87.0%` and `93.1%` (max excursion `6–8` locks).
- **Exact Interface Reuse (even after stripping Hold, Next-5, bag, and garbage holes, and folding left-right mirror symmetry at `cap <= 2`):**
  - `430004`: `72 / 75` unique (`96.0%`); `500425`: `60 / 61` unique (`98.4%`); **cross-game overlap = `2 / 130` (`1.5%`)**.
- **Stopping Decision (`§9.5`):** Exact low-cap geometric interface libraries fail the state-space compression gate (`< 4%` reuse even before conditioning on Hold/queue/holes/bag). Do not expand static interface-fragment engines.


