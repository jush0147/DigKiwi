"""Render an SVG comparison using the two checked lock-eight states."""
import json,sys
from pathlib import Path

def chart(folder):
    data=json.loads((folder/'routes.json').read_text())
    paths={r['kind']:r['states'] for r in data if r['pair']=='ZI'}
    buf=['<svg xmlns="http://www.w3.org/2000/svg" width="920" height="542" viewBox="0 0 920 542">',
         '<title>Case 071 after the sixth dig. Only the four O cells differ.</title>',
         '<rect width="920" height="542" rx="16" fill="#0d1929"/>']
    def text(x,y,s,size=17,color='#f8fafc',weight=400):
        buf.append(f'<text x="{x}" y="{y}" font-family="DejaVu Sans, sans-serif" font-size="{size}" fill="{color}" font-weight="{weight}" text-anchor="middle">{s}</text>')
    text(460,43,'Same three digs, different exits',28,weight=700)
    text(460,75,'Case 071   /   O on lock 5, then identical I, J and Z landings   /   Columns 0–9',17,'#b5c7de')
    for k,kind in enumerate(('actual','right')):
        route=paths[kind]
        center=240+440*k
        text(center,122,('O on the left','O on the right')[k],22,'#fcd34d',700)
        board=route[3]['cap']
        assert [s['piece'] for s in route[:4]]==list('OIJZ')
        assert all(s['digs'] for s in route[1:4])
        for x in range(10):
            cx=center-159+x*32
            text(cx+15,155,x,15,'#b5c7de')
            for y in range(-1,5):
                cy=160+(4-y)*32
                filled=(y<len(board) and board[y]>>x&1) if y>=0 else x!=1
                o=(x in (8*k,8*k+1) and y in (3*k,3*k+1))
                assert not o or filled
                fill=('#fcd34d' if o else '#aac2dc' if y>=0 else '#586f86') if filled else '#1a2d42'
                if x==1 and y==-1:fill='#051220'
                buf.append(f'<rect x="{cx}" y="{cy}" width="30" height="30" rx="3" fill="{fill}"/>')
                if x==1 and y==-1:text(cx+15,cy+21,'7',18,'#ffffff',700)
        text(center,392,('Two rows block column 1','L can dig immediately')[k],19,('#fda4af','#5eead4')[k],700)
        text(center,424,('Earliest lock 12 for I, J or L','Lock 9 for every next draw')[k])
        text(center,450,('Lock 13 or later for O, T or Z','Only the visible queue is needed')[k],16,'#b5c7de')
    buf.append('<path d="M64 476 H856" stroke="#385066" />')
    text(460,513,'With O on the left, delaying dig 6 to lock 9 guarantees dig 7 by lock 11.',18)
    buf.append('</svg>')
    (folder/'case.svg').write_text('\n'.join(buf)+'\n')

if __name__=='__main__':chart(Path(sys.argv[1]))
