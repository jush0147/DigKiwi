"""Render the dispute at the last common observation, before the clears."""
from verify_keys import advance,holes,shapes,TYPES
from report import stream
from itertools import permutations
from pathlib import Path
import sys,gzip,json

d=Path(sys.argv[1])
pair=json.load(open(d/'pair.json'))
start=list(stream('wide'))[47][171]['observation']
v=next(r for r in list(stream('measure'))[47]if r['t']==171)
words=list(map(''.join,permutations(v['pool'])))
with gzip.open('results/keys.jsonl.gz')as f:
    policies=next(r['keys']for r in map(json.loads,f)if (r['i'],r['t'],r['h'])==(47,171,'O'))
keys=policies['base'][words.index('ITOZ')][0]
assert keys[:2]==policies['full'][words.index('ITZO')][2][:2]
o=start
for j,k in enumerate(keys[:2]):
    o=advance(o,k,'JTISJLITOZI'[j:],holes(start)[14-o['remaining']:])
assert o['current']=='I'and o['hold']=='T'and ''.join(o['next'])=='SJLIT'
assert pair['legal']==47 and pair['early']==48
ink='#132d46'
sub='#445f75'
grey='#8196a9'
def box(x,y,w,h,c,r=0):
    print(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{c}"/>')
def label(x,y,s,n=17,c=ink,b=400):
    print(f'<text x="{x}" y="{y}" font-size="{n}" fill="{c}" font-weight="{b}">{s}</text>')

print('<svg xmlns="http://www.w3.org/2000/svg" width="920" height="562" viewBox="0 0 920 562">')
print('<title>One unrevealed bit forces a choice at lock three</title><g font-family="DejaVu Sans,sans-serif">')
box(0,0,920,562,'#f1f6fa')
label(24,39,'The third decision comes one reveal too early',26,ink,700)
label(24,73,'Game 47  /  173 pieces locked  /  Current I  /  Hold T  /  Next S J L I T',18)
label(24,103,'Both possible tails start with I T. Only the next lock will distinguish O Z from Z O.',18,sub)
for j,(name,col,kind,text,n)in enumerate([('Play I','#00777c','I T O Z   +   I','one contested hit',46),
                                      ('Swap to T','#8543a7','I T Z O   +   T or S','two contested hits',47)]):
    x=24+446*j
    box(x,128,426,320,'white',10)
    label(x+20,166,name,22,col,700)
    code=int(pair['stems'][j][0].split(',')[-1])
    p,r,c,y=code>>12,(code>>9)&3,(code>>5)&15,(code&31)-1
    g=o['garbage_rows']
    masks=shapes[p,r,c]
    assert y==-1 and TYPES[p]=='IT'[j]
    for row in range(-2,4):
        for u in range(10):
            old=(o['rows'][g+row]>>u)&1
            new=0<=row-y<len(masks)and masks[row-y]>>u&1
            assert not (new and old)
            color=col if new else (grey if row<0 else ink) if old else '#e7eef5'
            box(x+20+u*23,190+23*(3-row),21.5,21.5,color,1)
    label(x+274,222,f'{n} / 168',23,ink,700)
    label(x+274,248,'next digs',16,sub)
    label(x+20,370,kind,22,col,700)
    label(x+20,406,'45 shared hits plus '+text,17)
label(24,486,'Each board shows the top two garbage rows and the cap before the third lock clears.',16,sub)
label(24,525,'Optimal with Next-5     47 / 168',19,ink,700)
label(464,525,'With the extra bit     48 / 168',19,sub,700)
print('</g></svg>')
