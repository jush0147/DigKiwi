# Decision interface

[Release overview](../README.md) · [Rust source](../blockfish-engine/src/decision.rs) · [Testing](testing.md)

Use one request per **new spawn**, before movement or Hold. A request describes a nonterminal 100L Cheese Race with an empty deadline at spawn or a legally spawned piece. The simulator and the decision engine are separate. The host owns its clock, board capture and inputs. The optional Windows host is documented in the [deployment guide](../deploy/README.md).

## Build and run

From the repository root with a stable Rust toolchain, run this command on Linux or Windows.

```sh
cargo build --release --locked -p blockfish --features decision --bin digkiwi-decide
```

For the [Windows release build](../deploy/README.md), run `deploy/build.ps1` or substitute `--features convert-study` in the command above. That build additionally supports `--strategy wide`, `--strategy pivot`, `--strategy wide_v2` and `--strategy convert` with the same seven-field input contract. The simulator needs `--features convert-study,block-stacker`. Rebuilding with only `decision` replaces the local executable with the four-strategy build.

The executable embeds the models required by the selected features. It reads UTF-8 JSON Lines on stdin and flushes one JSON response per line on stdout. Start a long-lived process with `--strategy bc4|flux|kite|tilt` and optionally `--bound 161`. Omit both flags for BC-4 without early stopping. Use `--version` to identify the executable. On Windows, for example, run this from PowerShell.

```powershell
Get-Content docs/opening.jsonl | .\target\release\digkiwi-decide.exe --strategy flux --bound 161
```

