# Exact endgame coverage under a single unseen bag

Astra 1 · [Findings and the selected 160](README.md) · [Initial question](PLAN.md) · [A complete 160-lock input trace](results/160.tsv)

## What is fixed

The base is [79bcca31e424b137459ce8e5e347bb5354e55ff8](https://github.com/jush0147/DigKiwi/commit/79bcca31e424b137459ce8e5e347bb5354e55ff8). This retrospective study uses the conditional experiment [#375](../shortfall/README.md), the historical [Flux 159](../flux/evidence/159.tsv) and the 64 previously published V2 Wide games from [#364](../return_path/TRIAL.md). Only offline CPUs were used. The full rebuild ran in about 148 seconds on a shared Linux Xeon Platinum 8573C with a four-CPU quota, excluding the separate 139–141 probes. Those three searches were capped at two billion visits each and remain unresolved. The extra visit in the log is the guard check. No fresh seeds, policy training, live play, stopping or submission. The selected 160 has a screened Flux prefix. It was selected again for being the best continuation. No game-start success rate or interval follows from these windows.

The selected world is root 114, block 8, piece index 1, hole index 0 in [the old table](../shortfall/results/games.csv). This is world 34 in zero-based block-major order. In [job 114-08](../shortfall/trial/114-08.json.gz) the local index is 2. [archive.py](archive.py) checks that the P0, F0 and W traces coincide in each of the 64 worlds at 114. Only this one world scored 160. [replay.mjs](replay.mjs) joins the original inputs at locks 1–114 to the W trace at locks 115–160. It checks public observations at the join, input legality, bag membership, hole continuity, Hold, rows and refills. The separate [Python replay](replay_check.py) starts with empty Hold, handles the initial extra draw and checks the entire game again. The original game seed alone cannot generate this composite tape.

## One route covers a set of hidden orders

Assume occupied Hold, all remaining single-hole rows visible, no adjacent repeated hole, no horizontal garbage drift and at most 12 locks left in the question. The observation has Current and five queued pieces. At each lock exactly one source is consumed and one new letter becomes visible, even on a swap. There are u = L−6 relevant unknown sources when the deadline L exceeds six. Use u=0 otherwise. Require u≤m where m is the number of unseen types left in the current exposed bag, counting a completely fresh bag as seven. These types and the conditional distribution follow from the public history. In the selected positions the last t mod 7 items of the six sources suffice at lock t. The rule uses no inference about the true seed.

A script here is a sequence of **landings**, each specifying the piece and its four occupied cells. It may use Hold as required by the observed Current. After the first six locks, fix the held piece R and a desired list of n≤u further landings. For each piece type require its arrival no later than its first use, with one exception. The first use of R costs no draw. If R is used twice, the second use sets its arrival deadline. Reject repeated requirements for the same bag letter or required letters outside the bag.

**Claim.** A word of u revealed sources can supply the landing list if and only if it meets all those deadlines. This concerns supply alone. Movement, spawn and key limits are checked separately.

Necessity follows from counting available copies at each prefix. For sufficiency, immediately before a desired landing the multiset of usable pieces consists of the original R and the draws so far minus previous placements. The deadlines guarantee at least one copy of the desired piece remains. The multiset has exactly two members, Current and Hold. Use Current if possible, otherwise swap. Induction proves the claim. Swapping equal types does not alter the future.

Sort the k required arrival deadlines as d₁,…,dₖ. The number of compatible words of length u is

~~~text
(m−k)! / (m−u)! × ∏ᵢ (dᵢ−i+1)
~~~

An impossible deadline gives zero. Assign each required letter a distinct position in deadline order. Previously assigned positions all lie inside the current deadline, leaving dᵢ−i+1 choices. Fill unused positions freely. In particular, for a list of length n consuming R first at position f, the count is 2^(n−f) × (m−n+1)! / (m−u)!. If R never appears, it is (m−n)! / (m−u)!. Shorter successful routes admit all unused suffixes. This is a count of words, not a count of distinct policy choices. Different landing lists can cover the same word.

[routes.mjs](routes.mjs) traverses each sequence of geometric landings once, carrying the remaining multiset after lock six. It does not clone the search for each hidden order. It uses the [compulsory strip lower bound](../shortfall/PROOFS.md) on preparatory placements. It validates movement lazily on complete paths, checks exact letter masks against the product above, and filters any dependence on the extra Hold input or the spawn of the current piece. Piece IDs follow I,O,T,S,Z,J,L. Each step stores piece ID, canonical rotation, left column and bottom relative to the garbage top. A dig has bottom −1. Empty Hold, future hidden garbage and a second unknown bag require additional logic.

## When choices may depend on letters

Let a world be a length-u word. There are m!/(m−u)! equiprobable worlds. A script is available in a world when its landings are physically attainable and the word supplies them. In a decision node after t locks, worlds indistinguishable so far must use the same next action. For each action, split the worlds by the next revealed letter, sum the child win counts, then choose the largest sum. Empty branches score zero. Once u letters are known, any feasible completion may be chosen in its own world. This recursion is exact by induction. Randomizing between actions cannot exceed their maximum. Irrelevant later previews can only randomize the decision once all playable sources are known.

The direct solver groups compatible (route, word) pairs from the root. For a delayed observer, through t locks the first max(0,t−delay) letters are visible, capped at u. A different test forces k fixed initial landings and then releases all accrued information. The [compressed solver](compressed.mjs) unions word sets under equal prefixes and works backward, adding sibling counts before maximizing over actions. It cross-checks the direct solver on the 494 zero- and one-preparation queries, then covers another 333 two-preparation queries. No code grants a late observation to an earlier move.

For a route prefix, let V be the best attainable chance at that public state and Q the chance after fixing the actually played action, before the next reveal. V−Q is nonnegative. The change from Q to the next V is a reveal surprise with conditional mean zero under the tape model. Their difference telescopes to the final outcome minus the initial probability. A surprise can erase the last chance **after** a costly action. The timing of the zero alone does not assign responsibility. The same public state can appear in overlapping questions, so sums across windows are not independent estimates of a policy's value.

[all.jsonl](results/all.jsonl) includes all cases in spare-budget, game, turn order. The three budgets are 0,1,2 extra placements beyond the visible garbage count g (5 through 9). Require all holes visible, 7≤L≤12 and the single-bag condition above. No score filter. The field reachable grants perfect future source information, oracleFirst fixes one common first decision and then permits perfect information, legal enforces the actual reveal order, front fixes successively longer initial sequences through lock u, fixed fixes six landings, and single uses just one physical script. wideFirst fixes the actual Wide first action and permits optimal legal recovery. In along, before and choice use total as denominator, after uses next. A negative deepest means that the actual word was impossible even with hindsight. Otherwise it is the longest historical prefix among winning scripts for that word. The outcomes zero, action, reveal, late and finish identify initial impossibility, last chance lost by an action before all letters were known, last chance lost on a reveal, later decision loss, and actual on-time completion. The outcome on actual tapes is checked against the archived finish, with no intervention applied.

## Physical and information audits

* [unrestricted.cpp](unrestricted.cpp) generates a superset using 162 horizontal shapes rebuilt from the second simulator by [reference.py](reference.py). It ignores the ceiling, key budget, spawn and movement, keeps collision, support and row removal, and ignores any refill's height penalty. The variable-bag runs do not use the strip test or an area bound. The separate actual-tape runs grant the entire future including hidden garbage and use only the basic blocked-row vacancy bound. Every digit of that tape stays on the evaluator side. Each line E in [relaxed.txt](results/relaxed.txt) gives the case, visits, hits and completion flag. A zero flag is inconclusive.
* [proof.py](proof.py) checks physical endpoints against simulator rotations and first valid kicks. It tries both the discrete 40-command model and an upper model that permits arbitrary unit descent and no key limit. For the detailed supported-path checks the latter adds no routes. It independently tests supply using actual Hold swaps for each word and solves the information constraints backward. The complete winning branches, inputs and hidden-word sets are in [cases.json](results/cases.json). Only the steps corresponding to the public reveal history are selected. [Summary and minimum covers](results/summary.json) use distinct success sets with subsets removed, enumerate smaller covers and check that representative routes of the listed minimum covers can still be scheduled legally.
* An exploratory panel pass encountered the older distance routine's explicit range assertion at the floor. The earlier nine-row work did not require this range. A rotated piece's bounding box can extend below row zero even when all occupied cells fit. [floor.mjs](floor.mjs) uses a four-row bias for signed origins and retains the assertions. We regenerated the affected calculations. The shared simulator and earlier branches are untouched.
* [wide.mjs](wide.mjs) keeps only prefixes admitting a legal successful completion. Given public states, the unmodified CPU host either chooses Wide's usual action or, only at the root of the right-side comparison, is replaced by the specified S landing. Every surviving extension is checked. For both 147 and Flux 150 the last unseen tile of the current bag is forced once all usable letters arrive. Four extra previews from the next bag may still influence Wide before the last lock. The complete 7×6×5×4=840 continuations per successful order are checked, including all dropped candidates through the upper argument. [Inputs by prefix](results/wide.json.gz) contain no seed. [Second replay](results/replay.json) shares transitions only with matching physical state, current, Hold and keys. It verifies coverage of every successful prefix and all its extensions. The 840 completions per order are not independent games.
* All claims concern discrete offline inputs. No natural fall timing, lock timer, Windows display latency, PPS or throughput benefit was measured. These exhaustive computations are evaluation tools. They are not a real-time replacement for Wide. Independent review by another researcher is pending.

## Reproduction

From the published branch root. Linux, Bash, Node 24.22.3, Python 3.12.14, g++ 14.2 and Cargo for a full rebuild. Leave assertions enabled. The second simulator version is pinned by file hash in [the imported checker](../exit_cost/check.py).

~~~bash
W=$(mktemp -d)
git clone https://github.com/jush0147/jstris-replay-reconstructor.git "$W/reconstructor"
git -C "$W/reconstructor" checkout --detach 35eb0f574f327bdd939210157088e146eb7af25b
export PYTHONPATH="$W/reconstructor"
bash research/lifeline/check.sh audit
~~~

The audit reconstructs the selected trajectory, all detailed decisions and the published statistics, checking the stored panel, upper-search output and Wide traces. For new policy queries and enumeration of all panel windows and complete upper tests, run the following. The original switch-host SHA-256 was 0937b7a91e665e3937885b936ce587b0bfb17c4720c691039a88b2374cad41d9. Native build hashes can differ across machines.

~~~bash
bash research/exit_control/switch_build.sh "$W/bin"
bash research/lifeline/check.sh rebuild "$W/bin/switch-host"
~~~

Each step checks regenerated prerequisites against the published evidence before downstream code reads it. Results are written under a new temporary directory. To repeat the separate high-budget probes at 139–141, which can take several additional CPU minutes, use the following from the same shell.

~~~bash
cd research/lifeline
g++ -O3 -march=native -std=c++17 unrestricted.cpp -o "$W/ref"
python3 -B reference.py actual141 actual140 actual139 | "$W/ref" > "$W/limits.txt"
cmp results/limits.txt "$W/limits.txt"
~~~
