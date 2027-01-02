"""The post-hoc two-opening certificate in start 13."""
from pathlib import Path
import sys,json
import audit
from validate import shape

root=Path(sys.argv[1])
o=json.load(open(root/'ex13.json'))['o']
v=next(r for r in json.load(open(root/'examples.json'))if r['i']==13)
ink,grey,teal,gold,blue='#143049','#465F74','#006859','#98400E','#255DA6'
def rect(x,y,w,h,c,r=2):
    print(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{c}"/>')
def text(x,y,s,n=17,c=ink,b=0):
    print(f'<text x="{x}" y="{y}" font-size="{n}" fill="{c}" font-weight="{700 if b else 400}">{s}</text>')
print('<svg xmlns="http://www.w3.org/2000/svg" width="1050" height="655" viewBox="0 0 1050 655" font-family="DejaVu Sans,sans-serif" role="img" aria-labelledby="title">')
print('<title id="title">The eighth-ranked opening is required to cover all three possibilities at once</title>')
rect(0,0,1050,655,'#EEF4F7',15)
text(30,45,'What does the eighth-ranked opening add?',30,ink,True)
text(30,79,'Dig five lines in six locks. Current J, held L, previews I S Z O I. Placements shown before any line clear.',18,grey)
for j,(m,c,name,caption) in enumerate([(21504,blue,'Dig with J','Any two of 1, 3, 8'),(26372,gold,'Hold, L on right','Only 1 and 3'),(25089,teal,'Hold, L on left','All three together')]):
    x=25+j*338
    p,r,left,y=m>>12,m>>9&3,m>>5&15,(m&31)-1
    rect(x,107,320,373,'white',12)
    text(x+21,143,name,23,c,True)
    value=next(s for s,key in v['ranking']if key==m)
    text(x+21,171,('Tied first'if j<2 else 'Rank 8')+'    /    '+f'{100*value/v["unit"]:.2f}%',17,grey)
    piece={3+y+i:row for i,row in enumerate(shape[p,r,left])}
    for row in range(8):
        assert o['rows'][row]&piece.get(row,0)==0
        for col in range(10):
            fill=c if piece.get(row,0)>>col&1 else ('#96ACBA'if row<3 else ink)if o['rows'][row]>>col&1 else '#E3ECF2'
            rect(x+21+col*28,189+(7-row)*28,26,26,fill)
    assert sorted(len(row)for row in v['covers'][str(m)])==[[2,2,2],[2],[3]][j]
    text(x+21,453,caption,21,c,True)
text(30,520,'Test one policy on three possible continuations',21,ink,True)
text(30,551,'First new hole in column 6. Second new hole in 1, 3 or 8. The policy can adapt as each hole appears.',17,grey)
text(30,594,'Keeping the J and the left L preserves every attainable combination across all 38 viable worlds.',18,teal,True)
text(30,628,'Start 13 after 43 locks. Zero-based columns. Percentages use the original conditional distribution.',16,grey)
print('</svg>')
