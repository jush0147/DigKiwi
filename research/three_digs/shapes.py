"""Read all translated SRS footprints directly from the repository."""
import json
import sys
from pathlib import Path
S = json.loads(Path('../../support/guideline.json').read_text())['minos']
with open(sys.argv[1],'w') as f:
    for p in 'IJLOSTZ':
        a = S[p]['coords']
        w = S[p]['width']
        seen = set()
        for r in range(4):
            y = min(z for z,x in a)
            x = min(t for z,t in a)
            v = sorted((z-y,t-x) for z,t in a)
            m = sum(1<<(10*i+j) for i,j in v)
            if m not in seen:
                seen.add(m)
                for l in range(10-max(j for i,j in v)):
                    print(p,r,l,m<<l,file=f)
            a = [(w-1-t,z) for z,t in a]

with open(sys.argv[1]+'.poses','w') as f:
    for p in 'IJLOSTZ':
        a = S[p]['coords']
        w = S[p]['width']
        print(*S[p]['spawn'],file=f)
        for r in range(4):
            y = min(z for z,x in a)
            x = min(t for z,t in a)
            print(y,x,max(t for z,t in a),sum(1<<((i-y)*10+j-x) for i,j in a),file=f)
            for d,sign in [(1,'>'),(-1,'<'),(2,'')]:
                if p=='O':
                    kicks = [[0,0]]
                elif sign:
                    kicks = S[p]['kicks'][sign+str((r+d)%4)]
                else:
                    kicks = [(0,0),[(1,0),(0,1),(-1,0),(0,-1)][r]]
                print(len(kicks),*(z for kick in kicks for z in kick),file=f)
            a = [(w-1-t,z) for z,t in a]

# A reflected I rotation has the same five candidates, but the two
# nonzero pairs are exchanged. Check this against the raw rule file.
for p, spec in S.items():
    opposite = p.translate(str.maketrans('JLSZ','LJZS'))
    for key, offsets in spec['kicks'].items():
        mirror = ('>' if key[0]=='<' else '<')+str(-int(key[1])%4)
        expected = [[dy,-dx] for dy,dx in S[opposite]['kicks'][mirror]]
        order = [0,2,1,4,3] if p=='I' else range(len(offsets))
        assert [offsets[i] for i in order]==expected
