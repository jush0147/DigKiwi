# Stage 3C Report: Unified-Architecture 2×2 Information Decomposition, Upper-CVaR (+50) Boundary & `<= 161` Existence Witness (Official Jstris 100L 180°)

- **Branch:** `research/gemini-roadmap` (`main` frozen at `22c5b76`)
- **Tool:** [`wp_stage3c_info_decomp.rs`](../../blockfish-engine/examples/wp_stage3c_info_decomp.rs)
- **GitHub Actions Run:** `47988668586` (`stage3c-info-decomp-witness-32g`, 8/8 shards PASS, 44m 22s)
- **Raw Data:**
  - [`stage3c_decomp_32g.csv`](./stage3c_decomp_32g.csv) (`128` full uninterrupted games: `32` seeds `430001..=430032` × `4` arms, `0/128` top-outs)
  - [`stage3c_witness_8g.csv`](./stage3c_witness_8g.csv) (`16` deeper oracle runs: `8` best Stage 3B seeds × `A3_oracle_20` & `A4_oracle_24`)

---

## 1. Unified-Architecture 2×2 Factorial Information Decomposition (`N = 32` Paired Seeds)

All four 2×2 cells share the **exact same search architecture** (`BC-4 + H=10, B=36 + #13A cvar=+25`, identical Stage-1 root proposal, exact uninterrupted `Stacker` §2.1 `9/3` rules), varying ONLY Stage-4 PIMC future-piece and future-hole visibility via `BeamSearcher::set_oracle_overrides`:

| Arm | Info Cell | Mean | SD | Min | P10 | P50 | P90 | Max | `nonO_Z` |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `B0_cvar_p25` (Stage 3B) | **Neither** (Legal Next-5) | **183.41** | 5.03 | 173 | 177.1 | 183.0 | 189.9 | 194 | 57.44 |
| `F_pieces_only` | **Pieces-Only** | 181.81 | 5.28 | 170 | 174.1 | 182.0 | 188.0 | 192 | 56.03 |
| `F_holes_only` | **Holes-Only** | 183.22 | 7.02 | 169 | 174.1 | 183.0 | 192.7 | 197 | 57.25 |
| `F_both` | **Both** (`W=1` ≡ `W=16`) | **180.84** | 5.21 | 173 | 175.0 | 179.0 | 187.8 | 196 | 55.31 |
| `B4_cvar_p50` | Legal Next-5 (`cvar=+50`) | 186.03 | 4.65 | 178 | 180.2 | 186.0 | 192.8 | 197 | 59.78 |
| `A1_oracle_12` (Stage 3B) | Full-Info `H12/B128` (no S1 prune) | 177.97 | 4.28 | 167 | 173.0 | 178.0 | 182.9 | 190 | 52.94 |
| `A2_oracle_16` (Stage 3B) | Full-Info `H16/B256` (no S1 prune) | **171.50** | 4.42 | **165** | **166.0** | **172.0** | **178.9** | **180** | **47.34** |

### Paired 2×2 Factorial Contrasts & Architecture Gap (`95% Student-t CI`, `df = 31`)

| Contrast | Paired `Δ` (pcs) | `t`-stat | W / L / T | Share of `-11.91` (`B0 → A2`) |
| --- | ---: | ---: | :---: | ---: |
| `Pieces-Only - Neither` | `-1.59 ± 2.47` | `-1.31` | 16 / 11 / 5 | 13.4% |
| `Holes-Only - Neither` | `-0.19 ± 2.56` | `-0.15` | 13 / 18 / 1 | 1.6% |
| **`Both - Neither` (Pure Info @ H10/B36)** | **`-2.56 ± 2.19`** | **`-2.39`** | **18 / 10 / 4** | **21.5%** |
| Main Effect (Pieces) | `-1.98 ± 2.00` | `-2.03` | 22 / 10 / 0 | — |
| Main Effect (Holes) | `-0.58 ± 2.23` | `-0.53` | 18 / 13 / 1 | — |
| Interaction (`Pieces × Holes`) | `-0.78 ± 3.14` | `-0.51` | 15 / 15 / 2 | — |
| **`Arch/Depth Gap (A2_oracle_16 - F_both)`** | **`-9.34 ± 2.04`** | **`-9.33`** | **31 / 0 / 1** | **78.4%** |
| `Upper-CVaR (+50 - +25)` | **`+2.62 ± 1.65`** | **`+3.25`** | 7 / 21 / 4 | Regressed |

