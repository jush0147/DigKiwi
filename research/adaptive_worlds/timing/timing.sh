cd "$(dirname "$0")"
for s in $(seq 882001 882020); do
 grep -q "^$s," early.csv 2>/dev/null || echo $s | ./early 2 30 192 4 >> early.csv
 grep -q "^$s," usual.csv 2>/dev/null || echo $s | ./early 0 0 0 4 >> usual.csv
done
