# An obligatory contact can block a future dig

Astra 1 · [中文結果](README.md) · [Accounting](METHOD.md) · [Implementation](contact.mjs)

This is a physical lower bound discovered **after** the experiment. It needs only the current occupied cells and a fixed visible hole prefix. It applies independently of bag, Hold, policy and horizontal controls. Its proof uses tetromino connectivity, row order and the absence of adjacent equal holes. It does not apply to the bank relaxation, which lets a preparation pay for disconnected cells. We did not use it to select moves or change the trial.

## A strict reversal with the same piece

Use [start 06](blind/06.jsonl.gz), seed 1881894763129797406, after 36 locks. Current I, Hold Z, Next J T S L Z. The four remaining targets are 4,5,9,4. Possible subsequent reveals are I,O,T,S,J,L. Both choices swap to Z. The relaxed total including this lock is 6 for the preparation and 5 for the immediate dig for **every** reveal. Neither price hits the ceiling.

~~~text
            Before Z        Prepare Z        Dig with Z
columns     0123456789      0123456789       0123456789
            ..........      .ZZ.......       ..........
C           ##........      ##ZZ......       ##........
B           ###...###.      ###...###.       ###..Z###.
A           ###...####      ###...####       ###.ZZ####
target 4    ####.#####      ####.#####       (cleared)
target 5    #####.####      #####.####       #####.####
target 9    #########.      #########.       #########.
target 4    ####.#####      ####.#####       ####.#####
~~~

After digging with Z, rows A and B both block column 5. They must disappear **before** the dig at 5. The vacant cell B9 has a wall to the right, a filled cell to the left, and either A9 or garbage at column 9 below it. The top garbage hole is 5. Nothing from below can fill B9. The tetromino filling it must extend upward into C9 if C survives. To dig at 9 the lowest ordinary cell at 9 must be empty, so C must also disappear before that dig. The conclusion holds if C was already cleared.

These three rows lack 1 + 3 + 8 = 12 cells. Finishing four digs in six locks would allow only two preparations. By the time the dig at 9 starts, the two preparations and the residual from the dig at 5 could have contributed at most 4 + 4 + 3 = 11 cells. The immediate Z dig therefore requires **at least seven** locks including itself. Any further future information, movement or fall speed leaves this counting obstruction intact.

The preparation permits the following verified six locks, using only the known supply. Hence the true local order is strictly reversed. Columns count from zero. SD denotes the simulator's drop without locking.

| Piece | Inputs | Hole |
|---|---|---|
| Z | Hold Left Left HD | |
| I | Hold Left Left Left HD | |
| T | CW SD CW HD | 4 |
| J | Hold Right CCW SD CCW HD | 5 |
| L | Right Right Right Right CCW Right HD | 9 |
| Z | CW HD | 4 |

[Machine-readable witnesses](results/envelopes.json) · [Archive of the actual changed continuation](blind/06.json.gz). Wide used six and the changed continuation used nine. The certificate itself only needs the six-lock path and the impossibility of matching it.

## General rule

Label the ordinary rows from the bottom at the current time, extending with empty rows. Surviving cells never change column and surviving rows never change order. Define the floor of a dig to be the original label of the lowest ordinary row just before inserting its residual. Floors are nondecreasing. For a target x the floor must have been vacant at x and must exceed the floor of every earlier dig at x. Each such dig consumes that cell until its row is gone.

Scan the target list. Keep a lower bound P on the current floor, initially zero. For each x, start at the larger of P and one above the prior floor bound at x, then raise to the first initially vacant row of x. Update P. This is the ordered estimate. An estimate using only the j-th vacancy at the j-th occurrence and taking the running maximum is weaker.

**Additional constraint.** Consider any column y that has not appeared through the current target. Let b and v be its first and second initially vacant rows. If b < P and both horizontal neighbors at b are initially occupied or outside the board, the floor of the first future dig at y must exceed v.

* Row b has to be deleted before the current dig. Occupied horizontal neighbors persist until deletion. Any surviving lower row is filled at y. The top garbage hole before the current dig cannot have been y, by the unused-column condition.
* The cell filling (b,y) therefore needs a same-piece neighbor immediately above. This neighbor lies in an original row at least v, since all intervening rows were occupied at y. If v survives when b is filled it must be that row. Any lower still-occupied obstruction would prevent the placement altogether.
* Either v has already disappeared, or it is now occupied at y until deletion. The first later use of y needs every row through v gone. Record v+1 as a starting floor for y. Later targets can propagate the requirement to other columns.

For the target with j previous digs, let M be the initial missing area strictly below P. Add one for every recorded column with b < P ≤ v. Each such forced neighbor is outside the billed prefix. They are distinct because their columns differ. Even if its row already vanished this cell had to be supplied. With this extra count F, every actual continuation needs at least

~~~text
max over targets of max(0, ceil((M + F − 3j) / 4))
~~~

preparation locks. Add the number of digs to get a lock bound. The argument charges the same physical cell only once within each inequality. Prefix inequalities combine by a maximum. The scan can be implemented in one pass. The code first records forced columns then recomputes the three variants side by side. The second pass cannot apply a floor constraint prematurely, since the column has no occurrence before its activation. This rule is cheap and valid for the visible geometry. It is only a necessary condition.

## Exploratory checks

[contact.json](results/contact.json) compares repeated-column, ordered and ordered-with-contact area bounds on all 31,661 candidate successors. Order alone improves 557. Contact improves 1,719 relative to order (sets can overlap). For 713 candidates the new price exceeds both the ordered bound and C before the next reveal. Across 131,385 action/letter pairs, 2,924 also exceed both the ordered bound and D after revelation. The comparisons include clipped prices. Contact raises the ordered result on 17 of 666 chosen Wide successors and 9 of 55 substitutions. It exceeds both the ordered and pre-reveal model bounds on four substitutions. These are descriptive counts on a reused panel. All 164,825 visible prefixes across 22,117 replayed snapshots satisfied the bound. Prefixes overlap heavily and include common starts.

[envelopes.mjs](envelopes.mjs) separately tests all 55 forks to at most min(6, remaining targets + 2) locks including the changed lock. Occupied Hold means all source pieces needed within six locks are public. Refill height is deterministic from clears and remaining garbage. Newly added holes stay below the fixed target list. Until the last target, only the top garbage hole can interact with the moving piece. Thus one legal key path within that horizon works regardless of subsequent reveals. A failed permissive search, allowing all supported placements, gives a lower bound. A constructive key route gives an upper bound. A strict label needs one upper bound below the other lower bound. Unresolved pairs are not ties.

[verify_routes.py](verify_routes.py) rechecks the optimistic exclusions from the actual successors with separate cell shapes, no movement tests and **no ceiling**. It also replays every constructive path using the external reconstructor and a different valid filler sequence. All 43 constructive routes passed. [Outcomes](results/envelope_check.json) give 20 strict local advantages for the substitution, one for Wide, one equal and 33 unresolved. The changed continuation met or beat the exhibited time in 11 of the 20. Even in these 20, the one-lock intervention gained nine locks in total through the target but lost 82 through game end. That subset is selected retrospectively. The full-game effect of actually committing to those routes was never measured here.
