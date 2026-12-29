# run.sh SEED COUNT NETS     Four walkers, then four pricers; a board both players share is priced once. From this directory, with `price` the built example `tastes`.
set -e
for k in 0 1 2 3; do node walk.mjs $1 $k 4 $2 > w$k.tsv & done; wait
cat w?.tsv | sort -k1,1n -k2,2 > walks.tsv
awk -F'\t' '{key = $1 FS $5 FS $8} $2 == "astra" {seen[key]; print; next} !(key in seen)' walks.tsv > ask.tsv
for k in 0 1 2 3; do awk -v k=$k 'int((NR - 1) / 2) % 4 == k' ask.tsv | ./price $3 16 price > p$k.tsv & done; wait
cat p?.tsv | awk -F'\t' -v OFS='\t' '{print} $2 == "astra" {a[$1] = $0} $2 == "wide" {w[$1]} END {for (i in a) if (!(i in w)) {$0 = a[i]; $2 = "wide"; $6 = 0; print}}' | sort -k1,1n -k2,2 > priced.tsv
