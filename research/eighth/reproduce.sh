#!/usr/bin/env bash
set -euo pipefail
Z=research/eighth
W=${1:?provide a fresh working directory}
mkdir -p "$W/evidence"
bash "$Z/build.sh" "$W"
python3 "$Z/hold_count.py" > "$W/evidence/hold.json"
python3 "$Z/input_data.py" > "$W/input"
"$W/exits" < "$W/input" | sed -E '/^@ /s/[0-9]+$/0/' > "$W/public"
"$W/exits" forward < "$W/input" | sed -E '/^@ /s/[0-9]+$/0/' > "$W/check"
cmp "$W/public" "$W/check"
python3 "$Z/policy.py" input "$W/public" > "$W/pairs"
"$W/masks" < "$W/pairs" > "$W/matrix"
"$W/masks" forward < "$W/pairs" > "$W/matrix2" &
audit=$!
src=$Z/results
if [[ ${2:-} == --generate ]]; then
    src=$W/evidence
    bash research/option_value/build_follow.sh "$W"
    bash "$Z/build_press.sh" "$W"
fi
wait "$audit"
python3 "$Z/verify.py" "$W" "$src" "$W/evidence" "${2:-}"
python3 "$Z/certify.py" "$W" "$W/evidence"
python3 "$Z/press.py" "$W" "$src" "$W/evidence" "${2:-}"
python3 "$Z/curve.py" "$W/evidence"
if [[ -f "$Z/results/summary.json" ]]; then
    for p in outcomes.csv rescue.csv summary.json hold.json press.csv press.json curve.svg; do
        cmp "$Z/results/$p" "$W/evidence/$p"
    done
    for p in public.gz matrix.gz proofs.json.gz pairs.json.gz; do
        cmp <(gzip -cd "$Z/results/$p") <(gzip -cd "$W/evidence/$p")
    done
    if [[ ${2:-} == --generate ]]; then
        for p in "$Z"/results/{clean,cover,press}/*.json.gz; do
            cmp <(gzip -cd "$p") <(gzip -cd "$W/evidence/${p#"$Z/results/"}")
        done
    fi
fi
