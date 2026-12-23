# Pre-Registered Blind Evaluation Plan: Accelerating `V2 Wide 48 + narrow` for 4 PPS Real-Time Play

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/v3-leaf-eval`
- **Base `main` commit**: `8c46bbb65f281c3a23c573afa63c747b45d9705f` (`V2 Wide 48` default with `spread()`)
- **Opus #109 `narrow` reference**: `research/opus/leaf` @ `9e95b98696e8ae324af70ee96f891d36c9eb5248` (`narrow.gz`, 1,869,104 `f32` weights = 7.2 MB)
- **Open `critical:correctness` alerts pre-freeze**: 0

## 1. Research Question & Hypotheses
Opus #109 proved that adding the `#90 narrow` leaf evaluator to `V2 Wide 48` reduces 100L mean pieces by `-0.831 [-1.008, -0.652]` (`184.37 -> 183.52`), but increases single-thread CPU by `2.45x` (`0.144 -> 0.353 s/lock`) and left real-time multi-thread latency unmeasured.

We introduce three orthogonal systems & algorithmic accelerations for `V2 Wide 48 + narrow`:
1. **Lossless Q14 `i16` Fixed-Point Quantization**: `narrow.bin` weights lie in `[-0.769, +0.799]`. Scaling by `16384` into `i16` halves memory (`7.2 MB -> 3.6 MB`), removes `AtomicU32` and floating-point ops, and incurs mean `|diff| = 0.107` milli-rows (max `2` milli-rows across 5,088 real states).
2. **Exact Per-Depth Bag + Parallelized `GroupedD1`**: Fixing intermediate-layer `world.bag` to exact `world.bags[depth]` both corrects the bag mask on `depth = 7, 8, 9` and makes `depth = shared + 1` depend only on `(q[shared+1], bags[shared+1])` (`<= 7` groups across all 48 worlds) for `d + 4 < g` parents, allowing exact lossless world-prefix sharing parallelized across `spread()` threads.
3. **Pre-Narrow `bound` Pruning (`M = 1000` milli-rows)**: Whenever `bound < i32::MAX` and `base_cost > bound + 1000`, skip all 30 L3-cache-missing lookups of `narrow`. On `N = 32` dev games (`times = 1`, ~5,900 locks), `M = 1000` produced `32 / 32` exact identical games (`0/32/0`, `+0.000 ± 0.000`) while cutting CPU an additional `-23.4%`.

## 2. Frozen Arms & Experimental Protocol
- **`narrow_f32`** (Control): Exact Opus #109 `V2 Wide 48 + narrow` (`f32`, `world.bag`, `fade = 10`, `48` worlds on `4` threads via `spread()`).
- **`narrow_bag_grp`** (Ablation): Q14 `i16` + `exact_depth_bag` + parallelized `GroupedD1`.
- **`narrow_p1000`** (Full): `narrow_bag_grp` + pre-narrow `bound` pruning `M = 1000`.
- **Rules**: Official Jstris 100L Cheese Race (`9/3`, Jstris rounded holes, 7-bag with first-bag SZ/ZS rejection, SRS+180°, strict Next-5, pure CPU, 4 engine threads per game, Latin-square rotated arm order `idx % 3` per seed).
- **Sample**: `N = 32` brand-new OS-random `u64` seeds drawn via `os.urandom(8)` **after** this freeze commit, strictly disjoint from dev (`1..=64`) and all prior seed sets. All 32 seeds × 3 arms = 96 full 100L games retained.

## 3. Primary & Secondary Decision Criteria
- **Primary Speedup**: Paired percentage reduction in 4-thread wall-clock decision time per game (`narrow_p1000` vs `narrow_f32`), 95% paired bootstrap CI (10,000 resamples) strictly below `-20%`.
- **Exactness / Non-Regression**:
  - `narrow_p1000` vs `narrow_bag_grp` exact game-piece agreement rate (expect `>= 90%`, `|Δ| <= 0.1` pcs).
  - `narrow_p1000` vs `narrow_f32` paired piece difference 95% CI includes `0` (no regression).
- **4 PPS Real-Time Profile**: Report mean lock wall-clock ms, mean game P99 ms, global max lock ms, and locks `> 250 ms` across all ~5,900 locks per arm.
