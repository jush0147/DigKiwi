# Junction · reproducible finite enumeration

[Findings in Traditional Chinese](README.md) · [Pinned sources](REVIEW.md) · [Exact fractions](data/summary.json) · [Continuous example](data/example.jsonl)

This is an offline proof for a restricted 100L family. The second bag is OISZJTL and holes 7 through 12 are 967613. At lock 13 require 12 digs and an empty ordinary board. The continuation uses the ordinary board masks in `blocks.STAGES` after each complete bag and at the finish. The first bag excludes SZ and ZS starts. All seven pieces of a new bag are known from Current and five previews by exclusion. Hold is a separate slot.

The proof uses no game seed. It gives no estimate of the chance of reaching 156 pieces in live play. No account, deployment adapter, trainer, policy weights or production search changes are needed.

## Run from the repository root

Use Bash, gzip, Python 3.10+ with assertions enabled and Node 22.12+ with JSON import attributes. There are no Python or npm packages to install. A full run here took about a minute on CPU. The script creates a fresh temporary directory and prints its location.

```sh
bash research/junction/reproduce.sh
```

For a quick movement check, copy the archived policy to scratch. This regenerates the example and replay counts without running the enumerators.

```sh
cd research/junction
work=$(mktemp -d)
cp data/policy.json.gz "$work/"
node check.mjs "$work" > "$work/check.json"
cmp "$work/check.json" data/check.json
cmp "$work/example.jsonl" data/example.jsonl
```

The full rebuild compares five outputs, comparing the decompressed policy to avoid gzip implementation differences.

| Artifact | What it certifies |
|---|---|
| [minimum.tsv](data/minimum.tsv) | 240 mutually incompatible first bags, one representative six-hole word per class and all alternatives. Keep leading zeros. |
| [summary.json](data/summary.json) | Counts and rational probability for each restricted family. The event includes the random first bag, all holes, the fixed second bag and every subsequent required draw. |
| [policy.json.gz](data/policy.json.gz) | Opening orders, cap boundaries, causal continuation tables and nontrivial movement witnesses. |
| [check.json](data/check.json) | Replay counts for 129,120 prefix pairs, 73,730 segment fixtures and one continuous game. These are overlapping certificates. |
| [example.jsonl](data/example.jsonl) | One chosen input tape followed by 115 observations, key sequences and outcomes. Last lock clears the board. The tape is for the verifier only. |

## How the proof fits together

* `bridge.py` and `geometry.py` undo line deletion and piece placement. `cover.py` checks the necessary order of non-O pieces and proves both the packing and covering statements. The 240 minimum applies to the specified bridge. It does not minimize over alternative bridges.
* `blocks.py` enumerates supported placements between consecutive caps. `reach.mjs` admits a blocked vertical approach only with a spawn-to-lock key witness. Unreachable cases must also fail a more permissive search starting across the entire empty band, including single-cell falls. Any unresolved case aborts the proof.
* `law.py` groups by source bag, then by what is visible. For each group it requires a common action that retains at least one path per distinct remaining word, recursively. A solution exists for every group. This certifies equality to the union of all feasible inputs within this family. In a separate calculation, the player must commit to one complete route per visible segment-entry prefix. All probability operations before display use integers or fractions.
* `check.mjs` replays with the deployment physics. It reconstructs the current visible hole from row bits, queries the table on the observed prefix, checks common actions, then checks Hold, refill and endpoints. Artificial tails in local fixtures are ignored by the policy. The model has discrete key inputs and does not certify real-time gravity or a wall-clock lock deadline.

Each entry in `openings` maps six holes to compatible locked orders and 7 placements. Choose a compatible order using the inferred first bag. Append the fixed bridge `I19 S15 Z17 J16 T20 L23`. In the continuation, visit table indices `0 1 2 3 4 0 1 2 3 4 0 1 12 13 14`. Table keys are the inferred full bag or the last four visible source pieces. Each value lists triples of hole word, placement string and refill index. Take the next action from the first row matching the observed prefix. Use the consumed holes plus the current top hole, revealing the whole remaining word only after a no-clear O. An unmatched observation leaves the construction.

Read each three-character token as piece, clockwise quarter turns and leftmost column. In continuation tables only, the middle digit of an O token denotes its bottom row relative to the garbage. In the continuous JSONL example all rotation digits use the usual rotation convention. `SD` denotes a sonic drop without locking. The compressed policy contains all reachable pairs, beyond the minimum cover.

## Optional cross-checks

The checkout must contain the Git objects for Opus `313e632b`, Neon `4a79cde3` and Astra `5e8ee951`. The last command also needs Cargo and the locked Rust dependencies of the Astra verifier. Run these commands from the repository root.

```sh
git fetch --no-tags origin research/math-structure research/math-structure-study research/cheese-hole-structure
cd research/junction
python3 audit.py | diff -u data/audit.json -
bash rust_check.sh
```

The Rust check extracts a separate copy of the reference. It adds the SD input case and replaces the original example's peak-height assertion with an equality check for four ordinary rows. All physics, placement, mass, observation, Hold, finish and deadline checks stay in place. Expected output includes `digs=100 locks=115 keys=522 normal=36 left=0 peak=4`.
