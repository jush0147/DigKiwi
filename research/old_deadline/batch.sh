#!/bin/bash
set -euo pipefail
mkdir -p "target/$1-parts"
split -n l/4 -d "target/$1" "target/$1-parts/in"
bin=${3:-old-deadline}
printf "%s\n" "target/$1-parts"/in?? | xargs -P4 -I{} bash -c '"target/release/$2" lazy <"$1" >"$1.out"' _ {} "$bin"
cat "target/$1-parts"/in??.out >"target/$2"