---

## 2. Complete Legal Next-5 `root_pimc_cvar_pct` Curve (`N = 32` Identical Seeds)

| `cvar_pct` | `-100` | `-50` | `0` | **`+25` (`#13A`)** | `+50` |
| --- | ---: | ---: | ---: | ---: | ---: |
| Mean (pcs) | 190.62 | 187.12 | 185.75 | **183.41** | 186.03 |
| Min / P10 | 177 / 183.0 | 174 / 176.2 | 172 / 178.1 | **173 / 177.1** | 178 / 180.2 |

`+25` is the sharp interior optimum across `[-100, +50]`; both risk-seeking (`< 0`) and excessive risk-aversion (`+50`) degrade mean and left tail.

---

## 3. Deeper Oracle Existence Witness & Saturation Curve (Top 8 Stage 3B Seeds)

| Seed | `B0` | `F_both` | `A1 (H12/B128)` | `A2 (H16/B256)` | `A3 (H20/B512)` | `A4 (H24/B1024)` | `A4 nonO_Z` | `<= 161` Witness? |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| **`430004`** | 181 | 179 | 180 | 165 | 170 | **161** | **38** | **YES (`161` pcs!)** |
| `430002` | 186 | 179 | 167 | 166 | 168 | **164** | 41 | no |
| `430007` | 183 | 185 | 181 | 167 | **163** | 165 | 41 | no |
| `430020` | 190 | 177 | 178 | 166 | 169 | 166 | 42 | no |
| `430010` | 181 | 188 | 175 | 167 | 166 | 166 | 43 | no |
| `430012` | 185 | 185 | 178 | 168 | 168 | 166 | 43 | no |
| `430029` | 175 | 177 | 177 | 165 | 166 | 167 | 44 | no |
| `430024` | 188 | 183 | 173 | 165 | 166 | 170 | 47 | no |
| **8-Seed Mean** | 183.62 | 181.62 | 176.12 | **166.12** | 167.00 | **165.62** | — | **1 / 8** |

- **Existence Witness Confirmed:** `seed = 430004` under `A4_oracle_24` (`H=24, B=1024`) completed exact Official Jstris 100L (180°) in **`161` pieces** (`o_locks = 23, nonO_Z = 38, nds = 54, rot180 = 57, dead_lock = -1`).
- **Saturation:** On these 8 seeds (note selection bias from selecting `A2 <= 168`), Legacy `BC-4` leaf evaluation largely plateaus between `A2 (166.12)` and `A4 (165.62)`, confirming that `A2_oracle_16` already captures nearly all of the practical oracle trajectory quality at ~5× lower compute (`~68 s/g` vs `~335 s/g`).

---

## 4. Strategic Synthesis & Next Step (Stage 4)

1. **78.4% of the `B0 → A2` gap (`-9.34 ± 2.04` pcs, `31W/0L/1T`) is Search Architecture + Depth/Width + Legacy `BC-4` Value Error (`F_both → A2_oracle_16`)**, whereas pure information gain inside `H=10, B=36` (`B0 → F_both`) is only **`-2.56 ± 2.19` pcs** (mostly piece lookahead `-1.98`, negligible hole main effect `-0.58` and interaction `-0.78`).
2. **`A2_oracle_16` is fast (`~68 s/g`) and averages `171.50` pcs (`-11.91` below `B0`) on exact Official §2.1 `9/3` 180° rules**, with a confirmed `161`-piece witness at `H=24`.
3. **Highest-Leverage Next Step (Stage 4 — Oracle-Guided Official 180° Value Training `BC-5-oracle180`):**
   - Unlike distilling `BC-4`'s own `~186`-piece rollouts, `A2_oracle_16` generates **`171.5`-piece exact Official 180° trajectories** cheaply on GitHub Actions (~500–1,000 games in ~20 min across 8 shards).
   - Train a new Official 180° `SpatialValueModel` (`models/spatial_bc5_oracle180.txt`, keeping `BC-4` and `main` frozen) on strictly legal Next-5 observable features from `A2_oracle_16` trajectories, and evaluate directly in a **32-seed legal Next-5 Official 180° paired A/B** (`BC-5-oracle180` vs `BC-4` under identical `H=10, B=36 + #13A cvar=+25`).
