"""Draw each Z option and the minimal obstruction from verified masks."""
from pathlib import Path
import sys,json
from boards import PIECES,rules
def draw(path,out):
    data=json.loads((path/'proof.json').read_bytes())
    o=data['o']
    m=data['words']
    shapes={(p,r,x):b for p,r,x,a,b in list(rules())[:162]}
    svg=['<svg xmlns="http://www.w3.org/2000/svg" width="1070" height="550" viewBox="0 0 1070 550">',
         '<title>Four preview pairs require four different first landings</title>']
    ink='#112e43'
    def box(x,y,w,h,c,r=0):
        svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{c}"/>')
    def txt(x,y,s,size=16,c=ink,bold=False):
        svg.append(f'<text x="{x}" y="{y}" font-family="DejaVu Sans, sans-serif" font-size="{size}" font-weight="{700 if bold else 400}" fill="{c}">{s}</text>')
    box(0,0,1070,550,'#f5f8fb')
    txt(24,40,'Four different ways to play the same Z',29,bold=True)
    txt(25,73,'Four digs in six locks    ·    Current Z    ·    Hold I    ·    Next L J O p q    ·    Top holes 6 1 6 4')
    covered=set()
    for j,(word,first) in enumerate(zip(data['disjoint'],['T S','Z','J','I L'],strict=True)):
        x=23+258*j
        box(x,97,248,376,'#e4eef4',9)
        txt(x+16,130,'p q   '+word,21,bold=True)
        choices=m[word]['actions']
        move,=[k for k in choices if k.startswith('4,')]
        ws={z for z,u in m.items() if move in u['actions']}
        assert all({z for z,u in m.items() if v in u['actions']}==ws for v in choices)
        covered.update(ws)
        assert all(z in ws for z,u in m.items() if z[0] in first and u['actions'])
        p,r,left,y=map(int,move.split(','))
        shape=shapes[p,r,left]
        box(x+12,145,224,224,ink,3)
        for i,row in enumerate(o['rows'][2:12]):
            for col in range(10):
                offset=i-4-y
                occupied=(row>>col)&1
                placed=offset>=0 and ((shape>>(offset*10+col))&1)
                assert not (occupied and placed)
                if occupied or placed:
                    fill='#ff9c60' if placed else '#47cfb9' if i>=4 else '#a7bdcd'
                    box(x+14+col*22,345-i*22,21,21,fill,1)
        txt(x+14,397,'Covers '+str(len(ws))+' pairs',17,bold=True)
        txt(x+14,424,'Use for p = '+first.replace(' ',' or '),15)
        alt=[v for v in choices if v!=move]
        txt(x+14,450,('Same set as I at '+alt[0].split(',')[2]) if alt else 'Only winning first move',14,'#405e71')
    assert len(covered)==23 and not any(v['actions'] and k[0]=='O' for k,v in m.items())
    txt(25,505,'Orange shows the first landing before line clears. Only the top four garbage rows are shown.',16)
    txt(25,531,'Together these Z landings cover all 23 solvable pairs out of 42. No pair starting with O can win.',16)
    svg.append('</svg>')
    (out/'four.svg').write_text('\n'.join(svg)+'\n')
if __name__=='__main__':draw(*map(Path,sys.argv[1:]))
