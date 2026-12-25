# judge every finished game that has no luck yet
cd "$(dirname "$0")"; mkdir -p luck
ls out | grep -v tmp | while read s; do [ -s luck/$s ] || echo $s; done | xargs -r -P4 -I{} sh -c './relive n/small.bin+n/judge.bin < out/{} > luck/{}.tmp && mv luck/{}.tmp luck/{}'
