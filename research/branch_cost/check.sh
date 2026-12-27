#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p target
case "${1:-full}" in
    tables|full) ;;
    *) echo 'Usage: bash check.sh [tables|full]' >&2; exit 2 ;;
esac
export PYTHONHASHSEED=404
python3 -c 'if not __debug__: raise RuntimeError("Python assertions required")'
python3 ../old_deadline/roots.py >target/roots 2>target/history.log
python3 survey.py >target/survey
python3 small.py >target/small
python3 realize.py >target/realizelog
python3 compile.py >target/compilelog
python3 branch.py >target/depthlog
python3 menu.py >target/menulog
python3 sparse.py >target/sparselog
for name in small history.log survey realizelog compilelog depthlog menulog sparselog; do
    cmp "target/$name" "evidence/$name"
done
for name in roots modes points trees actions labels depth.csv menus; do
    xz -dc "evidence/$name.xz" | cmp - "target/$name"
done
echo 'All abstract and historical tables matched.'
if [[ "${1:-full}" == full ]];then
    cargo build --release --locked --manifest-path ../old_deadline/Cargo.toml --target-dir target --bin old-deadline
    cargo build --release --locked --bin verify
    python3 gate.py >target/gatelog
    python3 four.py >target/fourlog
    python3 native.py >target/nativelog
    for name in start gatelog fourlog nativelog; do
        cmp "target/$name" "evidence/$name"
    done
    for name in replay four native; do
        xz -dc "evidence/$name.xz" | cmp - "target/$name"
    done
    echo 'All movement and replay checks matched.'
fi
