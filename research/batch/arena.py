"""Tune short formulas of the arena (#149) by play. Usage: arena.py COMMIT CONSTANTS > jobs.json"""
import json, sys
B = 'cargo build --locked --release -p blockfish --features exit-study --example arena'
NEON = '0.0989,0.3861,0.0926,0.1552,0.0431,0.0419,0.4097,0.4561,0.4546,0.2666'
def job(name, commit, rule, c, locks): return dict(name=name, commit=commit, build=B, run=f'"$BIN/arena" tune {rule} {c} 160 {locks} | tee "$OUT/tune.txt"')
print(json.dumps([job(f'arena-{n}-{l}', c, r, x, l) for l in (4000, 7000) for n, c, r, x in (('opus', sys.argv[1], 'opus_mix', sys.argv[2]), ('neon', 'af0cfc30dba7fd1230f2433e98287a615a941f79', 'neon_short', NEON))], indent=1))
