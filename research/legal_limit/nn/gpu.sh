#!/usr/bin/env bash
# Trains dense networks on whatever GPU Colab gave us. Meant for gpu.ipynb.
# Usage: gpu.sh DATA OUT PASSES ARCH..   DATA holds part-*.log, and small.bin and dense.bin unless the logs have their .aim
# DATA may instead hold folders of that kind, one for every recording and the network that played it.
# Then 1024,64@third+plain trains on the folders third and plain only, and 1024,64 on all of them.
# PASSES over the boards, such as 28x, make the same networks on every GPU: a faster one is only done
# sooner. (Minutes work too.) none:1024,64 as ARCH trains a network that needs no tables.
# A large GPU trains several networks side by side, because one alone cannot keep it busy.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
data=$(realpath "$1"); out=$2; long=$3; shift 3
mkdir -p "$out"; out=$(realpath "$out")
cd "$here/../../.."
read -r memory name < <(nvidia-smi --query-gpu=memory.total,name --format=csv,noheader,nounits 2> /dev/null | tr -d ',' || true) || true
if [ -z "${memory:-}" ]; then
  [ "${DEVICE:-}" = cpu ] || { echo "這台機器沒有 GPU。請到「執行階段 > 變更執行階段類型」選一種 GPU 再重跑。"; exit 1; }
  memory=0 name="no GPU"
fi
side=1
[ "$memory" -lt 38000 ] || side=3
cores=$(nproc); [ "$side" -le "$cores" ] || side=$cores
side=${SIDE:-$side}
echo "$name，$memory MiB，同時訓練 $side 個網路，每個 $long"
sets=("$data"/*/)
compgen -G "$data/part-*.log" > /dev/null && sets=("$data/")
one() {
  local x=$1 dir logs=() arch=${1#none:} s
  dir=$out/gpu-${x//[:,@+]/-}
  mkdir -p "$dir"
  case $arch in
    *@*) for s in $(tr + ' ' <<< "${arch#*@}"); do logs+=("$data/$s"/part-*.log); done;;
    *) for s in $sets; do logs+=("$s"part-*.log); done;;
  esac
  for s in "${logs[@]}"; do [ -s "$s" ] || { echo "$x 找不到 $s"; return 255; }; done
  BATCH=${BATCH:-32768} RATE=${RATE:-3e-3} python3 "$here/train.py" "$dir/net.bin" "${arch%@*}" "$long" "${logs[@]}" > "$dir/fit.txt" 2>&1 || { echo "$x 失敗"; tail -n 15 "$dir/fit.txt"; return 255; }
  echo "$x 完成"; tail -n 1 "$dir/fit.txt"
}
export -f one; export out here long data
# What a network should say depends on the tables under it, so the two kinds take turns.
for kind in none small; do
  these=()
  for x in "$@"; do case $kind:$x in none:none:* | small:[0-9]*) these+=("$x");; esac; done
  [ ${#these[@]} -gt 0 ] || continue
  for set in "${sets[@]}"; do
    [ -e "${set}dense.bin" ] || continue
    tool=${BIN:-target/release/examples}/exit_value
    if [ ! -x "$tool" ]; then
      command -v rustup > /dev/null || curl -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal --default-toolchain 1.97.0
      export PATH="$HOME/.cargo/bin:$PATH"
      rustup toolchain install 1.97.0 --profile minimal --no-self-update
      cargo +1.97.0 build --locked --release -p blockfish --features exit-study --example exit_value
    fi
    tables=${set}small.bin
    if [ $kind = none ]; then
      tables=${set}zero.bin
      head -c "$(stat -c %s "${set}small.bin")" /dev/zero > "$tables"
    fi
    logs=("$set"part-*.log)
    "$tool" aim "$tables" 0.7 "${logs[@]/#/${set}small.bin+${set}dense.bin=}"
  done
  (for x in "${these[@]}"; do echo "$x"; done) | sets="${sets[*]}" xargs -P "$side" -I{} bash -c 'set -euo pipefail; one "$1"' _ {} &
  job=$!
  # Shows the last line of every network now and then.
  while kill -0 $job 2> /dev/null; do
    for _ in $(seq "${EVERY:-120}"); do kill -0 $job 2> /dev/null || break; sleep 1; done
    for x in "${these[@]}"; do f=$out/gpu-${x//[:,@+]/-}/fit.txt; [ ! -s "$f" ] || echo "$(date +%T) $x: $(tail -n 1 "$f")"; done
  done
  wait $job
done
