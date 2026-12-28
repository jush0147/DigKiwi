"""Draw the occupied cells and maximal reachable masks of the first example."""
import sys,json
from pathlib import Path
d=Path(sys.argv[1])
z=json.loads((d/'examples.json').read_bytes())['special'][0]
o=z['o']
assert (z['i'],z['t'],o['h'],o['a'])==(102,147,'5013',[520])
assert list(z['low'].values())==['2789']
assert list(z['high'].values())==['24589','245679']
parts=['<svg xmlns="http://www.w3.org/2000/svg" width="980" height="491" viewBox="0 0 980 491" role="img" aria-labelledby="title desc">',
       '<title id="title">One T landing offers seven holes, but only six together</title>',
       '<desc id="desc">A left-facing T covers columns 2, 7, 8, 9. A half-turn T can cover either 2, 4, 5, 8, 9 or 2, 4, 5, 6, 7, 9. No second move preserves both 7 and 8.</desc>',
       '<g font-family="DejaVu Sans, sans-serif">']
ink='#142c41'
def box(x,y,w,h,c,r=3):
    parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{c}"/>')
def label(x,y,s,size=16,color=ink,bold=400,anchor='start'):
    parts.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{bold}" text-anchor="{anchor}">{s}</text>')
box(0,0,980,491,'#f7f9fb',10)
label(30,41,'Which holes can one policy keep?',27,ink,700)
label(30,72,'Game 102  /  147 locks     •     Hold J     •     Current T     •     Next Z L S I O     •     Five digs in six locks',16)
label(30,119,'FIRST LANDING',13,'#45607a',700)
label(286,119,'SECOND MOVE',13,'#45607a',700)
label(498,119,'NEXT HOLE COLUMN',13,'#45607a',700)
for j in range(10):
    label(515+j*39,150,j,17,ink,700,'middle')
for y,title,shape in [(165,'T left',[32,48,32]),(322,'T half-turn',[32,112])]:
    label(30,y-14,title,18,ink,700)
    a=[1023^(1<<int(h)) for h in o['h'][::-1]]+o['a']+[0]
    for j in range(10):
        for r in range(6):
            piece=r>=3 and r-3<len(shape) and shape[r-3]>>j&1
            fill='#8c4bc0' if piece else ('#93a7ba' if r<4 else ink) if a[r]>>j&1 else '#e1e8ef'
            box(30+18*j,y+18*(5-r),17,17,fill,2)
for y,name,support in [(198,'J flat',*z['low'].values()),(329,'Z flat',list(z['high'].values())[0]),
                       (378,'J left',list(z['high'].values())[1])]:
    label(286,y+23,name,17,ink,600)
    for j in range(10):
        yes=str(j) in support
        box(498+39*j,y,34,34,('#00796b' if j not in [7,8] else '#15549c') if yes else '#e1e8ef')
        label(515+39*j,y+23,'×' if j==3 else str(j) if yes else '·',18,'white' if yes else '#6b8095',700,'middle')
    label(946,y+23,f'{len(support)}/9',17,ink,700,'end')
label(286,375,'or',14,'#61748b')
label(30,466,'Column 3 cannot repeat. The second move comes before the reveal. Only the first route keeps both 7 and 8.',15,ink,600)
parts.append('</g></svg>')
(d/'covers.svg').write_text('\n'.join(parts)+'\n')
