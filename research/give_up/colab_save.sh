#!/usr/bin/env bash
# colab_save.sh OUT REPO [once]   Every two minutes, commit the finished parts in OUT to research/opus/give-up-colab.
set -uo pipefail
OUT=$1; cd "$2"; D=research/give_up/colab; mkdir -p $D
save() {
    cp "$OUT"/part-*.csv $D/ 2> /dev/null
    git add $D
    if [ -n "$(git status --porcelain $D)" ]; then
        echo "$(date -u '+%F %H:%M') UTC, $(nproc) cores, $(ls $D | grep -c '^part-.*csv$') of 300 parts" | tee $D/progress.txt
        git add $D && git commit -qm "Test games played on Colab"
    fi
    git push -q origin HEAD:refs/heads/research/opus/give-up-colab
}
save; [ "${3:-}" = once ] && exit
while sleep 120; do save; done
