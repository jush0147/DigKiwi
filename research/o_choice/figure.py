"""Trace-derived schematic. Coordinates increase from the lower left."""
import sys,json
case=json.load(open(sys.argv[1]))[1]
assert case['game']==12
real=case['routes'][0]['steps']
ghost=case['shadow']
assert [v['piece'] for v in real]==list('OTJLISZ')
for v,w in zip(real[1:6],ghost):
    assert sorted(v['cells'])==sorted(w['cells'])
print('''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 548" role="img" aria-labelledby="title">
<title id="title">Two O cells finish a row. Without them Z cannot reach hole eight.</title>
<rect width="920" height="548" fill="#101b2c" rx="12"/>
<g font-family="system-ui, sans-serif" fill="#edf3fb">''')
def label(x,y,text,n=16,color='#edf3fb',weight=500):
    print(f'<text x="{x}" y="{y}" fill="{color}" font-size="{n}" font-weight="{weight}">{text}</text>')
def box(x,y,w,h,fill,stroke='none'):
    print(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="3" fill="{fill}" stroke="{stroke}" stroke-width="2"/>')
label(30,38,'The same five digs leave different entrances for Z',24,weight=700)
label(30,67,'Game 12   /   185 locks   /   Hold J   /   Current O   /   Next  T L I S Z',16,'#abbfd9')
for j,(title,color) in enumerate([('O','#ffd05a'),('S','#61d9ad'),('Z','#ff7787')]):
    box(715+j*58,52,15,15,color)
    label(735+58*j,66,title,15)
for side,seq in enumerate([real[1:],ghost]):
    cy=side*213
    label(30,113+cy,'O placed' if not side else 'O erased',19,'#ffd05a' if not side else '#abbfd9',700)
    label(30,139+cy,'Legal route' if not side else 'Diagnostic only',14,'#abbfd9')
    label(30,170+cy,'O + T J L I S' if not side else 'T J L I S',15)
    for col,heading in enumerate(['After I','S before clears','After S']):
        base=177+col*245
        label(base,112+cy,heading,16)
        s=seq[4] if col==2 else seq[3]
        rows=([767] if col==2 else [767,1019])+s['cap']
        for i in range(5):
            for x in range(10):
                y=121+cy+20*(4-i)
                filled=i<len(rows) and rows[i]>>x&1
                c=('#51677e' if i<2-(col==2) else '#a1b4cf') if filled else '#23334b'
                if not side and x in (4,5) and (i in (2,3) if col!=2 else i==1):c='#ffd05a'
                if col==1 and [i,x] in seq[4]['cells']:c='#61d9ad'
                if col==2 and [i+1,x] in seq[4]['cells'] and i>0 and side:c='#61d9ad'
                if col==2 and not side and x==1 and i==1:c='#61d9ad'
                if col==2 and not side and [i,x] in real[-1]['cells']:c='#ff7787'
                edge='#ff7787' if side and col==2 and x==8 and i in (0,1) else 'none'
                box(base+20*x,y,18,18,c,edge)
        for x in (0,4,5,8,9):label(base+4+x*20,237+cy,x,12,'#a3b7d1')
    label(177,263+cy,('S also clears the ordinary row. Z can now dig column 8.' if not side else
        'Columns 4 and 5 stay empty. The block above hole 8 survives.'),17,'#80e7c4' if not side else '#ffa8aa',600)
label(30,526,'Columns are zero-based. Both routes use identical T, J, L, I and S landing cells.',15,'#abbfd9')
print('</g></svg>')
