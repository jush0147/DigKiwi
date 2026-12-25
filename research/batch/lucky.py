"""How fast the odds of lucky games fall for several endless players (`limit NET lucky`). Usage: lucky.py COMMIT COPIES > jobs.json"""
import json, sys
R = 'R=$PWD/../batch/research/batch/results; gunzip -c $R/nets-self/small.bin.gz > small.bin; cp $R/nn-1024-256-64/net.bin dense.bin; N=small.bin+dense.bin; T0=$(date +%s); '
WHO = dict(f=('256:48', '$N'), g=('256:48', 'small.bin'), e=('64:32', '$N'), d=('256:0', '$N'), c=('64:0', '$N'), a=('16:0', '$N'))
def job(k):
    run = R + f'"$BIN/exit_value" measure small.bin 256 48 10000 {7000 + k} | tail -1 > "$OUT/rate-g.txt"; '
    # The slow players first, so that the four threads end together.
    run += '(' + ' '.join(f'echo "{a} {w} {t} {n}";' for a, (w, n) in WHO.items() for t in (1, 1.5, 2, 2.5)) + ') > todo; '
    run += f'''one() {{ local x; x=$(echo {500 + k} | timeout $(( T0 + 9600 - $(date +%s) )) "$BIN/limit" $4 lucky $2 $3 {sys.argv[2]}:2:70 60:400) && echo "$1 $x" >> "$OUT/lucky.txt"; echo "$1 $3 $(( $(date +%s) - T0 ))" >> "$OUT/clock.txt"; }}; export -f one; export BIN OUT N T0; xargs -a todo -P 4 -L 1 bash -c 'one "$@"' _; wc -l "$OUT/lucky.txt"'''
    return dict(name=f'lucky-{k}', commit=sys.argv[1], build='cargo build --locked --release -p blockfish --features exit-study --example limit --example exit_value', run=run)
print(json.dumps([job(k) for k in range(20)], indent=1))
