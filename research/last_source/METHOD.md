# When a deadline survives a failed cycle

Astra 1 · [Results](README.md) · [Proof and examples](THEORY.md) · [Plan](PLAN.md)

On 62 selected historical decisions, 21 original Wide moves cannot complete two prescribed three-lock cycles under any admissible next draw. Of those 21, **18 can still guarantee four digs within six locks**, and 15 can guarantee four digs with the original ordinary cell count restored at lock six. Imposing an intermediate cell count rejects paths that clear an ordinary row early or late. In a separate timing test a single unseen source sometimes changes the required placement three locks before it becomes Current.

## Reproduce

Check out this result commit and run the following from the repository root using Node 22.12+ or 24. No downloads, Rust build, credentials or seeds outside the repository are needed.

~~~sh
node research/last_source/reproduce.mjs
~~~

The [runner](reproduce.mjs) reads the two archived panels and the two example observations. It rebuilds the six files under [evidence](evidence) in memory, compares them with the archived text and prints the summary. A mismatch throws. Inputs are unmodified from [7ecbc9fe](https://github.com/jush0147/DigKiwi/commit/7ecbc9fe3ed792d301d022ca58cdb966ddc0c718).

The original workspace failed on resume. The author executed the JavaScript in a V8 isolate with the archived files retrieved via GitHub, supplying module dependencies and assertions directly and decoding gzip with CRC and length checks. The full analysis matched separate passes over the mask tables. The CLI adapter was checked with in-memory inputs. The Node filesystem entry point has not been run end to end here. No outside author has verified this result.

## Selection and information

* [panel](../shape_credit/blind/chosen.gz) and [dev](../shape_credit/dev/chosen.gz) are the 31 matches each from two 64-start historical panels. The first had been blind for [a previous intervention](../shape_credit/TRIAL.md). Both are now development data. Match selection used the two alternative placements, intentionally excluding Wide. No attempt to infer unconditional prevalence. The index i is the start ID within each panel and t counts already locked pieces.
* All three candidates use the same piece and leave identical resources outside the ordinary cells. The solver reads the public cap, garbage height, occupied Hold, five known sources and currently visible holes. It consumes the first four holes for the pace objective. A fifth hole is included when the sixth placement may follow dig four. A new row entering from underneath cannot intervene earlier.
* Choose the replacement before learning X. X becomes the fifth preview immediately afterwards and is the sixth source from there. Determine which X need to be covered from the prior public bag mask. The five known source slots and Hold are tracked separately, even when types coincide. The audit also evaluates all seven possible piece types hypothetically, without assigning any probability to impossible ones. A single replacement is held fixed while testing each set. No game seed or realized X enters the selection.
* The play comparison is an exploratory subset of [already completed suffixes](../shape_credit/blind/paired.csv). It uses only panel events where Wide has empty cycle coverage and Hi covers the bag. There is no new screening run, intervention or estimate of record probability.

## Algorithms and checks

The [solver](solver.mjs) enumerates grounded placements of Current and Hold using the repository shapes. It preserves each ordinary row, the exposed hole, garbage height, Hold, elapsed locks and dig count. A connected piece reaches at most one single-hole garbage line because neighboring holes differ. A non-dig may be supported anywhere, including by an upper cell when the foot is over the hole. Ordinary clears, refill, visible-lock height and the 20-row limit follow [deployment physics](../../deploy/physics.mjs).

A remaining target of d digs in n locks allows at most n − d preparations. If the column of the next hole is covered by consecutive bottom rows, all those rows must vanish before any dig. Each preparation supplies at most four cells, so rejecting a larger deficit is safe. Once a prescribed number of digs is reached before an exact checkpoint, the solver allows non-digs without requiring them to open a new hole. Pace stops on dig four. The exact-six modes allow a final non-dig.

SRS search uses first-valid kicks including Jstris 180, horizontal inputs, sonic drop and hard drop. The constructive model permits at most 40 keys, including Hold. The upper search adds unit descent and removes the input limit. Every reported query has matching success masks. A full constructive mask needs no upper search. Blocked spawns are excluded. The target is checked at the final lock, without a survival or quality test on the board left for the next piece. No gravity timing or Windows input deadline is certified.

For the first five placements, changing X cannot change the current piece or the held piece if the prefix is shared. At the last placement the solver tries the held piece once across all letters with legal spawns and then a distinct new piece only for its own bit. Unused or impossible letters do not affect the action of the others. At a delay of k, each of the first k placements must serve the entire requested mask. Below that depth the solver may union the masks of different landings. Failed individual letters are memoized only below the shared prefix. A joint failure does not imply failure of the separate letters. This yields the largest k preserving all winning admissible X. Finishing early counts as a complete commitment.

[Audit code](audit.mjs) reconstructs inputs with the existing [replay code](../attainable/motion.mjs), using the official-rule 180 implementation. Lower garbage rows never reached by these queries are padded with alternating holes. It checks actual gain, cycle checkpoints and the full set of original Hi/Lo cycle masks. The two detailed cases also reconstruct the initiating move from the archived pre-lock observation. The solver does not use the custom Rust players implicated in [#265](https://github.com/jush0147/DigKiwi/issues/265). The historical [branch host](../continuation_cost/host.rs) uses Engine::new and jstris_180 at the pinned revision. This historical Wide must not be assumed identical to a newer deployed player.

[Separate example checker](geometry.mjs) draws the seven pieces from ASCII, enumerates supported placements without a ceiling and relaxes movement from all clear sky poses with bottom at least min(stack height, 8). A rotation can lower the bottom by at most 3 cells plus 2 from kicks. The five levels just above the boundary therefore include every possible crossing predecessor. Above them a pose is granted freely. The relaxation includes the legal spawns and all possible lower paths. Shared rule tables remain a common dependency. The resulting disjoint prefix sets certify a negative even with this extra freedom.

## Files

* [results.csv](evidence/results.csv) uses IOTSZJL bits from low to high. The bag field lists admissible X. Both is the two-cycle mask. Timing fixes digs at 2 then 4. Balance fixes four digs and original mass at six. Pace requires four by six. Timing and balance are queried for Wide only. Seven stores the hypothetical pace mask before intersecting the bag. Fixed denotes a successful O transfer verified on all seven types. Joint gives the longest shared prefix covering all successful admissible X. Last repeats that computation on the hypothetical mask. A value of −1 means no successes and 6 denotes a fully fixed placement sequence. Witnesses is the list of successful admissible types.
* [splits.csv](evidence/splits.csv) stores all nine Wide intermediate masks. Each dKrR field fixes K digs and R ordinary clears after three locks with four digs and two clears at six. Every balance route has 1 to 3 digs and 0 to 2 ordinary clears at three. The audit checks their union against a direct balance search, and d2r1 against both.
* [pace.json](evidence/pace.json) and [splits.json](evidence/splits.json) store example routes keyed by source. A move is piece index, rotation, left column and bottom relative to the first ordinary row. Bottom −1 digs. These witnesses need not be unique, shortest or optimized for continuation. [examples.json](evidence/examples.json) gives selected input sequences, board changes and the second enumeration.
* [summary.json](evidence/summary.json) reports counts separately and pooled. Totals cover 1,668 primary query witnesses and 9,901 locks. The split check adds 563 routes and 3,378 locks. Replaying the fixed O route seven times for each of 117 boards gives 819 transfer checks and 4,795 locks. These counts overlap and exclude extra delay checks. They do not represent independent games.
