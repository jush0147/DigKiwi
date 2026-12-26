#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
python3 cells.py >target/cells
cmp target/cells cells.txt
cmp target/cellkeys <(xz -dc cells.xz)
