cd "$(dirname "$0")"
head -1500 seeds.txt | xargs -P4 -I{} sh -c '[ -s out/{} ] || { echo {} | MOVES=1 ./early 2 30 192 1 > out/{}.tmp && mv out/{}.tmp out/{}; }'
