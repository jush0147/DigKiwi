> **[Audited research baseline · 修正版共同環境](research/neon_baseline/README.md)**
> This branch includes [Neon’s fixes](research/bounded_audit/REPORT.md). Flux still clears 100 lines in 159 pieces on its original seed, with the same boards and 729 inputs. The [original Flux release](https://github.com/jush0147/DigKiwi/tree/research/kiwi-next5-flux) and [original 4 PPS study](research/bounded/README.md) use earlier builds. The new 900-game comparison reuses the published seeds.

# DigKiwi Flux • 100L Cheese Race in 159 pieces

English · [繁體中文](research/flux/README.md) · [Watch the full replay](https://youtu.be/d-f8ahGFKUU) · [All 159 moves](research/flux/evidence/159.tsv)

Flux, a CPU-only Tetris bot written in Rust, cleared **100 garbage lines in 159 pieces** with Hold and five previews. It dug the last eight lines in eight consecutive placements.

**DigKiwi simulated this game offline. It does not count as an official Jstris record.**

## How Flux plays with Next-5

[Flux](blockfish-engine/src/ai/flux.rs) sees the board, lines remaining, current piece, Hold and five previews. It can deduce the last piece of a 7-bag from earlier reveals. It has no access to the seed, hidden pieces or future garbage holes.

Flux packs six rows above the garbage into 64 bits. Its beam search scores placements with a 4,096-entry table [trained on synthetic boards](research/flux/train.rs). As the finish approaches, Flux widens the search and compares moves across the same hypothetical piece and hole sequences. It plays one move, then replans.

## How rare was it?

We [froze the policy, weights and screening rules](https://github.com/jush0147/DigKiwi/commit/cc6652dbc51ea374374bb30bbc9d1627b48ea4e4) before drawing the test seeds.

| Sample | Result |
| --- | --- |
| [64 unfiltered seeds](research/flux/evidence/typical.csv) | 0 finishes within 161 pieces. Full games averaged 191.47 pieces (177–211). |
| [33,554,432 screened seeds](research/flux/evidence/study.zip) | 245 passed the screen. The runner played each from scratch. Only the 159-piece run met the 161-piece target. |

[Screening](blockfish-engine/examples/flux_screen.rs) used progress and search scores to stop games early without changing moves. It may have missed other successes. **The 245 selected games cannot establish a success rate for random seeds.**

## Reproduce the run

The [published result](https://github.com/jush0147/DigKiwi/commit/3b9fbb1251c4a3a8cfcf54ed2cd2c7c3447bd2bb) was reproduced on Linux x86-64 with Rust 1.100.0 and 1.100.1.

```sh
git clone --single-branch --branch research/kiwi-next5-flux https://github.com/jush0147/DigKiwi.git
cd DigKiwi
git switch --detach 3b9fbb1
cargo build --release --locked -p blockfish --features flux --bin digkiwi-hunt
target/release/digkiwi-hunt 15818451016100473251 uniform 161 on margin | tail -n 1
```

The final line should match this result except for CPU time.

```json
{"cleared":100,"cpu_us":1047549,"pieces":159,"status":"finish"}
```

The runner still prints a BC-4 header. Look for `flux` in each turn’s `profile.stages`. With Python 3.10+, compare every decision against the [saved trace](research/flux/evidence/15818451016100473251.jsonl.gz) and run the built-in audit.

```sh
python3 -B research/flux/recheck.py research/flux/evidence target/release/digkiwi-hunt 15818451016100473251
```

## Independent verification and Jstris compatibility

In an [independent audit](https://github.com/jush0147/DigKiwi/blob/66f7ff3944a6fa6c4c4cdf67aeb7ff347b11a52a/research/flux_audit/REPORT.md), Neon rebuilt the frozen code and reproduced the weights byte for byte from synthetic data. A separate implementation of Jstris physics [verified all 159 placements](https://github.com/jush0147/DigKiwi/blob/66f7ff3944a6fa6c4c4cdf67aeb7ff347b11a52a/research/flux_audit/results/independent_verify.json), including the 180° kicks. [Every decision matched](https://github.com/jush0147/DigKiwi/blob/66f7ff3944a6fa6c4c4cdf67aeb7ff347b11a52a/research/flux_audit/results/stateless_audit.txt) with a fresh bot per turn and again with positions supplied in reverse order.

- Neon found an incorrect I-piece kick in DigKiwi’s SRS table. This run never used it. [Correcting the table](https://github.com/jush0147/DigKiwi/blob/66f7ff3944a6fa6c4c4cdf67aeb7ff347b11a52a/research/flux_audit/results/ikick_counterfactual.json) left all 159 moves unchanged.
- DigKiwi omits gravity and lock delay. Its `uniform` mode allows SZ and ZS starts, which Jstris rejects. This game opened with `TSLJIZO`. The seed is specific to DigKiwi’s PCG generator. Jstris uses Alea.
- Neon reconstructed the [seed stream](research/flux/evidence/draw.json) and repeated the screening for 32,768 seeds, including this one. No external timestamp establishes when the local draw occurred.

---

[Original DigKiwi guide and BC-4 benchmarks](README-BC4.md) · Built on [Blockfish](https://github.com/iitalics/blockfish) by iitalics and mystery · [LGPL-2.1](LICENSE.txt)
