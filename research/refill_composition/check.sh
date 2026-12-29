#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
python3 -c 'import sys;sys.exit(not __debug__)'
mkdir -p target
check_xz() {
    xz -dc "evidence/$1.xz" | cmp - "target/$1"
}
mode=${1:-normal}
case "$mode" in
    saved) xz -dc evidence/data.xz >target/data ;;
    normal|deep)
        cargo build --release --locked
        args=()
        if [[ $mode == deep ]]; then args=(audit); fi
        xz -dc ../exit_requests/evidence/six.xz |
            target/release/refill-composition "${args[@]}" >target/data
        check_xz data
        python3 native_check.py >target/native_result
        cmp target/native_result evidence/native_result
        python3 keys.py >target/replay
        cmp target/replay evidence/replay
        check_xz keys ;;
    *) exit 2 ;;
esac
python3 cover.py >target/summary
python3 direct.py >target/direct
python3 frontier.py >target/frontier
python3 sharp.py >target/sharp
for f in summary direct frontier sharp requirements.json suite.json small{0..3} pairs; do
    cmp "target/$f" "evidence/$f"
done
for k in {0..6}; do check_xz "cert$k"; done
python3 - <<'PY'
from check_table import missing
from worlds import prev
all_ids=set(range(482))
assert not missing(all_ids) and missing(prev)
assert missing(all_ids-{419})==[[419]]
assert not missing(all_ids-{344,345}) and missing(all_ids-{344,345,346})==[[344,345,346]]
PY
echo "All $mode checks passed."
