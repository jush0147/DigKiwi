#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/target/ref/research"
(
  cd double_return
  bash cells.sh
  python3 witness.py solve >target/certs
  target/release/replay <target/certs >target/replay 2>target/choices
  cmp target/choices choices.txt
  cmp target/replay <(xz -dc replay.xz)
  python3 witness.py verify >target/examples
  cmp examples.txt target/examples
)
(
  cd sharp_bound
  bash build.sh
  python3 origins.py >target/origin
  cmp origin.json target/origin
  python3 upper.py >target/upper
  cmp upper.txt target/upper
  cmp six.jsonl target/six
  python3 certify.py >target/cert
  cmp <(sed -E "s/'nodes': [0-9]+/'nodes': _/g" cert.txt) <(sed -E "s/'nodes': [0-9]+/'nodes': _/g" target/cert)
  cmp target/routes <(xz -dc routes.xz)
  target/release/sharp-bound <target/routes >target/full
  cmp replay.txt target/full
  python3 signals.py >target/signals
  cmp signals.txt target/signals
)
