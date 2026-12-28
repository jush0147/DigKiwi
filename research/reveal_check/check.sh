#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python3 -c 'assert __debug__; import sys; sys.exit(not __debug__)'
cargo build --locked --release
python3 audit.py >target/report
cmp target/raw evidence/raw
cmp target/report evidence/report
cat target/report
