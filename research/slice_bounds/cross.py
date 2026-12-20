"""All 432,000 short inputs, with a four-lock budget. Compare both ways."""
import itertools
import os
from pathlib import Path
import subprocess
import sys
from aba import KINDS, openings, classify

out = Path(sys.argv[1])
solver = os.getenv('SOLVER','target/solver')
pairs = [(a,b) for a in range(10) for b in range(10) if a!=b]
bags = [''.join(bag) for bag in itertools.permutations(KINDS) if ''.join(bag[:2]) not in ('SZ','ZS')]
legal = set()
with (out/'aba_moves.txt').open() as f:
    for line in f:
        bag,word,moves = line.split()
        assert (bag,word) not in legal
        legal.add((bag,word))

for threshold,mode in enumerate(('area','pair'),1):
    accepted = 0
    for start in range(0,len(bags),100):
        lines = []
        wanted = []
        for bag in bags[start:start+100]:
            attainable = set()
            for order in openings(bag):
                for (a,b),(grade,_) in classify(order).items():
                    if grade>=threshold:
                        attainable.add((a,b))
                    if grade==3:
                        assert (bag,f'{a}{b}{a}') in legal
            for a,b in pairs:
                lines.append(f'{bag} {bag[:5]} {a}{b}{a}\n')
                wanted.append(4 if (a,b) in attainable else 400)
        rows = subprocess.check_output([solver,out/'routes.txt',mode],
                                      text=True,input=''.join(lines)).splitlines()
        actual = [int(r.split(',')[2]) for r in rows[2::3]]
        assert actual==wanted, (mode,start)
        accepted += actual.count(4)
    print(mode,accepted,'out of',len(bags)*len(pairs),flush=True)
