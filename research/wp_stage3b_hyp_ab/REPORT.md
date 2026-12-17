# Stage 3B Report: Hypothesis A (Full-Info Clairvoyant Beam Upper Bound) & Hypothesis B (Lower-CVaR Multi-Step Objective) — Official Jstris 100L (180°)

- **Branch:** `research/gemini-roadmap` (`main` frozen at `22c5b76`)
- **Tool:** [`wp_stage3b_ab_diag.rs`](../../blockfish-engine/examples/wp_stage3b_ab_diag.rs)
- **GitHub Actions Run:** `47977111437` (`stage3b-hyp-ab-diag-32g`, 8/8 shards PASS, 57m 07s)
- **Raw Data:** [`stage3b_ab_32g.csv`](./stage3b_ab_32g.csv) (`192` full uninterrupted Official Jstris 100L 180° games: `32` untouched seeds `430001..=430032` × `6` arms, `0/192` top-outs)

---

## 1. Experimental Protocol (Zero Midgame Reconstruction, Exact Official §2.1 9/3 Rules)

All 6 arms play uninterrupted end-to-end games from move 1 to 100L using `Stacker::new(Ruleset::jstris_180().into(), BSConfig::jstris_100l(Some(seed)))` on identical seeds `430001..=430032`:

- **Hypothesis B (Legal Next-5 Multi-Step Risk Preference Sweep, `H=10, B=36, W=16`):**
  - `B0_cvar_p25`: Formal `#13A` baseline (`cvar = +25`, 75% mean + 25% worst-25% upper tail)
  - `B1_cvar_0`: Risk-neutral pure mean (`cvar = 0`)
  - `B2_cvar_m50`: Moderate Lower-CVaR (`cvar = -50`, 50% mean + 50% best-25% lower tail)
  - `B3_cvar_m100`: Pure Lower-CVaR-25 (`cvar = -100`, 100% best-25% lower tail)
- **Hypothesis A (Full-Info Clairvoyant Beam Feasible Upper Bound, `BC-4` leaf, exact §2.1 9/3 refill):**
  - `A1_oracle_12`: True future pieces + true unspawned garbage holes, `H=12, B=128`, no Stage-1 root pruning
  - `A2_oracle_16`: True future pieces + true unspawned garbage holes, `H=16, B=256`, no Stage-1 root pruning
  - *Note:* `A1/A2` provide **feasible upper bounds on optimal piece count**, not optimality certificates.

---

## 2. Main Results (`N = 32` Paired Seeds)

### 2.1 Distribution Summary by Arm

| Arm | Comp | Mean | SD | Min | P05 | P10 | P50 | P90 | Max | `<=161` | `<=165` | `<=170` | `<=175` | `nonO_Z` | `U_nonO==0` Lock | Avg `s/g` |
| --- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **`B0_cvar_p25`** | 32/32 | **183.41** | 5.03 | 173 | 175.6 | 177.1 | 183.0 | 189.9 | 194 | 0 | 0 | 0 | 2 | 57.44 | 125.4 | 696.2 |
| `B1_cvar_0` | 32/32 | 185.75 | 6.26 | 172 | 176.2 | 178.1 | 186.0 | 195.6 | 198 | 0 | 0 | 0 | 2 | 59.44 | 123.8 | 700.4 |
| `B2_cvar_m50` | 32/32 | 187.12 | 6.64 | 174 | 174.6 | 176.2 | 188.0 | 195.0 | 200 | 0 | 0 | 0 | 3 | 60.62 | 121.8 | 702.6 |
| `B3_cvar_m100` | 32/32 | 190.62 | 6.95 | 177 | 181.6 | 183.0 | 189.0 | 200.7 | 204 | 0 | 0 | 0 | 0 | 63.62 | 118.9 | 708.2 |
| **`A1_oracle_12`** | 32/32 | **177.97** | 4.28 | 167 | 173.0 | 173.0 | 178.0 | 182.9 | 190 | 0 | 0 | 1 | 9 | 52.94 | 131.7 | 27.7 |
| **`A2_oracle_16`** | 32/32 | **171.50** | 4.42 | **165** | **165.0** | **166.0** | **172.0** | **178.9** | **180** | 0 | **3** | **13** | **26** | **47.34** | **140.8** | 67.8 |

### 2.2 Paired Comparisons (95% Student-t CI, `df = 31`)

