# Rebuilding limit_swap (check of #134)

Base commit: f8d502e54eabc9a9d18669d854a8afe7934458ee (origin/research/opus/atlas at the time).
Apply in order: research/bag_order/rules.patch from b3c570da881b6d1f0960c13e4bf7dddb47a26b16 (copy: r.patch), then swap.patch.
swap.patch was rewritten from the session transcript after the worktree was removed. Rebuilt afterwards by the main session: noOSZ.csv, new.csv and w3.csv come out identical, and the identity swap gives the published rows (see ../rebuilt).
It holds three edits: the equal-piece fix in reorder (used only with ORDER=), MIX=, and SWAP=. Only SWAP= affects the four files below.

Build, in blockfish-engine/:

    cargo build --release --offline -j1 --example limit --features exit-study

The binary is target/release/examples/limit, copied to /tmp/claude-0/s/894924487635/scratchpad/verify/work134/limit_swap.

Net: N=/tmp/claude-0/s/894924487635/scratchpad/audit/118/d/small.bin
sha256 591a741a1fc4ca4141d41f8780475e79fc7819e466cf67c01cca67225fb1e6ba
Neither study log names the net; this one was identified because it reproduces published rows.

Seeds: line i is "981000+i 982000+i". s40: i=1..40. s80: i=41..80 (40 games). s10: i=1..10.

    for i in $(seq 1 40); do echo "$((981000+i)) $((982000+i))"; done >s40
    for i in $(seq 41 80); do echo "$((981000+i)) $((982000+i))"; done >s80
    head -10 s40 >s10

Runs (arguments: width, then fan 25):

    SWAP=IJTSZJL,ILTSZJL ./limit_swap $N crossed 600 25 <s40 >noO.csv
    SWAP=IJTTLJL,ILTJTJL ./limit_swap $N crossed 600 25 <s40 >noOSZ.csv
    SWAP=IJTTLJL,ILTJTJL ./limit_swap $N crossed 600 25 <s80 >new.csv
    SWAP=IJTTLJL,ILTJTJL ./limit_swap $N crossed 3000 25 <s10 >w3.csv

They ran under timeout (45, 45, 60, 110 s); all games finished.
Control: SWAP=IOTSZJL,IOTSZJL at 600 25 on games 1-8 gave 163 167 166 170 166 166 165 165, as published.

SWAP letters are indexed by IOTSZJL; first word for bags 0,2,4.., second for bags 1,3,5...
noO: O becomes J, then L. noOSZ: O,S,Z become J,T,L, then L,J,T.
Output: pieces_seed,holes_seed,locks. Compare with real-600.csv (first three) and real-3000.csv (w3).
