#!/bin/bash
# After fetch.sh: every table of the audit, about two minutes.
cd "$(dirname "$0")"; mkdir -p out; for f in pool rare head slips hours dp line onelock; do python3 -I $f.py > out/$f.txt & done; wait
