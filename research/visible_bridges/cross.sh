#!/bin/bash
set -euo pipefail
tag=${1:-old}
paste target/"$tag".jsonl target/"$tag".out | split -d -n r/4 - "target/$tag.check."
printf '%s\n' "target/$tag.check."?? | xargs -P4 -I {} bash -c 'target/release/verify < "$1" > "$1.txt"' _ {}
cat "target/$tag.check."??.txt
