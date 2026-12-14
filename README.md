# DigKiwi

**DigKiwi** is a standalone, **pure-CPU Rust** Tetris engine dedicated to minimizing piece count in **100-Line Cheese Race** under strict legal Guideline SRS rules (`p=5` next previews, Hold, 10×20 visible board, `min_height=4`, `max_height=9`).

> **A Big Shout-Out to [Blockfish](https://github.com/iitalics/blockfish)!**
> DigKiwi is proudly built on top of the original **Blockfish** engine, SRS movement/finesse solver, `block-stacker` simulator, and native SDL2 client created by **iitalics** and **mystery**. Without Blockfish's rock-solid bitboard foundations and open-source LGPL-2.1 codebase, DigKiwi would not exist. All original copyright notices, author attributions, and the **LGPL-2.1** license (`LICENSE.txt`) are preserved intact.

---

## BC-4 weight experiment

This branch keeps the published M5005 weights in `models/spatial_bc4_m5005.txt`. The fixed-version `digkiwi` CLI, replay regression and batch workflow still use that checksum. The candidate in `models/spatial_bc4.txt` targets the CPU-only Jstris simulator in the separate research runner.

The candidate (`widefit`) adjusts six linear weights and multiplies the final MLP weights and bias by 1.28 before the existing saturation function. The linear features score blocks above the first two garbage holes, clean fits for the top hole, and the risk of covering the next hole. The architecture, feature normalization and hidden layers are unchanged. All edits were manual.

**Seed 1234567, uniform, cache on, margin panel.** None of the 16 candidates met the 161-piece target. The full runs below used the same seed as the weight selection. They do not measure performance on unseen games.

| BC-4 weights | 161 check | Locks at stop | Rows dug | Rows left | Non-O upper bound | Full finish |
|---|---|---:|---:|---:|---:|---:|
| M5005 | excluded | 124 | 67 | 33 | 32 | 181 |
| widefit | excluded | 138 | 79 | 21 | 20 | 173 |

Three output multipliers (1.14, 1.28 and 1.42) tied at 173 pieces. This branch keeps the middle value. On the independent full run, it had dug 94 rows after 161 locks. The selected weights have SHA-256 `ef417ca6fbf97816e62168ad5f9b7c9e9bdc8089a8148ddbb8d7a0baf6d265c3`.

[Results and exact edits](benchmarks/bc4_next5/results.json) list zero-based indices and replacement values relative to M5005. [Compressed logs](benchmarks/bc4_next5/) contain the output of both commands for the original and selected models. The 161 check stops if even the maximum possible number of non-O pieces is insufficient. A separate local tool replayed prefixes to screen candidates for full runs. Only the unmodified runner's independent runs from the opening are reported here. Each full run reproduced the capped run through its stop and passed the runner's audit.

To reproduce from the branch root, use a fresh worktree. The runner embeds the model, so copy the weights before compiling.

```bash
runner="$(mktemp -d)"
git fetch origin research/astra-codex-local-experts
git worktree add --detach "$runner" 7945702d43f4b29890558455e2d4617ab03c709b
cp models/spatial_bc4.txt "$runner/models/spatial_bc4.txt"
(
  cd "$runner" || exit 1
  export RUSTFLAGS='-C target-cpu=x86-64-v3'
  cargo build --locked --release -p blockfish --features block-stacker,zero-profile --bin digkiwi-hunt &&
  ./target/release/digkiwi-hunt 1234567 uniform 161 on margin > attempt.jsonl &&
  tail -n 2 attempt.jsonl
  # To measure the finish and replay it, run the following two commands here.
  # ./target/release/digkiwi-hunt 1234567 uniform full on margin > full.jsonl
  # ./target/release/digkiwi-hunt 1234567 uniform audit on margin < full.jsonl
)
```

## Benchmark Highlights (5,005 Legal Games, Local Simulation)

> **Scope & Transparency**: All results below are from **local legal simulation** using `block-stacker` (`support/guideline.json`, Guideline SRS, `p=5` previews, 100L cheese `min_h=4, max_h=9`, PRNG `rand_pcg::Pcg64Mcg::seed_from_u64(seed)`). They are **not** Jstris official leaderboard runs and do not claim to break the official Jstris world record.

Pinned baseline: **BC-4 (`models/spatial_bc4_m5005.txt`)**, originally evaluated at commit `939cb506` across 5 calibration seeds (`101..=105`) and 5,000 official seeds (`100001..=105000`):

| Metric | Result (`N = 5,005`) |
|---|---:|
| Completed 100L / Top-outs | **5,005 / 0 (100.0% completion)** |
| **Mean Pieces** | **187.10** |
| **Median (P50)** | **187.0** |
| **Best Game (PB)** | **168 pieces** (`seed 102015`, 156 lines, 100 downstack) |
| Worst Game (Max) | 208 pieces |
| P1 / P5 | 175.0 / 178.0 |
| P95 / P99 | 196.0 / 200.0 |
| `<= 180` pieces | **556** (11.11%) |
| `<= 175` pieces | **65** (1.30%) |
| `<= 170` pieces | **3** (`102015: 168`, `101833: 169`, `104985: 170`) |

Full benchmark summaries, SHA-256 provenance checksums, and the 168-piece PB replay are included in [`benchmarks/bc4_m5005/`](benchmarks/bc4_m5005/). The complete benchmark artifacts are attached to **GitHub Release [`v0.1.0`](https://github.com/jush0147/DigKiwi/releases/tag/v0.1.0)**:

- `bc4_mass_legal_m5005_merged.jsonl` — All **5,005 per-seed game records** (5 calibration seeds `101..=105` + 5,000 official seeds `100001..=105000`).
- `bc4_mass_legal_m5005_replays.tar.gz` — **233 saved full move-by-move replays** (all games meeting the `<= 176` piece threshold plus each shard's best game; any other seed among the 5,005 can be deterministically reproduced via `digkiwi --seed <SEED>`).
- `bc4_mass_legal_m5005_manifests.tar.gz` — All 225 per-shard manifests.
- `bc4_mass_legal_m5005_summary.json`, `bc4_mass_legal_m5005_summary.md`, `PROVENANCE_AND_CHECKSUMS.txt`, and standalone `seed_102015_pcs_168.replay.json`.

---

## Architecture

DigKiwi runs **100% on CPU** with **zero Python, PyTorch, CUDA, or external inference server dependencies**:

1. **Bitboard Beam & Legal PIMC Searcher (`blockfish-engine/src/ai/beam.rs`)**:
   - **Stage 1**: Legal root move generation (`FastPlaceGen` + SRS kicks + Hold) and beam pre-screening (`beam_width=80, max_per_root=16`).
   - **Stage 2**: 8-ply, 16-world Perfect-Information Monte Carlo (PIMC) search (`W=16, H=8, B=28, CVaR=+25`) using Common Random Numbers (CRN) across candidate root moves, stratified 7-bag piece completion beyond the legal `p=5` horizon, and simulated cheese garbage spawning (`min_h=4, max_h=9`).
   - **Endgame Solver**: Exact full-visibility endgame search once all remaining garbage rows are visible on the board.
2. **BC-4 Spatial Value Network (`blockfish-engine/src/ai/spatial_val.rs`, `models/spatial_bc4_m5005.txt`)**:
   - Compact pure-Rust `64×32` Spatial MLP evaluated directly on bitboard features with fast pre-folded weights (`prepare_fast()`).
   - Model integrity is enforced at startup via built-in FIPS 180-4 SHA-256 verification:
     `d99ae1f07e629e95e115f30fb3e46fecee20eb3d14c5b9e2a94dc52da1238412`.
3. **Legal Simulator (`block-stacker/`)**:
   - Deterministic Guideline SRS (`support/guideline.json`), strict `p=5` preview visibility (`queue.len() <= 6` asserted on every move), Hold, and 100L Cheese Race garbage spawning.

---

## Quick Start

### Prerequisites
- Rust toolchain (`cargo`, `rustc` — tested with Rust 1.75+)
- Optional (only for the native GUI client `digkiwi-client`): `libsdl2-dev`, `libsdl2-ttf-dev`, `libfontconfig1-dev`

### 1. Build the Engine & Replay Tools (Pure CPU)

```bash
cargo build --release -p blockfish --features block-stacker --bin digkiwi --bin digkiwi-replay
```

### 2. Play a Single 100L Cheese Race Game

```bash
# Reproduce the 168-piece PB seed (102015) and save its replay
./target/release/digkiwi \
  --seed 102015 \
  --replay-dir ./replays \
  --replay-threshold 200 \
  --threads 1
```

### 3. Run a Batch Evaluation (with Crash-Safe Resume)

```bash
./target/release/digkiwi \
  --seed-start 100001 \
  --seed-end 100010 \
  --output ./out/games.jsonl \
  --manifest ./out/manifest.json \
  --replay-dir ./out/replays \
  --replay-threshold 176 \
  --resume
```

Aggregate batch results into JSON + Markdown reports:

```bash
python3 scripts/mass_legal/aggregate.py \
  --inputs ./out/games.jsonl \
  --out-json ./out/summary.json \
  --out-md ./out/summary.md
```

### 4. Verify & Watch Replays (`digkiwi-replay`)

Verify move-by-move legal rules, queue parity, garbage holes, and line clears on the bundled 168-piece PB replay:

```bash
./target/release/digkiwi-replay benchmarks/bc4_m5005/seed_102015_pcs_168.replay.json --verify
```

Watch the 168-piece game in your terminal:

```bash
# Animated playback (120ms per move)
./target/release/digkiwi-replay benchmarks/bc4_m5005/seed_102015_pcs_168.replay.json --animate --delay-ms 120

# Inspect a single step (e.g., final piece #168)
./target/release/digkiwi-replay benchmarks/bc4_m5005/seed_102015_pcs_168.replay.json --step 168
```

Verify full deterministic search reproduction of any replay:

```bash
python3 scripts/mass_legal/verify_replay.py benchmarks/bc4_m5005/seed_102015_pcs_168.replay.json
```

### 5. Native GUI Client (Optional)

```bash
cargo run --release -p blockfish-client --bin digkiwi-client -- 100
```

### 6. Large-Scale GitHub Actions Evaluation (Manual Dispatch)

[`.github/workflows/mass-legal-sim.yml`](.github/workflows/mass-legal-sim.yml) supports sharded parallel CPU evaluation on GitHub Actions via `workflow_dispatch` only (never triggered automatically on push). See [`scripts/mass_legal/README.md`](scripts/mass_legal/README.md) for usage.

---

## Repository Structure

```text
DigKiwi/
├── blockfish-engine/          # Pure-Rust CPU engine, BC-4 Spatial MLP, digkiwi & digkiwi-replay CLIs
├── block-stacker/             # Deterministic Guideline SRS & 100L Cheese Race simulator
├── blockfish-client/          # Original Blockfish native SDL2 GUI client (digkiwi-client)
├── models/
│   ├── spatial_bc4.txt        # BC-4 candidate for digkiwi-hunt
│   └── spatial_bc4_m5005.txt  # Pinned BC-4 weights for the original benchmark
├── benchmarks/bc4_m5005/      # M5005 summary, provenance/checksums, and 168-piece PB replay
├── scripts/mass_legal/        # Batch aggregation, artifact collection, and replay determinism verifier
├── support/                   # Guideline ruleset JSON, themes, fonts, and test shape table
├── .github/workflows/         # Manual workflow_dispatch mass legal evaluation workflow
└── LICENSE.txt                # GNU Lesser General Public License v2.1 (LGPL-2.1)
```

---

## License & Attribution

DigKiwi is licensed under the **GNU Lesser General Public License v2.1 (LGPL-2.1)** — see [`LICENSE.txt`](LICENSE.txt).

- Original **Blockfish** engine, `block-stacker`, and client: **iitalics** & **mystery** ([iitalics/blockfish](https://github.com/iitalics/blockfish)).
- **DigKiwi** BC-4 Spatial MLP, 8-ply Legal PIMC search configuration, mass legal evaluation pipeline, and replay tools: **jush0147**.
