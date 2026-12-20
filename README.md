# DigKiwi

> **Branching · offline CPU study** · [Results (繁體中文)](research/branching/README.md) · [Reproduce in English](research/branching/REPRODUCE.md) · [80 paired starts](research/branching/results/paired.csv)
> An exact Next-5 search cleared six holes in eight locks more often, then lost the lead at the seventh hole. Across all 80 starts it cost 2.46 extra pieces per finish. [One position with a provable reversal](research/branching/development/example.json) shows why extending the goal by one hole can change the unique best first move.
>
> **Junction · offline mathematics** · [Results (繁體中文)](research/junction/README.md) · [Reproduce in English](research/junction/REPRODUCE.md) · [Independent studies](research/junction/REVIEW.md)
> For one fixed 115-piece construction, exactly 240 six-hole patterns cover all 4,800 allowed first bags. A public decision rule preserves every feasible continuation between the specified bag boundaries. [Replay the constructed input](research/junction/data/example.jsonl). The result gives no estimate of live record odds.
>
> **Earlier CPU research** · [Lift and Reserve (繁體中文)](research/reserve/README.md) · [Reproduce in English](research/reserve/REPRODUCE.md) · [Strata and Orbit](research/strata/README.md) · [Prism](research/prism/README.md) · [Scout](research/scout/README.md) · [Sprint comparison](research/sprint3/README.md) · [Carry](research/sub160/README.md) · [Relay](research/relay/README.md) · [Convert](research/convert/README.md)
> A 115-piece finish would require every non-O placement to dig. For the first five digs, exactly two selectable hole patterns suffice to cover every allowed first bag. [Proof and input sequences](research/reserve/GEOMETRY.md). All 48 new random games finished, with a best of 175 pieces. The study made no changes to the Windows release.

