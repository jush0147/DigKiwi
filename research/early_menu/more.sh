#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/target/ref/research/second_hole"
cmp target/earlylog early.txt
cmp target/early <(xz -dc early.xz)
python3 witness.py >target/examples
cmp examples.txt target/examples
cmp target/replay <(xz -dc replay.xz)
python3 envelope.py >target/envelope
cmp envelope.txt target/envelope
cmp target/replay <(xz -dc envelope.xz)
python3 near.py generate >target/near
python3 near.py two >target/two
bash batch.sh target/near lazy >target/nres
python3 near.py evaluate >target/near.txt
cmp near.txt target/near.txt
bash batch.sh target/two lazy >target/twores
python3 near.py evaluate two twores >target/two.txt
cmp target/two.txt ../../../../corrected/two.txt
