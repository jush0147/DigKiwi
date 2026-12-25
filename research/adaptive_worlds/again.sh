cd "$(dirname "$0")"
seq 880301 880500 | xargs -P4 -I{} sh -c '[ -s new/{}.gz ] || { echo {} | ./worlds 40 6 2>> new.txt | gzip > new/{}.tmp && mv new/{}.tmp new/{}.gz; }'
