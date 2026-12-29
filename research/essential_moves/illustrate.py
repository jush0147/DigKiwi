"""Render the two possible S placements after the first J dig."""
from pathlib import Path
import json,sys
s,d=map(Path,sys.argv[1:])
case=json.loads((s/'case71.json').read_bytes())
table=case['summary']['table']
raw=case['raw']
assert raw['rows'][:6]==[1015,895,991,1015,1019,576]
j='5/2/0/-1'
assert {'3/0/0/1','3/1/8/1'}<=set(case['answers'][j])
o=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1120 554" width="1120" height="554" role="img" aria-labelledby="title description">',
   '<title id="title">One more preview changes the placement of S</title>',
   '<desc id="description">Two S placements after a J dig. For the preview L, playing right preserves twenty second-hole wins, playing left preserves four different wins. The choice reverses if each of the four is worth more than five of the twenty.</desc>']
ink='#172e45'
sub='#455e71'
green='#08775d'
rust='#af4e17'
def text(x,y,v,n=18,c=ink,w=400,a='start'):
    o.append(f'<text x="{x}" y="{y}" font-family="DejaVu Sans,sans-serif" font-size="{n}" font-weight="{w}" fill="{c}" text-anchor="{a}">{v}</text>')
def box(x,y,w,h,c,r=0):
    o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{c}"/>')
box(0,0,1120,554,'#f2f6f8',16)
text(36,40,'DIGKIWI    /    GAME 71    /    AFTER ONE J DIG',16,green,700)
text(34,87,'What is it worth to wait for one more preview?',34,ink,700)
text(35,122,'Current I, held S, previews Z O Z I X. Only X is new. The next two garbage holes are still hidden.',19,sub)
for x,name,landing in [(36,'S on the right',[512,768,256]),(322,'S on the left',[3,6,0])]:
    text(x,165,name,21,ink,700)
    box(x,181,258,208,'#fff',6)
    for r,m in enumerate(raw['rows'][:4]+[raw['rows'][5],0,0,0]):
        for j in range(10):
            c='#e4edf1'
            if m>>j&1:c='#546d80' if r<4 else '#253d50'
            if r==4 and j<3:c='#3569bf'
            if r>=5 and landing[r-5]>>j&1:c=green
            box(x+5+j*25,361-r*25,23,23,c,2)
box(37,409,15,15,'#3569bf',2)
text(64,422,'J already locked',17,sub)
box(321,409,15,15,green,2)
text(348,422,'Proposed S',17,sub)
for x,t in [(672,'New X'),(823,'Right wins'),(1000,'Left wins')]:
    text(x,165,t,18,sub,700,'middle')
for i,row in enumerate(table):
    y=181+i*42
    hot=row['x']=='L'
    box(613,y,470,40,'#fbe8d3' if hot else '#fff',4)
    for x,k in [(672,'x'),(823,'right'),(1000,'left')]:
        text(x,y+28,row[k],21,rust if hot else ink,700 if hot else 500,'middle')
for x,label in [(672,'Total'),(823,sum(v['right']for v in table)),(1000,sum(v['left']for v in table))]:
    text(x,424,label,20,ink,700,'middle')
box(35,452,1048,77,ink,10)
text(55,485,'When X is L, go left only if the four different wins outweigh the twenty on the right.',20,'#fff',700)
text(55,512,'At equal value, always playing right wins 85 of 1,620 futures. Switching on L wins 69.',17,'#d1e3ef')
o.append('</svg>')
(d/'switch.svg').write_text('\n'.join(o)+'\n')
