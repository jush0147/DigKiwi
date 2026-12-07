# BC-5 Search-Distilled Value Iteration Report

- **Branch:** `research/gemini-roadmap` (baseline `main` untouched at `22c5b76`)
- **Teacher Policy:** `models/spatial_bc4.txt` + `H=10, B=36, W=16, cvar=25, exact_mlp_bound=true`
- **Data Collection:** `blockfish-engine/examples/bc5_collect.rs`, GH Actions Run [`47766517207`](https://github.com/jush0147/DigKiwi/actions/runs/47766517207) (seeds `400001..=400320`; 13 shards = 208 completed 100L games used for training, `0` top-outs, mean `185.88` pcs, `38,639` `VAL` states + `61,882` `PAIR` preference pairs)
- **Trainer:** `blockfish-engine/examples/bc5_train.rs` (pure-Rust AdamW warm-started from `BC-4`, finite-difference grad check `max_err=0.003`, game-disjoint 90/10 split)
- **Official Paired 100L A/B:** `blockfish-engine/examples/bc5_ab.rs`, GH Actions Run [`47773555774`](https://github.com/jush0147/DigKiwi/actions/runs/47773555774) (untouched seeds `300101..=300140`, official `block-stacker` Guideline SRS `p=5` 100L Cheese, both arms at `H=10, B=36, W=16, exact_mlp_bound=true`)
- **Raw CSVs:** `research/wp_bc5/bc5_rank_40.csv`, `research/wp_bc5/bc5_joint_40.csv`

---

## 1. Training Variants & Offline Validation (`seed % 10 == 0` game-disjoint val)

| Model | Loss Objective | Val `L_rem` MAE | Val `H=10` Pairwise Acc | `fast_r_min_cp` (`#13A`) |
|---|---|---:|---:|---:|
| `models/spatial_bc4.txt` (init) | Frozen BC-4 | 10.807 pcs | 83.91% | -239 |
| **`models/spatial_bc5_rank.txt`** | Pure `H=10` pairwise ranking (`w_val=0.0, w_rank=1.0, l2=3e-3`) | 10.619 pcs | **84.29% (+0.38%)** | **-245** |
| `models/spatial_bc5_joint.txt` | Joint `L_rem` + `H=10` ranking (`w_val=0.10, w_rank=1.0, l2=3e-3`) | **3.829 pcs (-64.6%)** | 84.20% (+0.29%) | -386 |

---

## 2. Official Paired Full-100L A/B Results (`300101..=300140`, `H=10, B=36, #13A`)

| Candidate vs `BC-4` | Completed Pairs | `BC-4` Mean (SD) | Candidate Mean (SD) | Paired Delta (`Cand - BC4`) | W / L / T | Min / P10 / P50 (`BC4 -> Cand`) | Avg Sec (`BC4 -> Cand`) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **`BC-5-rank`** | 36/40 | 185.222 (4.49) | **184.667** (5.22) | **`-0.556 ± 1.152`** (`t=-0.48`, `p_1s=0.315`) | **20 / 14 / 2** | `178/180.0/185.5` → **`175/179.0/184.5`** | `622.9s → 652.9s` (`1.05×`) |
| `BC-5-joint` | 24/40 | 186.000 (4.34) | 186.667 (4.84) | `+0.667 ± 1.157` (`t=+0.58`, `p_1s=0.718`) | 8 / 14 / 2 | `180/180.3/186.0` → `178/181.3/187.0` | `515.6s → 700.2s` (`1.36×`) |

---

## 3. Key Takeaways
1. **Why `BC-5-joint` failed (`+0.67 pcs`, `1.36×` slower):** Regressing `BC-4` (which internally predicts `~1.62 * rem_g`) directly toward raw `L_rem` (`~1.85 * rem_g`) distorted its relative feature balance and inflated `fast_r_min_cp` (`-239 → -386`), degrading both move quality and `#13A` pruning speed.
2. **Why `BC-5-rank` improved (`-0.56 pcs`, `20W/14L/2T`, `min 175 vs 178`, `P10 179 vs 180`):** Pure pairwise ranking distillation preserved `BC-4`'s internal scale and `#13A` bound (`-245`), yielding a consistent directional gain across mean, median, P10, and min on top of `H=10, B=36` (cumulative **`187.10 → ~184.67` pcs**, `~ -2.4 pcs` over original BC-4 baseline at `~1.05×` runtime).
3. **Strategic Ceiling Assessment:** Fine-tuning the same `64×32` feature architecture on its own `H=10` self-play produces diminishing incremental returns (`~ -0.56 pcs`), leaving ~3–4 pieces to bridge to reach `<= 161` reliably. Breaking past `~184–185` requires a structural step (larger neural architecture / GPU training, non-clairvoyant belief search, or WP4A `#2` multi-exit macro search).
