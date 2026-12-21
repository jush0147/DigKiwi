"""Which words are covered by each legal three-lock policy?"""
import json,sys
from pathlib import Path

def chart(folder):
    case=json.loads((folder/'case.json').read_bytes())
    cert=json.loads((folder/'certificates.json').read_bytes())
    words=case['words']
    paper,ink,dim='#f6f7f2','#142d37','#456372'
    colors=['#137464','#256496','#7741a3']
    buf=['<svg xmlns="http://www.w3.org/2000/svg" width="1130" height="505" viewBox="0 0 1130 505">',
         '<title>Three third-lock options cover 20 of 24 possible bag endings.</title>',
         f'<rect width="1130" height="505" fill="{paper}" rx="12"/>']
    def text(x,y,s,size=16,color=ink,weight=400,align='start'):
        buf.append(f'<text x="{x}" y="{y}" font-family="DejaVu Sans, sans-serif" font-size="{size}" fill="{color}" font-weight="{weight}" text-anchor="{align}">{s}</text>')
    text(34,38,'DIGKIWI     /     CASE 027     /     LOCK 73',15,colors[0],700)
    text(34,82,'Two fixed moves, three ways to play the third',32,ink,700)
    text(34,116,'T at column 6, then J at column 5. Each tile is one possible ending of the bag.',19,dim)
    def column(j):return 237+(j//2)*65+(j%2)*28
    text(34,165,'Visible on lock 3',16,ink,700)
    text(34,191,'Still hidden',15,dim)
    text(1051,165,'Both',16,ink,700,'middle')
    text(1051,191,'deadlines',15,dim,400,'middle')
    for j,w in enumerate(words):
        if j%2==0:text(column(j)+14,165,w[:2],18,ink,700,'middle')
        text(column(j),191,w[2:],13,dim,400,'middle')
    for level in range(3):
        y=211+level*59
        title=['I only','Add L for SL, LS','Add L for IZ, ZI'][level]
        text(34,y+28,title,18,colors[level],700)
        subset=cert['width'+str(level+1)]
        for j,w in enumerate(words):
            x=column(j)
            hit=w in subset
            if hit:
                move=subset[w][2]
                color=colors[['0,0,4,1','6,0,6,1','6,0,4,1'].index(move)]
            else:color='#dee5e5'
            buf.append(f'<rect x="{x-12}" y="{y}" width="24" height="42" rx="4" fill="{color}"/>')
            text(x,y+27,['I','L','L'][colors.index(color)] if hit else '–',16,'white' if hit else dim,700,'middle')
        text(1051,y+28,f'{len(subset)} / 24',18,ink,700,'middle')
    buf.append('<path d="M34 399 H1096" stroke="#c5d1d2" stroke-width="1"/>')
    for j,s in enumerate(['I at column 4','Hold for L at column 6','Hold for L at column 4']):
        x=[34,255,548][j]
        buf.append(f'<rect x="{x}" y="423" width="15" height="15" rx="2" fill="{colors[j]}"/>')
        text(x+24,436,s,16,ink,700)
    text(1096,436,'Gray = missed',16,dim,400,'end')
    text(34,477,'Both deadlines require six digs by lock 8 and seven by lock 10. Columns start at 0. All later moves use Next-5.',16,dim)
    (folder/'coverage.svg').write_text('\n'.join(buf+['</svg>','']))

if __name__=='__main__':chart(Path(sys.argv[1]))
