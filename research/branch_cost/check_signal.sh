#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
# After bash check.sh
export PYTHONHASHSEED=105
python3 preview_menu.py >target/signallog
cmp target/signallog evidence/signallog
xz -dc evidence/signals.xz | cmp - target/signals
sed -n '1106p' target/roots | target/release/old-deadline native 2 quiet 6 1 '' >target/all_six
python3 six.py >target/sixlog
cmp target/sixlog evidence/sixlog
xz -dc evidence/six.xz | cmp - target/all_six
echo 'Cross-preview checks matched.'
