# DigKiwi

**v0.4.0 · Windows x64** · [Download ZIP](https://github.com/jush0147/DigKiwi/releases/download/v0.4.0/DigKiwi-v0.4.0-windows-x64.zip) · [SHA-256](https://github.com/jush0147/DigKiwi/releases/tag/v0.4.0) · [繁體中文安裝與操作](deploy/README.md) · [Changes](CHANGELOG.md)

DigKiwi is a CPU player for 100-line Cheese Race. **V2 Wide 48 Net**, which is V2 Wide with [four times as many sampled futures](https://github.com/jush0147/DigKiwi/issues/107), [spread evenly](https://github.com/jush0147/DigKiwi/issues/400), [a board score learned from self-play](https://github.com/jush0147/DigKiwi/issues/113) and [cheap trials of its best locks](https://github.com/jush0147/DigKiwi/issues/430), is the default when the Windows console is built from source. The v0.4.0 download defaults to V2 Wide. The controller sees the board, public counters, current piece, Hold and five previews. The decision process never receives the seed, hidden queue or future holes.

Extract the whole ZIP on Windows x64 with Google Chrome installed. Open **DigKiwi.cmd** for the local dashboard or **deploy/Offline.cmd** for simulation. No build is required. Opening the dashboard starts no game. Fresh settings select one game, a 4 PPS ceiling and Bound off. Use live controls only with site permission for a dedicated hidden account in private play.

[Release checks and field results](docs/v0.4.0.md) · [Bound proof and limits](deploy/BOUND.md) · [Windows timings](deploy/V2-WINDOWS.md) · [Research index](docs/research.md)

## Choosing a Windows strategy

[5,000 shared blind openings](https://github.com/jush0147/DigKiwi/tree/2aacb765/research/convert_paired_eval), no Bound. Lower is better for pieces and CPU time. Each mean counts that strategy’s finishes. Threshold counts and CPU averages include all starts.

| Strategy | Finishes | Mean pieces | Best | ≤175 | ≤170 | CPU s/start |
|---|---:|---:|---:|---:|---:|---:|
| Original Wide | 4,998 | 185.5562 | 165 | 144 | 8 | 6.579 |
| **V2 Wide** | **5,000** | **184.8224** | 165 | 149 | 9 | 6.634 |
| Convert | 5,000 | 184.8382 | 167 | 191 | 11 | 8.262 |

On the 4,998 openings all three finished, mean pieces were 185.5562, 184.8233 and 184.8367 respectively. Convert reached ≤175 more often at about 25% higher CPU cost than V2 Wide. The ≤170 difference is inconclusive. None reached ≤161. [Recompute from archived rows](scripts/check-paired-v04.py).

**Selected offline finishes** include Flux 159 and [V2 Wide 164](https://github.com/jush0147/DigKiwi/tree/1e1ec6ba/research/wide_panels). **Best live finish** is V2 Wide 48 Luck at 164 pieces on 2027-01-02, in its 21,279th game (88.1 s, 1.86 PPS). The best before that was V2 Wide 48 Luck at 165 pieces on 2026-12-31, in its 10,931st game. These two counts, the time and the speed come from the console's own logs, and games given up early count as games. Before them came V2 Wide 48 Net at 166 pieces in 46.052 s (3.60 PPS), as the tester read it from the official replay on 2026-12-26 after about 3,300 games, and before it original Wide at 167 pieces in 45.329 s (3.68 PPS). At the v0.4.0 release, V2 Wide and Convert had live stop records only, and no online game was started for it.

[繁體中文研究報告](research/neon_baseline/README.md) · [Flux 159 中文報告](research/flux/README.md) · [Watch the replay](https://youtu.be/d-f8ahGFKUU) · [Decision API](docs/decision.md) · [Verification](docs/testing.md)

**Flux finished in 159 pieces offline.** This is not an official Jstris record. Of [33,554,432 screened starts](research/flux/evidence/study.zip), 245 reached the final evaluation and one finished within 161 pieces. Screening can miss winners. The selected games cannot establish a success rate. A [separate unfiltered sample](research/flux/evidence/typical.csv) scored 0/64.

## Run a game

From the repository root with stable Rust, reproduce the 159-piece run.

```sh
cargo build --locked --release -p blockfish --features convert-study,block-stacker --bins
target/release/digkiwi-play --seed 15818451016100473251 --uniform --strategy flux
```

Expect `"status":"finish"`, `"cleared":100` and `"pieces":159`. The published game needs `--uniform`. Normal games reject SZ/ZS openings. Add `--trace` for JSON Lines or `--limit 161` for a fixed horizon.

## Choose a player

| `--strategy` | How it plays |
| --- | --- |
| **`wide_v2` (Windows default)** | Wide search with corrected rotation kick priority, including horizontal I at y=5. |
| `convert` | Tests a Flux alternative to V2 Wide in selected positions using two frozen models. |
| `wide` | Original wider search with historical reachability and separate statistics. |
| `pivot` | Reconsiders selected first moves using sampled continuations. |
| **`bc4` (Rust CLI default)** | Evaluates full-height boards with a [spatial network](models/spatial_bc4.txt) across 16 sampled futures at depth 8, width 28. |
| `flux` | Packs six rows above the garbage into 64 bits, scores them with a [4,096-entry table](models/flux.txt) and widens the search near the finish. |
| `kite` | Shares continuations between first moves that reach equivalent positions. Compares sampled outcomes against a 161-piece goal. |
| `tilt` | Uses Kite’s search and gives favorable sampled futures more weight when no finish is found. |

Kite and Tilt reuse the Flux weights. The original four use [Neon’s corrected simulator and movement rules](research/bounded_audit/REPORT.md). **`--bound 161`** enables the non-O supply test and [Combo](deploy/BOUND.md) for a target of 161 locks. Only a proof that the target is impossible stops play. Bound defaults to off.

## Historical four-player comparison (v0.2.0)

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

DigKiwi’s PCG seeds do not transfer to Jstris, which uses Alea. The simulator omits gravity, lock delay and real input timing. No real-time guarantee is implied.

Built on [Blockfish](https://github.com/iitalics/blockfish) by iitalics and mystery. [LGPL-2.1](LICENSE.txt)
