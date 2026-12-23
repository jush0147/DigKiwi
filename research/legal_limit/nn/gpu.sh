#!/usr/bin/env bash
# Trains dense networks on a GPU, on the third recording. Meant for gpu.ipynb on Colab.
# Usage: gpu.sh DATA OUT MINUTES ARCH..   DATA holds small.bin, dense.bin and part-*.log
# TABLES=none as an ARCH prefix (none:1024,64) trains a network that needs no tables.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
data=$(realpath "$1"); out=$2; minutes=$3; shift 3
mkdir -p "$out"; out=$(realpath "$out")
cd "$here/../../.."
if [ ! -x "${BIN:-target/release/examples}/exit_value" ]; then
  command -v rustup > /dev/null || curl -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal --default-toolchain 1.97.0
  export PATH="$HOME/.cargo/bin:$PATH"
  rustup toolchain install 1.97.0 --profile minimal --no-self-update
  cargo +1.97.0 build --locked --release -p blockfish --features exit-study --example exit_value
fi
tool=${BIN:-target/release/examples}/exit_value
logs=("$data"/part-*.log)
head -c "$(stat -c %s "$data/small.bin")" /dev/zero > "$data/zero.bin"
last=
for x in "$@"; do
  arch=${x#none:}; tables=small; [ "$arch" = "$x" ] || tables=zero
  # What the network should say depends on the tables under it.
  if [ "$tables" != "$last" ]; then
    "$tool" aim "$data/$tables.bin" 0.7 "${logs[@]/#/$data/small.bin+$data/dense.bin=}"
    last=$tables
  fi
  name=gpu-${x//[:,]/-}
  mkdir -p "$out/$name"
  BATCH=${BATCH:-32768} RATE=${RATE:-3e-3} python3 "$here/train.py" "$out/$name/net.bin" "$arch" "$minutes" "${logs[@]}" | tee "$out/$name/fit.txt"
done
