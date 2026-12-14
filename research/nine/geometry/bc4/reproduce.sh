# Run from repo root in the original Rust 1.75 Linux environment.
set -eu
d=research/nine/geometry
a=$d/bc4
bins=$(mktemp -d)
results=$(mktemp -d)
trap 'rm -rf "$bins"' EXIT
echo "Output directory: $results"
cp "$a"/*.py "$results"
grep ' models/' "$a/hashes.txt" | sha256sum -c -
for arm in base cache; do
    python3 "$results/meter.py" "build-$arm" bash "$d/full/build.sh" "$bins" "$arm"
done
python3 "$results/meter.py" build-audit bash "$a/probe.sh" "$bins" audit
python3 "$results/games.py" "$bins"
python3 "$results/analyze.py" run "$bins"
python3 -B "$results/paired.py" "$bins"