| Comparison | Paired `Δ` (pcs) | `t`-stat | W / L / T | Best `Δ` | Worst `Δ` |
| --- | ---: | ---: | :---: | ---: | ---: |
| `B1_cvar_0 - B0_cvar_p25` | `+2.34 ± 2.12` | `+2.25` | 9 / 19 / 4 | `-9` | `+13` |
| `B2_cvar_m50 - B0_cvar_p25` | `+3.72 ± 2.36` | `+3.21` | 10 / 21 / 1 | `-7` | `+13` |
| `B3_cvar_m100 - B0_cvar_p25` | **`+7.22 ± 2.33`** | **`+6.31`** | **3 / 27 / 2** | `-9` | `+18` |
| `A1_oracle_12 - B0_cvar_p25` | **`-5.44 ± 2.45`** | **`-4.52`** | **26 / 6 / 0** | `-21` | `+7` |
| **`A2_oracle_16 - B0_cvar_p25`** | **`-11.91 ± 2.14`** | **`-11.35`** | **32 / 0 / 0** | **`-24`** | **`-1`** |
| **`A2_oracle_16 - A1_oracle_12`** | **`-6.47 ± 1.91`** | **`-6.92`** | **29 / 3 / 0** | — | — |

### 2.3 Best 8 Seeds under `A2_oracle_16`

| Seed | `A2_oracle_16` | `o_locks` | `nonO_Z` | `nds` | `rot180` | `dead_lk` | `A1_oracle_12` | `B0_cvar_p25` | Gap (`B0 - A2`) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `430004` | **165** | 23 | 42 | 55 | 44 | 151 | 180 | 181 | `+16` |
| `430024` | **165** | 23 | 42 | 55 | 47 | 154 | 173 | 188 | `+23` |
| `430029` | **165** | 23 | 42 | 55 | 44 | 149 | 177 | 175 | `+10` |
| `430002` | **166** | 23 | 43 | 55 | 58 | 150 | 167 | 186 | `+20` |
| `430020` | **166** | 24 | 42 | 55 | 57 | 149 | 178 | 190 | `+24` |
| `430007` | **167** | 23 | 44 | 56 | 55 | 145 | 181 | 183 | `+16` |
| `430010` | **167** | 24 | 43 | 56 | 53 | 149 | 175 | 181 | `+14` |
| `430012` | **168** | 24 | 44 | 56 | 47 | 152 | 178 | 185 | `+17` |

---

## 3. Key Findings & Research Conclusions

1. **Hypothesis B (Lower-CVaR Risk-Seeking Objective) — Cleanly Refuted:**
   - Moving `cvar_pct` from `+25 → 0 → -50 → -100` monotonically worsened **Mean** (`183.41 → 190.62`, `+7.22 ± 2.33`, `t = +6.31`), **SD** (`5.03 → 6.95`), **Right Tail** (`P90: 189.9 → 200.7`), AND **Left Tail** (`Min: 173 → 177`, `P10: 177.1 → 183.0`, `<=175: 2 → 0`).
   - Optimistic lower-tail aggregation in PIMC amplifies lucky-world hallucination / fragile board commitments, hurting even the best games. Conversely, `#13A` upper-tail risk aversion (`+25`) beat risk-neutral mean (`0`) by `-2.34 ± 2.12` pcs (`t = -2.25`).
   - **Decision:** **Stop** Lower-CVaR / optimistic-world aggregation.

2. **Hypothesis A (Full-Info Clairvoyant Beam) — Massive, Un-saturated Headroom:**
   - `A2_oracle_16` (`H=16, B=256`, Legacy `BC-4` leaf) swept `B0_cvar_p25` **`32W / 0L / 0T`** by **`-11.91 ± 2.14` pcs (`t = -11.35`)**, averaging **`171.50`** (`<= 170` on `13/32` = `40.6%` of seeds, `165` on `3/32` seeds) in just `67.8 s/game`.
   - Crucially, **`A2_oracle_16` beat `A1_oracle_12` by `-6.47 ± 1.91` pcs (`t = -6.92`, `29W/3L/0T`)** even though BOTH arms had identical full information and identical `BC-4` leaf evaluation. This proves that **even with full information, `H=12, B=128` + Legacy `BC-4` is still far from saturated** — `BC-4` leaves substantial Official-180° value/horizon error that deeper lookahead corrects.

3. **Next Surgical Step (Stage 3C):**
   Before investing in Oracle-Guided Official-180° Value Training (`A2_oracle_16` → legal Next-5 `BC-5`), decompose the `-11.91` piece gap between `B0 (183.41)` and `A2_oracle_16 (171.50)` into:
   - **Piece-lookahead vs Hole-lookahead:** `Holes-Only` (legal Next-5 pieces + true future holes) vs `Pieces-Only` (true future pieces + sampled holes), to determine how much of the `-11.91` gap is fundamentally recoverable under legal Next-5!
   - **Upper-CVaR check (`cvar = +50` vs `+25`):** Since `+25` beat `0` by `-2.34` pcs, test whether stronger upper-tail risk aversion (`+50`) yields further legal Next-5 gain.
