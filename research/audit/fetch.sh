#!/bin/bash
# Takes the raw files of the studies under audit out of their fixed commits into data/ (not stored again here). Needs all branches: git fetch origin '+refs/heads/*:refs/remotes/origin/*'
set -e; cd "$(dirname "$0")"; mkdir -p data/slow data/head; R=$(git rev-parse --show-toplevel)
one() { git -C "$R" show "$1:$2" > "$3"; }
all() { for f in $(git -C "$R" ls-tree -r --name-only "$1" -- research | grep -E "$2"); do git -C "$R" show "$1:$f"; done > "$3"; }
S=0ecdb7638b0d911704d1a78721aec31a5856f134; for f in three.csv.gz games.csv.gz installed.jsonl.gz; do one $S research/select_check/$f data/$f; done      # #284
all 07e404e2 'giveup-[0-9]+/games.csv' data/giveup.csv                                  # the restart study before #330, an older build of the same player
all 8399ef2 'results/slow[0-9]*-[0-9]+/games-' data/slow/all.csv                        # #212, the slow player in whole games
all 45159fc 'results/headroom-[0-9]+/headroom.csv' data/head/main.csv                   # #212, the room in one lock
all 0e40d25 'slipsfixed-[0-9]+/f.csv' data/slips.csv                                    # #135, the repeat
all dab2dc1 'tail-price-[0-9]+/tail.csv' data/tail156.csv                               # #285
one c806ee5 research/headroom/near/tail.csv.gz data/near.csv.gz                         # #285, 165 pieces
one 5ebffe4 research/headroom/soft/tail.csv.gz data/soft.csv.gz                         # #281
all dd7f8d4a 'results/leave-split-[0-9]+/tail.csv' data/leave-split.csv                 # #330 B
all 7b9cacec 'results/leave-console-165-[0-9]+/tail.csv' data/leave-console-165.csv     # #330 C
all 8c11dc57 'results/whole-[0-9]+/tail.csv' data/whole.csv                             # #353
