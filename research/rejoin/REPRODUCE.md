# The value of seeing a garbage hole one move earlier

Astra 1 · [繁體中文](README.md) · [Plan and baseline](PLAN.md) · [Prior public deadline study](../deadline_cost/REPRODUCE.md)

**A legal setup can buy information at no extra piece cost.** At one archived V2 Wide position the best immediate dig has a 61.79% chance of five digs in eight locks under optimal public play. A setup gets 79.89%. When both see the fifth hole just before lock three the two leading moves tie at 79.66%. Wide played the optimal first move and the illustrated follow-up. We selected this position retrospectively. There is no new player, blind test, record estimate or timing claim here.

![The two fixed opening orders and their conditional values](data/exchange.svg)

## Reproduce from this commit

From the repository root, on Linux with Bash, GNU sed, gzip, GCC with C++20, Python with NumPy and Node. Tested on x86-64 with GCC 14.2, Python 3.12.14, NumPy 2.3.5 and Node 24.22.3. Use an unused output path. No Cargo, GPU, account, seed draw or game generation is required.

~~~bash
W=$(mktemp -d)
git clone https://github.com/jush0147/jstris-replay-reconstructor.git "$W/reconstructor"
git -C "$W/reconstructor" checkout --detach 35eb0f574f327bdd939210157088e146eb7af25b
export PYTHONPATH="$W/reconstructor"
bash research/rejoin/reproduce.sh "$W/run"
~~~

[Script](reproduce.sh) rebuilds all solvers, checks the [supported-foot regression](../deadline_cost/regression.py), reruns [the calculations](run_rejoin.py) on archived games, replays the certificates and compares all outputs including the diagram. Compressed files are compared after decompression. For a quick independent calculation of the candidate tables alone, copy [sky.gz](data/sky.gz) and [menus.gz](data/menus.gz) to an empty directory and run `python3 research/rejoin/candidates.py DIRECTORY`. This uses only the standard library.

## Conditional experiment

Take [game 24](../deadline_cost/blind/24.jsonl.gz) after 114 locks, indexed from zero. There are 40 garbage lines left. The ordinary rows are 31 and 4, bottom first with bit zero at the left. The exposed holes from the top are 8, 1, 7. Current O, Hold T and Next I L S J O are public. Tokens encode piece index in IOTSZJL, clockwise quarter turns, left column and bottom relative to the first ordinary row. A dig has bottom −1. Hold is occupied and consumes no extra source on a swap.

The next two previews p,q appear after locks one and two. In a uniform 7-bag the trailing J,O at this position exclude those letters. The ordered pair is uniform over 20 possibilities from I,L,S,T,Z without replacement. The holes after 7 are a,Y. Assume the [rounded kernel](../wp_jstris_rules/REPORT.md) independent of pieces, with w(0) = w(9) = 1 and w = 2 elsewhere. Exclude 7 for a and a for Y. Each of the 1,620 outcomes has probability

    w(a) w(Y) / [20 × 16 × (18 − w(a))].

Multiply by 43,520 to obtain integer weights, either 8 w(Y) or 17 w(Y). No other unknown source can be played before lock nine. No hole below Y can affect a placement until after five digs. Adjacent holes differ, so a connected tetromino can only enter the top garbage row. Further public draws after the required information is visible cannot increase an attainable maximum. The experiment concerns an ideal conditional law, with no seed inference.

### One exchange

Place O at 5–6 and an inverted T with foot at 8, in either order. After two locks there is one ordinary row with mask 100 and one dig. Both give Hold I, Current L and Next S J O p q. A dig takes the exposed garbage count g to max(3,g−1). An ordinary clear preserves g. A move clearing nothing takes it to 9. All queries are far from depletion.

* T then O leaves g = 3. The dig reveals a, the ordinary clear keeps Y hidden.
* O then T leaves g = 8. The first placement reveals both a and Y. The dig also clears an ordinary line.

After the exchange three occupied ordinary cells cannot form a full line with one more piece. At g = 3 the third lock therefore reveals Y either by digging or refilling to nine. Only decision three can benefit from seeing Y earlier if the first two placements are fixed.

For each (a,p,q), every third landing m has a set S(m) of Y columns with a winning continuation. A hidden Y permits the largest weighted single set. A visible Y permits the weighted union. [peek.cpp](peek.cpp) computes both using masks. Search stops on the target dig. With a hidden observation, compare whole child scores and keep a common action. With a public observation, different actions can cover disjoint subsets. This recursion is optimal by induction because the next disclosure is the only remaining split. Randomizing an action cannot exceed the maximum.

All nonempty masks coincide at the two heights, including every landing, for all 180 contexts and deadlines of four, five and six further locks. [twins.csv](data/twins.csv) gives respective hidden/visible numerators of 2,680/2,680, 6,180/6,588 and 26,823/34,668. A short well with Y granted immediately also matches the tall one. This equality is specific to this exchange and objective.

