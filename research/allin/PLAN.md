# The parts together, Opus

Three changes to V2 Wide 48 Net passed their whole games one at a time:

| Part | Whole games alone | Tested as |
|---|---:|---|
| Evenly spread futures (`--even`, [#400](https://github.com/jush0147/DigKiwi/issues/400)) | -0.193 [-0.288, -0.097] | 12 futures, no net, 16,800 pairs; with 48 and the net -0.056 [-0.187, +0.074], 7,000 pairs |
| Fill up first (`--fill`, [#410](https://github.com/jush0147/DigKiwi/issues/410)) | -0.114 [-0.149, -0.078] | 12 futures, no net, even, 50,400 pairs |
| Cheap trials (`--steady`, [#411](https://github.com/jush0147/DigKiwi/issues/411)) | -0.466 [-0.586, -0.343] | 48 futures and the net, 5,408 pairs |

They have never been played together. All three speak about the same choices between nearly equal locks, so the sum (0.64 to 0.77) may not be had, and one could spoil another. What would be installed is this branch, so this branch is what is tested: `digkiwi-play` of `research/opus/all-in`, no part of it written for the test only.

How they meet: the bonus of `--fill` goes into the list of first locks that the trials start from, so a lock that digs has to make up for it there too. The trials play on without peeking and may overrule it. `--fill` gives the same games as the switch used in the 50,400 pairs, every lock compared on 24 of those seeds. One and four threads give the same game (one seed).

Time on four cloud cores, seeds 101 and 102, four threads: V2 Wide 48 Net 48 ms a lock, longest 79; joined with the 100 ms clock 64, longest 174; without a clock 68, longest 245.
