"""Pre-clear placements and matched outcomes of the two causal policies."""
from game_data import games,src
from html import escape
from itertools import permutations
import sys,json
points=json.load(open(sys.argv[1]))['frontier']
o=next(games(src,[14]))[2][189]['observation']
TYPES='IOTSZJL'
out=['''<svg xmlns="http://www.w3.org/2000/svg" width="1140" height="760" viewBox="0 0 1140 760">
<title>One extra lock changes the optimal placement</title>
<desc>Both first moves spend Hold to play J. Preparing wins 30 scenarios in eight locks and 63 in nine. Digging wins none in eight but 184 in nine. Each row of the diagram is a possible first letter of the new bag.</desc>
<rect width="1140" height="760" fill="#f1f5f9"/>
<g font-family="DejaVu Sans, sans-serif">''']
ink='#132d49';muted='#476179';teal='#09766b';orange='#e88a19';miss='#dfe6ee'
def txt(x,y,s,size=16,color=ink,bold=False,anchor='start'):
    out.append(f'<text x="{x}" y="{y}" fill="{color}" font-weight="{700 if bold else 400}" font-size="{size}" text-anchor="{anchor}">{escape(s)}</text>')
def rect(x,y,w,h,color,r=2):
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{color}" rx="{r}"/>')
txt(34,38,'DIGKIWI    /    START 14    /    189 LOCKS',15,teal,True)
txt(34,86,'One extra lock changes the best move',38,ink,True)
txt(34,125,'Six garbage lines left.   Current L    ·    Hold J    ·    Next I T O S Z    ·    New bag unknown',19,muted)
for n,point in enumerate(points):
    x=26+n*550
    rect(x,151,538,497,'white',13)
    p,r,col,y=point['wins'][0]['path'][0]
    assert (p,r)==(5,1)
    txt(x+22,193,['Prepare with J','Dig immediately'][n],24,ink,True)
    rect(x+22,215,200,200,ink,6)
    for i in range(10):
        for j in range(10):
            f='#24435e'
            occupied=o['rows'][i]>>j&1
            if occupied:f='#73899d' if i<6 else '#e3ebf4'
            if (i-6-y,j-col)in {(0,0),(1,0),(2,0),(2,1)}:
                assert not occupied
                f='#43b8ff'
            rect(x+32+18*j,225+18*(9-i),16,16,f)
    for k,(label,a)in enumerate([('By lock 197',point['early']),('By lock 198',point['all'])]):
        txt(x+258,244+k*89,label,17,muted)
        txt(x+258,289+k*89,str(a)+' / 210',34,ink,True)
    txt(x+24,449,'X',14,muted,True)
    txt(x+63,449,'30 orders of the next two pieces',14,muted)
    wins={e['word']:len(e['path']) for e in point['wins']}
    for j,first in enumerate(TYPES):
        yy=459+24*j
        txt(x+30,yy+14,first,16,ink,True,'middle')
        seq=[first+b+c for b,c in permutations(TYPES.replace(first,''),2)]
        for k,w in enumerate(seq):
            f={8:orange,9:teal,10:miss}[wins.get(w,10)]
            rect(x+62+14*k,yy,12,17,f)
        txt(x+510,yy+14,str(sum(w in wins for w in seq)),14,muted,True,'end')
for x,c,s in [(36,orange,'8 locks'),(182,teal,'9 locks'),(330,miss,'Miss by 9')]:
    rect(x,674,18,18,c)
    txt(x+27,689,s,17,ink,True)
txt(545,689,'Each square is one ordered new-bag triple.',17,muted)
txt(36,730,'The first J must land before X is revealed. Each policy can adapt as the next letters appear.',18,ink)
print('\n'.join(out+['</g></svg>']))
