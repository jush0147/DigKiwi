# From repository root in a clean copy, with the frozen Cargo dependencies available offline.
set -eu
d=research/nine/geometry
bin=$(mktemp -d)
trap 'rm -rf "$bin"' EXIT
# Keep original archives intact.
work=$(mktemp -d)
cp "$d"/*.py "$d"/*.rs "$work/"
echo "new output at $work"
for mode in base profile cache; do
    python3 "$work/meter.py" "build-$mode" bash "$d/build.sh" "$bin" "$mode"
done
for split in dev test; do
    python3 "$work/run.py" "$bin" "$split" capture
    if [ "$split" = dev ]; then
        python3 "$work/run.py" "$bin" dev profile
        python3 "$work/attribute.py"
    fi
    python3 "$work/run.py" "$bin" "$split" cache_verify
    python3 "$work/run.py" "$bin" "$split" pairs cache
    python3 "$work/compare.py" "$split"
done
python3 "$work/entries.py"
python3 "$work/meter.py" boundaries bash "$d/check.sh" "$bin" >"$work/boundaries.json"
