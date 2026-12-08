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
