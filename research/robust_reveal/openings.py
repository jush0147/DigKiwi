"""Draw the three first placements before the simultaneous clear in start 33."""
import sys,json
from pathlib import Path
import audit
from validate import shape

root=Path(sys.argv[1])
o=json.load(open(root/'ex33.json'))['o']
trial=next(x for x in json.load(open(root/'examples.json')) if x['i']==33)
ink,grey,blue,purple='#17354D','#47677A','#2358A2','#7241A1'
def rect(x,y,w,h,c,r=2):
    print(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{c}"/>')
def text(x,y,s,n=17,c=ink,b=0):
    print(f'<text x="{x}" y="{y}" font-size="{n}" font-weight="{700 if b else 400}" fill="{c}">{s}</text>')
print('<svg xmlns="http://www.w3.org/2000/svg" width="1010" height="525" viewBox="0 0 1010 525" font-family="DejaVu Sans,sans-serif" role="img" aria-labelledby="title">')
print('<title id="title">Two O openings and a T preserve the same eighteen scenarios. Only the T can also finish in five locks.</title>')
rect(0,0,1010,525,'#EFF4F7',15)
text(28,42,'Three ways to keep all 18 possibilities',30,ink,True)
text(28,74,'Dig five garbage lines. Current O, held T, previews Z T S I O. Each landing is shown before line clears.',18,grey)
for j,m in enumerate([4196,4228,9792]):
    x=24+j*327
    p,r,left,y=m>>12,m>>9&3,m>>5&15,(m&31)-1
    color=purple if j==2 else blue
    rect(x,98,306,365,'white',12)
    text(x+19,132,('O at column 3','O at column 4','Hold, then T')[j],21,color,True)
    piece={3+y+k:row for k,row in enumerate(shape[p,r,left])}
    for row in range(8):
        assert o['rows'][row]&piece.get(row,0)==0
        for col in range(10):
            fill=color if piece.get(row,0)>>col&1 else ('#9AAFB9'if row<3 else ink)if o['rows'][row]>>col&1 else '#E4ECF1'
            rect(x+19+col*27,150+(7-row)*27,25,25,fill)
    front=trial['openingFronts'][str(m)]
    text(x+19,396,'Within six locks',17,grey)
    text(x+19,431,'Within five locks',17,grey)
    for k in range(2):
        best=max(v[k] for v in front)
        text(x+186,396+35*k,f'{100*best/trial["unit"]:.2f}%',19,color,True)
text(28,498,'Each deadline is optimized separately. Start 33 after 116 locks. Columns are numbered from 0.',17,grey)
print('</svg>')
