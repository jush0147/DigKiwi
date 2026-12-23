#!/usr/bin/env bash
# Shows from outside how gpu.ipynb is doing, and keeps every network that is finished in case Colab
# goes away. Run it in Colab's terminal while the notebook trains: bash gpu_progress.sh [NETS] [REMOTE]
# Every two minutes it pushes what changed to research/opus/gpu-progress, a branch of its own, so the
# last cell of the notebook still pushes the way it did. It ends when that cell logs out.
set -euo pipefail
nets=${1:-/content/nets}; remote=${2:-https://github.com/jush0147/DigKiwi.git}; branch=research/opus/gpu-progress
login() { [ $# -eq 0 ] || return 0; gh auth token > /dev/null 2>&1; }
g=(git -c credential.helper= -c 'credential.helper=!gh auth git-credential' -c user.name=gpu-progress -c user.email=gpu-progress@users.noreply.github.com)
login ${2:+x} || { echo "GitHub 還沒登入，請先讓筆記本第一格跑完"; exit 1; }
box=$(mktemp -d)
"${g[@]}" init -q "$box" && cd "$box"
"${g[@]}" remote add origin "$remote"
if "${g[@]}" fetch -q --depth 1 origin "$branch" 2> /dev/null; then
  "${g[@]}" checkout -q -b "$branch" FETCH_HEAD
else
  "${g[@]}" checkout -q --orphan "$branch"
fi
while login ${2:+x}; do
  mkdir -p gpu
  [ ! -d "$nets" ] || cp -r "$nets/." gpu/
  { nvidia-smi --query-gpu=name,utilization.gpu,memory.used --format=csv,noheader 2> /dev/null || echo "no GPU"; } | tee gpu/machine.txt
  pgrep -af 'train.py|exit_value|cargo' | cut -c1-200 >> gpu/machine.txt || true
  "${g[@]}" add gpu
  if ! "${g[@]}" diff --cached --quiet; then
    "${g[@]}" commit -qm "Progress of the networks trained on a GPU"
  fi
  if "${g[@]}" push -q origin "$branch"; then echo "$(date +%T) 已上傳"; else echo "$(date +%T) 上傳失敗，兩分鐘後再試"; fi
  sleep "${EVERY:-120}"
done
echo "筆記本已登出 GitHub，結束"