For example, the recorded context has a = 8, p = L, q = T. Vertical I at x = 2 covers 1,3,4,5,6,7,9. Vertical I at x = 5 covers 1,2,3,4,6,7,9. Each scores 13/16. Their union scores 15/16. Y = 0 is impossible and 8 is excluded. With the actual Y = 6 either I succeeds under optimal continuation. Wide played L, which has no successful continuation for that Y and deadline. A locally optimal first placement need not be converted into local success.

### Optimal first move

[All 43 first landings](data/first.csv) use actual disclosure. Six have positive values. The two best are O at 5 with 34,770 and T at 7 with 26,891, out of 43,520. The other two dig scores are 17,243 and 362.

* [early.cpp](early.cpp) enumerates the three immediate T digs. Each leaves a blocker in column 1, so the second lock cannot dig. For each (a,p) and second landing, take the continuation value for each q. If the second placement clears an ordinary line, g stays at three and Y remains hidden at lock three. Otherwise Y becomes public. [early.py](early.py) sums over the four q choices **before** maximizing over the second landing.
* [late.cpp](late.cpp) considers all 40 non-digs. No ordinary row can clear on lock one, so a,Y,p are available at the second decision. For each candidate second landing, collect all successful q values once q becomes public. Choose the landing covering most q values, then [average](late.py) over the earlier reveals.
* [timing.cpp](timing.cpp) and [disclosure.py](disclosure.py) independently recompute those four leading or digging roots with a variable disclosure time for Y. Withhold all observations from Y downward until that time, so later holes cannot leak a clue. Before lock two, maximize over one second move per (a,p,Y), still summing over q first. Before lock three or four, choose per (a,p) and respectively allow or forbid a Y split on lock three. [The table](data/timing2.csv) also reconstructs the actual rule. Forced disclosures are offline controls.

### What should a generator see?

[candidates.py](candidates.py) separates proposing actions from selecting one. Consider the fixed O,T exchange and eight-lock deadline. Pick any subset of the four observations a,p,q,Y. In each resulting class a generator proposes up to m landings for lock three. A selector sees the full legal observation and can choose among those proposals. Future actions use the full observation as well. Optimize the weighted union over every subset of up to m positive landings within the class. This gives an exact capacity limit for that generator input, even allowing an ideal selector. If m = 1 the selector has no choice. Empty menus denote no positive route, and any legal fallback has the same score there.

| Generator observes | One proposal | Two | Three |
|---|---:|---:|---:|
| None of the four | 21,281 | 27,833 | 32,201 |
| p,q | 21,281 | 28,320 | 32,469 |
| a | 25,696 | 33,157 | 34,498 |
| a,p,q | 26,823 | 34,181 | 34,668 |
| a,Y | **34,090** | **34,668** | 34,668 |
| a,p,q,Y | 34,668 | 34,668 | 34,668 |

[All 16 subsets](data/shortlists.csv) · [Optimal menus by hole pair](data/by_holes.csv). For 5 of the 81 pairs there is no winning word. For 69, one placement covers every winnable word. For 7, two are necessary and sufficient. For example at (3,1) the best single placement covers 14 of the 20 words. The pair covers all 18 winnable words. This uses the two holes only to generate the shortlist at this one decision. The selector can still need the previews, and subsequent play can depend on them. The table was fitted on the entire conditional problem.

A different compression question limits just the signal about Y at lock three. [messages.py](messages.py) allows a custom partition per (a,p,q). An m-symbol signal can select at most m actions, and a union of m sets is attainable by assigning each covered Y to any winning action. Two symbols recover 7,358/7,845 of the gain over one. Three suffice everywhere and are necessary in 19 contexts.

For a fixed partition of columns shared across contexts, define W(B) as the sum over contexts of the best mass covered by one action restricted to block B. Optimize the sum of W over a partition by trying every block containing the smallest remaining column and recursing on its complement. This visits every partition. [coding.json](data/coding.json) lists the optimum at every budget up to lossless coding. Testing one block with all other columns singleton gives the maximal lossless blocks 12, 03, 04, 5, 68, 789. No block can merge any two of 1,3,4,5,6,7. Six are necessary and 04,12,3,5,68,79 suffice. These are bounds on representation, with no computation cost assumed.

## How the example was selected

The archived names dev and blind refer to the [delay](../delay/blind) and [deadline_cost](../deadline_cost/blind) panels. Both are old development data here. We used both arms in the earlier deadline ledgers and Wide alone for the broad census. These counts describe overlapping events, with no independent-start inference.

[Rejoining](search.py) asks an offline existence question on a realized pair of streams. Can an alternative meet the original dig deadline and reach the actual state at the same later lock? A strict match requires identical ordinary rows, digs, g and Hold. Since Hold stays occupied, equal lock counts give identical source positions, Current and Next. Equal dig counts and g give the same exposed holes and stream offset. The suffix of inputs can then be reused in the simulator. This does not require history-dependent players to choose it. A loose match ignores g and cannot justify that reuse. Neither query is a player.

