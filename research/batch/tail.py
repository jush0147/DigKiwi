"""Lucky whole games of cheap players (`exit_tail`), and lucky endless games without the learned value. Usage: tail.py COMMIT > jobs.json"""
import json, sys
R = 'R=$PWD/../batch/research/batch/results; gunzip -c $R/nets-self/small.bin.gz > small.bin; cp $R/nn-1024-256-64/net.bin dense.bin; N=small.bin+dense.bin; '
B = 'cargo build --locked --release -p blockfish --features exit-study --example limit --example exit_value --example exit_tail'
def tail(k, a=16000, c=7000, f=4000):
    run = R + ''.join(f'"$BIN/exit_tail" $N {w} {cut} 64 {(k + 1) * 10 ** 6} {n} 4 > "$OUT/{x}.csv"; ' for x, w, cut, n in (('a', '16:0', 180, a), ('c', '64:0', 176, c), ('f', '256:48', 172, f)))
    return dict(name=f'tail-{k}', commit=sys.argv[1], build=B, run=run + 'wc -l "$OUT"/*.csv')
def plain(k):
    run = (R + 'head -c $(stat -c %s small.bin) /dev/zero > zero.bin; "$BIN/exit_value" measure zero.bin 256 48 10000 ' + f'{7000 + k} | tail -1 > "$OUT/rate-p.txt"; '
           f'for t in 1 1.5 2 2.5; do (echo "p $(echo {500 + k} | "$BIN/limit" zero.bin lucky 256:48 $t 256:2:70 60:400)" >> "$OUT/lucky.txt") & done; wait; test $(wc -l < "$OUT/lucky.txt") = 4')
    return dict(name=f'plainlucky-{k}', commit=sys.argv[1], build=B, run=run)
print(json.dumps([tail(k) for k in range(20)] + [plain(k) for k in range(20)], indent=1))
