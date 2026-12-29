#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
python3 -c 'import sys; sys.exit(not __debug__)'
mkdir -p target
mode=${1:-saved}
case "$mode" in
    saved)
        xz -dc evidence/handoff.xz >target/handoff
        python3 handoff.py saved >target/handoff-summary
        # The last line records native replay counts, not part of saved mode.
        sed '$d' evidence/handoff-out | cmp - target/handoff-summary
        ;;
    replay|audit)
        cargo build --release --locked
        python3 handoff.py generate
        xz -dc evidence/handoff.xz | cmp - target/handoff
        if [[ "$mode" == audit ]]; then
            target/release/handoff audit <target/handoff-in >target/handoff-test
            cmp target/handoff-test target/handoff
        fi
        python3 handoff.py check >target/handoff-summary
        cmp evidence/handoff-out target/handoff-summary
        ;;
    *) exit 2;;
esac
head -2 target/handoff-summary