**v0.3.0 for Windows x64** · [Download the launcher](https://github.com/jush0147/DigKiwi/releases/tag/v0.3.0) · [繁體中文使用指南](deploy/README.md) · [Independent review](deploy/AUDIT_REPORT.md) · [Release verification](deploy/VERIFICATION.md)

Extract the Windows archive and double-click **DigKiwi.cmd**. The local dashboard lets you configure one private run, stop it, inspect per-turn logs and open official Replay links. It requires installed Google Chrome and explicit site permission for the dedicated hidden account. Opening the launcher never starts a game.

The earlier Windows deployment finished one authorized 100L game with Flux, Bound off and a 2 PPS cap. Official playback showed **195 pieces in 2:43.872 at 1.19 PPS**. The v0.3.0 UI and fixes were tested offline. Live runs with other strategies, caps or Bound remain unverified.

[繁體中文研究報告](research/neon_baseline/README.md) · [Flux 159 中文報告](research/flux/README.md) · [Watch the replay](https://youtu.be/d-f8ahGFKUU) · [Decision API](docs/decision.md) · [Verification](docs/testing.md)

DigKiwi plays **100-line Cheese Race** on CPU in Rust. Each decision uses only the board, public counters, current piece, Hold and five previews (Next-5). The seed, hidden queue and future holes stay private.

**Flux finished in 159 pieces offline.** This is not an official Jstris record. Of [33,554,432 screened starts](research/flux/evidence/study.zip), 245 reached the final evaluation and one finished within 161 pieces. Screening can miss winners. The selected games cannot establish a success rate. A [separate unfiltered sample](research/flux/evidence/typical.csv) scored 0/64.

## Run a game

From the repository root with stable Rust, reproduce the 159-piece run.

```sh
cargo build --locked --release -p blockfish --features decision,block-stacker --bins
target/release/digkiwi-play --seed 15818451016100473251 --uniform --strategy flux
```

Expect `"status":"finish"`, `"cleared":100` and `"pieces":159`. The published game needs `--uniform`. Normal games reject SZ/ZS openings. Add `--trace` for JSON Lines or `--limit 161` for a fixed horizon.

## Choose a player

| `--strategy` | How it plays |
| --- | --- |
| **`bc4` (default)** | Evaluates full-height boards with a [spatial network](models/spatial_bc4.txt) across 16 sampled futures at depth 8, width 28. |
| `flux` | Packs six rows above the garbage into 64 bits, scores them with a [4,096-entry table](models/flux.txt) and widens the search near the finish. |
| `kite` | Shares continuations between first moves that reach equivalent positions. Compares sampled outcomes against a 161-piece goal. |
| `tilt` | Uses Kite’s search and gives favorable sampled futures more weight when no finish is found. |

Kite and Tilt reuse the Flux weights. All four use [Neon’s corrected simulator and movement rules](research/bounded_audit/REPORT.md). Enable **`--bound 161`** to stop when even an optimistic supply of non-O pieces cannot cover the remaining garbage. Bound defaults to off.

## Paired evaluation

We [froze the players](https://github.com/jush0147/DigKiwi/commit/12642c4a4323fd32dacda5e6d91dda66721c98c5) before drawing ten new seeds. Every player finished all ten games with Bound off. **Each scored 0/10 within 161 pieces.**

| Player | Mean pieces | Best | Mean digs at 161 | Median decision time through 161 |
| --- | ---: | ---: | ---: | ---: |
| BC-4 | 184.1 | 178 | 86.2 | 3,633 ms |
| Flux | 192.0 | 182 | 82.5 | 1.5 ms |
| Kite | 187.0 | 180 | 86.5 | 10.4 ms |
| Tilt | 187.2 | 180 | 85.2 | 6.4 ms |

**BC-4 used the fewest pieces on average but could not sustain 4 PPS.** It exceeded 250 ms on 1,604/1,610 decisions. Concurrent CPU load varied. This [small paired test](research/release_02/README.md) cannot rank rare-event probabilities.

On [300 earlier seeds](research/neon_baseline/results/summary.json), Kite averaged 85.79 digs at 161 pieces, Tilt 85.31 and Flux 83.23. None reached 100. The [5,005-game BC-4 benchmark](benchmarks/bc4_m5005/) used different rules.

## Integration and compatibility

* **One decision per spawn** — Use the [Rust API or JSON Lines executable](docs/decision.md) on Linux or Windows. Try `target/release/digkiwi-decide --strategy flux < docs/opening.jsonl`. The [Windows Canvas adapter](deploy/INTEGRATION.md) is separate from the search process.
* **Original BC-4 workflow** — `digkiwi --seed 102015` and `digkiwi-replay` retain the [v0.1 CLI and replay format](README-BC4.md), including legacy 4/9 refill, 90° rotations and historical input paths. Use `digkiwi-play` for comparisons under the corrected rules.

## Verify the 159-piece game

[Neon’s independent audit](https://github.com/jush0147/DigKiwi/blob/66f7ff3944a6fa6c4c4cdf67aeb7ff347b11a52a/research/flux_audit/REPORT.md) reproduced the weights and checked all 159 placements. The [corrected trace](research/neon_baseline/results/15818451016100473251.jsonl.gz) preserves every board and landing in the [original](research/flux/evidence/159.tsv). The revised finesse solver reduced the input count from 1,011 to 729. [Reproduce both versions](docs/testing.md#verify-the-two-flux-transcripts).

On this branch, [V2 still finishes in 159](research/ledge/development/review.json). Two Z placements trade order and the input count is 731. Use [the V0 build](research/ledge/REPRODUCE.md#build-the-frozen-policies-and-separate-research-tools) for the historical 729-input trajectory.

DigKiwi’s PCG seeds do not transfer to Jstris, which uses Alea. The simulator omits gravity, lock delay and real input timing. No real-time guarantee is implied.

Built on [Blockfish](https://github.com/iitalics/blockfish) by iitalics and mystery. [LGPL-2.1](LICENSE.txt)
