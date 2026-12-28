#!/usr/bin/env bash
# Optional longer runs after check.sh. Progress and failure penalties are diagnostics.
set -euo pipefail
cd "$(dirname "$0")"
for spec in '16 2 4 2500 9' '16 0 2 3500 8' '16 11 4 2500 8' '12 41 2 2500 12' '12 41 2 2200 11'; do
    read -r q seed retries epochs requested <<<"$spec"
    status=0
    tag="trial-$q-$seed-$requested"
    target/design "$q" "$seed" "$retries" "$epochs" "$requested" <target/faces \
        >"target/$tag" 2>"target/$tag.log" || status=$?
    if [[ $status == 0 ]]; then
        read -r step tables <"target/$tag"
        echo "$spec success $step $tables"
    elif [[ $status == 1 ]] && grep -q '^not found, penalty' "target/$tag.log"; then
        echo "$spec $(tail -1 "target/$tag.log")"
    else
        exit 2
    fi
done