* [Cases](cases.py) start at a lock j from 5 to 10 that reduced the earlier public seven-in-ten value from one to zero. All required future sources were then public. Require the residual n digs by r = 11−j locks. At each horizon r+1 through 10 **from that decision** try to match the original endpoint. Of 48 events, 47 actual paths eventually reached n, but 5 admitted a strict rejoin in time. Among the 17 picked-arm events in the second panel, those counts were 17 and 2. See [strict](data/r1.csv) and [loose](data/r2.csv) queries.
* [Windows](windows.py) start after at least six locks with occupied Hold and at least 20 garbage lines remaining. Of 8,614 Wide non-digs in 128 games, 4,105 allowed an immediate dig. Try an immediate dig and match at horizons 2–6. Wide dug at least once by six in 4,098 windows. A [strict rejoin](data/all.csv.gz) worked in 694 windows and a [loose match](data/free.csv.gz) in 832. Neither failure implies permanent divergence.
* Among 2,616 windows where Wide dug on lock two, [744](data/pair.csv) matched the ordinary state, hand and progress after swapping the order. Of those, 57 matched g, 555 revealed more rows by digging first and 132 revealed more by digging second. For equality at two locks the dig-first route must clear an ordinary line on its second lock, since otherwise it ends at nine and the other route at most eight. In addition the start must have g = 9 or the original preparation must clear a line. These are necessary refill conditions only.
* [Screen](peek.py) the 38 pairs with three to five rows after digging first and eight after digging second. Keep the six actual public sources after the pair. Try to reach the first hole hidden on the shorter side with each possible deadline through six further locks, integrating over that hole. Of [48 combinations](data/peek.csv), seven had positive tall value and only one had a strict gap. We chose that board and then integrated over **all** p,q,a,Y from the original public root. The selection bias remains.

### Finite search and checks

[join.cpp](join.cpp) carries ordinary rows, Hold, time, dig count and g. With L locks left, ordinary area A, target area B and D remaining digs, ordinary lines cleared must equal (A + 4L − D − B)/10. This counts the one cell spent per dig. The refill test permits any number of ordinary clears from zero through four per preparation and through three per dig, with the stated g transitions, deadlines and remaining clear allowance. This relaxation can only rule out impossible schedules.

For row embedding, scan old rows bottom up. If k old rows have already been deleted, old row i must be deleted or be a subset of target row i−k. Old cells cannot split across rows. Each contiguous run of missing cells of length b requires at least ceil(b/4) placements because each tetromino contributes a single contiguous slice to that row. Apply this separately to deletion and survival. A column can lose at most one ordinary cell per ordinary clear. The implementation also credits future garbage holes in that column as extra slack. The next required dig cannot occur until all consecutive ordinary rows blocking it from the bottom are cleared. Test their slice and area deficits against available preparations, and force completion of the bottom blocker if only one remains. Stored outcomes contain no node-limit or unresolved upper-only cases. Limits per pass were 50 million nodes for ledger queries, one million for windows and 100,000 for the two-lock check. A strict witness must extend by the next actual lock. This monotonicity check caught a prototype error described in the [plan](PLAN.md).

The [motion bounds](../stop_search/motion.h) use full ordinary rows, occupied Hold, visible locks within 20 rows and the common SRS rules including 180° turns. Level 2 requires spawn and a constructive route with taps, rotations, full soft drops and HD within 40 inputs per lock. Level 1 also allows arbitrary unit gravity and grants obstructed spawns. The first-action and disclosure tables agree across levels. [Root audit](rejoin_audit.py) checks contingent masks, shared inputs before disclosure and [successful traces](data/root_keys.gz). [Replays](replays.py) check cells, lines, Hold and refills through the [JS path builder](../attainable/motion.mjs) and [Python checker](../attainable/second.py). Identical one-lock physics queries are cached. Inert tail padding never replaces a required hole or played source.

| Replay group | Paths | Locks | Distinct one-lock checks |
|---|---:|---:|---:|
| [Endpoint certificates](data/endpoint_keys.gz) | 7,018 | 28,571 | 6,531 |
| Both fixed prefixes | 3,240 | 6,480 | 92 |
| [Third-action menus](data/menu_keys.gz) | 15,822 | 91,500 | 12,972 |
| Root and timing certificates | 24,366 | 194,928 | 14,772 |

A separate [scalar enumerator](art.cpp) uses hand-drawn pieces and no height limit. Granting every grounded placement [changes 21 of 540 score pairs](data/ground.gz). The [sky relaxation](sky.h) grants every valid pose with bottom at least min(ordinary height,8). Every legal spawn starts at least eight rows above the garbage. A rotation changes bottom by at most two kick rows plus three rows of orientation offset. Therefore testing the first five heights at the boundary covers every possible last crossing into the lower region. From there use arbitrary gravity, horizontal steps and first-valid kicks. This still allows every actual route. It [matches](data/sky.gz) all 2,873 nonempty menu masks at each height. [paircheck.cpp](paircheck.cpp) likewise matches attainable g sets for all 2,616 exchanges. These are cross-checks by the author with shared rule assumptions. They do not test real-time lock deadlines or establish that this objective helps a 100L run.