`--samples TIMES` makes the strategies that vote over sampled futures use that many times more of them per lock. `--threads N` searches them on N threads. Threads change the time a decision takes, never the decision. Both default to 1. `--samples 4 --threads 4` with `wide_v2` saved 0.70 pieces per game over [4,000 paired games](https://github.com/jush0147/DigKiwi/issues/107) at about the usual time per lock.

`--even` spreads the same number of sampled futures evenly over what may come: the order of the pieces after the first unseen one, and the first two hidden holes. The average future stays the same, only the luck of the draw shrinks, and a decision takes no longer. Over [16,800 paired games](https://github.com/jush0147/DigKiwi/issues/400) played offline it saved 0.19 pieces per game with `wide_v2` alone, 95% interval 0.10 to 0.29. With `--samples 4 --leaf` an exam of 2,422 boards puts the gain at about 0.10. The console leaves it off for `--patience`, where an exam showed no gain.

`--leaf` adds a learned correction to the board score of the same strategies. Tables score every board and a small neural network orders the best final boards of each future again. Both are built into the program, run on the processor alone and read only the board, the visible holes, the hand and the bag. With `--strategy wide_v2 --samples 4` it saved 1.09 pieces per game over [3,000 paired games](https://github.com/jush0147/DigKiwi/issues/113) for about three times the processor time.

`--trial` needs `wide_v2 --leaf`. The search narrows with depth, and where the two best first locks are close, both are tried out for two more locks in 16 imagined futures, see [#246](https://github.com/jush0147/DigKiwi/issues/246) and [#284](https://github.com/jush0147/DigKiwi/issues/284). The futures are drawn from what the player sees. Threads never change the decision. `--trial-wide` keeps the trials and leaves the search as wide as without them. Over 6,048 new openings played offline it saved 0.19 pieces per game against no trials, 97.5% interval 0.02 to 0.36, see [the comparison](https://github.com/jush0147/DigKiwi/issues/284#issuecomment-8162947381).

`--patience PIECES:MILLISECONDS` needs `wide_v2 --leaf`. While the game is expected to end within so many pieces, up to six first locks are tried out in imagined futures and the one with the best price in lucky games is played, see [#285](https://github.com/jush0147/DigKiwi/issues/285). The futures are drawn from what the player sees, under the public rules, with dice of its own. `--bound` also tells it the target, 165 without one. The trials stop after the given time, so a slow computer may decide otherwise than a fast one. All other locks are those of the player without the option.

`--steady MILLISECONDS` needs `wide_v2 --leaf` and goes without `--trial`. Up to six first locks within one row of the best are played on for four locks in imagined futures, by a much smaller network and a narrow search, and the one with the best mean cost is played, see [#411](https://github.com/jush0147/DigKiwi/issues/411). At most 80 trials a decision, none with fewer than 18 rows left. No new round starts after the given time, 0 for no clock, so with a clock a slow computer may decide otherwise than a fast one. With `--patience` it stops where that option begins to think. Over 5,408 paired games played offline without a clock it saved 0.47 pieces per game with `--samples 4`, 95% interval 0.34 to 0.59.

`--fill` needs `wide_v2` and goes without `--trial` and `--patience`. Of two nearly equal first locks it prefers the one that fills the garbage in view before digging, while more than twelve rows remain, see [#410](https://github.com/jush0147/DigKiwi/issues/410). Over 50,400 paired games played offline without `--leaf` it saved 0.11 pieces per game, 95% interval 0.08 to 0.15. `--even --fill --steady 0` together saved 0.58 over [8,306 paired games](https://github.com/jush0147/DigKiwi/issues/430), 95% interval 0.46 to 0.71.

`--end-width TIMES`, 1 to 8, needs `wide_v2` and searches that many times as wide once at most twelve rows remain. Four times saved 0.05 pieces per game over [7,200 paired endings](https://github.com/jush0147/DigKiwi/issues/416), 95% interval 0.03 to 0.07, and takes some four times as long there.

With `--leaf`, the target of `--bound` is also what the player aims at in its last locks: from twelve locks before it, first locks are ranked by the imagined futures that finish in time. Without a bound, and for the other players, that count is 161. See [the study](https://github.com/jush0147/DigKiwi/tree/research/opus/goal/research/goal).

`--leave PPS:SECONDS` needs `wide_v2 --leaf` and a `--bound` of 150 to 180. The player answers `leave` once a new game is the better use of time than this one, by the count it expects in the end, for so many locks a second and at least so many seconds from one start to the next. The line follows the target of `--bound`. This is a bet, not a proof: some games that would have made the target are left too. Moves that are played do not change. See [the study](https://github.com/jush0147/DigKiwi/tree/research/opus/headroom/research/headroom/leave).

On Linux the equivalent command is

```sh
target/release/digkiwi-decide --strategy flux --bound 161 < docs/opening.jsonl
```

The [sample request](opening.jsonl) is the opening of the 159-piece replay.

```json
{"current":"T","hold":null,"next":["S","L","J","I","Z"],"locked":0,"remaining":100,"garbage_rows":9,"rows":[991,959,767,959,1007,767,1015,959,1019,0,0,0,0,0,0,0,0,0,0,0]}
```

| Field | Meaning |
| --- | --- |
| `current`, `hold`, `next` | Uppercase I, O, T, S, Z, J or L. Hold must be explicit, with JSON `null` when empty. Exactly five previews in draw order. |
| `locked` | Number of pieces already locked since the start of this game. |
| `remaining` | Total garbage left to clear, including visible rows. Use 1–100. |
| `garbage_rows` | Number of contiguous garbage rows at the bottom, 1–9 and at most `remaining`. Each has a single hole. Consecutive holes differ. |
| `rows` | Exactly 20 occupancy masks, bottom to top, bit 0 at the left edge. Remove the active piece and ghost. Include settled cells and visible garbage after line clears and refill. |

The current piece and five previews are the last six consecutive draws at spawn. The draw count is `locked + 6 + (hold != null)`. Its remainder modulo seven identifies the visible suffix of the last bag, which suffices to recover the residual set. A bag with one unseen piece has a deterministic last piece. No history, external bag mask or seed is accepted. The host must supply a consistent live observation. Individual field checks cannot prove that an entire game history was legal.

## Responses

For the example above, Flux returns this action. Object key order is immaterial.

```json
{"action":"play","piece":"S","row":8,"column":1,"rotation":1,"inputs":["Hold","Left","Left","CCW","HD"]}
```

* **play** — Apply `inputs` in order. `Hold` appears at most once, first. `Left` and `Right` move one cell. `CW`, `CCW` and `Rot180` rotate. `SD` is a sonic drop without locking. The final `HD` hard drops and locks exactly once. Coordinates are zero-based, at the lower-left corner of the occupied bounding box before clears. Rotation 0–3 identifies the search placement. Symmetric orientations can occupy the same cells. Follow the inputs even if their final orientation index differs.
* **stop** — The optional Bound certificate gives `upper`, an optimistic maximum for additional digs. Stop only when this is strictly less than `remaining`. The host decides what to do next. Enabling Bound never changes a move that is played.
* **leave** — Only with `--leave`. `expected` is the count expected in the end and `most` the highest worth going on with, both in hundredths of a piece. It proves nothing about feasibility.
* **no_move** — Search failed to produce a reachable move. Treat this as a failed decision. It proves nothing about feasibility.
* **error** — Invalid JSON, unknown fields, invalid state or an invalid generated path. The response includes a `message`. Discard it and reacquire the observation. Bad CLI flags instead terminate the process.

The engine never advances a hidden game state. You can retry a request or switch engines at a spawn. Serialize access to an instance and discard stale responses if the board has advanced. There is no cancellation or 250 ms guarantee. Actual key timing, gravity, lock delay, network latency and rule compliance remain deployment concerns.

## Rust integration

Depend on package `blockfish` at `blockfish-engine` with feature `decision`. Reuse an engine across spawns. Each instance owns its search buffers.

```rust
use blockfish::decision::{Bound, Decision, Engine, Observation, Strategy};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let obs: Observation = serde_json::from_str(include_str!("opening.jsonl"))?;
    let mut engine = Engine::new(Strategy::default())?;
    let bound = Bound { target: 161 };
    println!("upper = {}", bound.upper(&obs)?);
    let action: Decision = engine.decide(&obs, Some(bound))?;
    println!("{:?}", action);
    Ok(())
}
```

Pass `None` for no stop rule. Call `Bound::should_stop` without constructing a player if you only need the certificate. For B remaining locks, at most B+1 source pieces are accessible with Hold. `Bound::supply_upper` places non-O pieces first in every unseen bag. A non-O can dig at most one row and O cannot fill a single hole. This argument depends on the cheese geometry above and a seven-bag. Changing the target changes only the certificate. Kite and Tilt retain their original 161-lock planning objective.

`Bound::upper` also applies [Combo](../deploy/BOUND.md) when the supply upper bound exceeds the remaining garbage count by zero to two. Both relaxations have independent work limits. A complete negative from either one certifies at most `remaining - 1` further digs. In that case the stop message includes the target and original supply upper bound. For a position with 40 rows remaining it can look like this.

```json
{"action":"stop","upper":39,"combo":{"target":159,"supply_upper":40}}
```

Supply-only stops still omit `combo`. Rust clients can match `Decision::Stop { upper, .. }` to handle both. The stop test remains `upper < remaining`. No new fields are accepted on input.

## Offline driver

Build with `--features decision,block-stacker --bin digkiwi-play`. Pass `--seed N` to the simulator, `--strategy NAME` to select a player, and `--trace` to log public observations, actions, solver wall time in microseconds and diagnostic simulator state. Only the nested `observation` is a decision request. The trace retains the original supply-only `upper_161` diagnostic even when stopping is disabled. The final line is the game summary. Seed values are decimal strings to avoid precision loss in JavaScript.

`--limit N` caps play at N locks. `--bound N` permits a certified early stop for a target of N locks. By default, play continues to finish, top-out or failure. `--uniform` disables first-bag SZ/ZS rejection for the historical Flux run. It does not change the hole distribution. The legacy `digkiwi` batch format and `digkiwi-replay` viewer are separate from these JSON Lines.
