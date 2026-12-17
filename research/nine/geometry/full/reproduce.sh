# From repository root, with the locked Cargo dependencies already available.
set -eu
d=research/nine/geometry
a=$d/full
bins=$(mktemp -d)
work=$(mktemp -d)
trap 'rm -rf "$bins"' EXIT
mkdir "$work/full"
cp "$a"/*.py "$work/full/"
ln -s "$(realpath "$d/dev")" "$work/dev"
echo "New data in $work/full"
for mode in base cache pilot; do
    python3 "$work/full/meter.py" "$mode" bash "$a/build.sh" "$bins" "$mode"
done
python3 "$work/full/meter.py" edge bash "$a/edge.sh" "$bins" > "$work/full/edge.txt"
python3 "$work/full/meter.py" cache-control bash "$d/build.sh" "$bins" cache
python3 "$work/full/pilot.py" "$bins"
python3 "$work/full/games.py" "$bins"
python3 "$work/full/meter.py" step bash "$a/build.sh" "$bins" step
python3 "$work/full/games.py" "$bins" extra
python3 -B "$work/full/summary.py"
