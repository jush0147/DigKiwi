"""Plot differences on the 43 changed placements only."""
from pathlib import Path
import csv,sys
from collections import Counter
def render(src,dst):
    values=Counter()
    ids=set()
    for r in csv.DictReader(src.open()):
        i,a,f,x,d=(int(r[k]) for k in ('i','alt','force','offset','digs'))
        ids.add(i)
        values[f*2+a,x]+=d
    assert len(ids)==43
    data=[[float(values[j,k]-values[0,k])/len(ids) for k in range(25)] for j in range(4)]
    X=lambda n:88+32*n
    Y=lambda v:237-77*v
    out=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 970 485" role="img" aria-labelledby="title desc">',
         '<title id="title">What happens after the five known pieces?</title>',
         '<desc id="desc">Mean cumulative digs relative to free Wide. The alternative on a forced path leads by 1.35 at lock five and trails by 1.84 at lock twenty-four.</desc>',
         '<rect width="970" height="485" rx="12" fill="#f7f8f9"/>',
         '<g font-family="DejaVu Sans, sans-serif" fill="#142d3a">']
    def text(x,y,t,size=15,anchor='start',color='#142d3a',weight=400):
        out.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" font-weight="{weight}" fill="{color}">{t}</text>')
    def line(x,y,u,v,color,width=1,dash='none'):
        out.append(f'<path d="M{x},{y} L{u},{v}" stroke="{color}" stroke-width="{width}" stroke-dasharray="{dash}"/>')
    text(36,37,'After the five known pieces',25,weight=700)
    text(36,63,'Extra garbage rows cleared vs. free Wide   /   mean of 43 changed games',16)
    out.append('<rect x="88" y="100" width="160" height="315" fill="#e4ebef"/>')
    for i in range(-2,2):
        line(88,Y(i),856,Y(i),'#a3b3bc' if not i else '#d6dfe4',2 if not i else 1)
        text(72,Y(i)+5,format(i,'+d') if i else '0',anchor='end')
    line(X(5),100,X(5),415,'#748791',1,'4 4')
    for k in [0,5,8,12,16,20,24]:text(X(k),436,k,anchor='middle')
    text(472,466,'Locks after the placement',16,'middle')
    for j,name,color,dash,x in [(1,'Alternative, free','#0a716b','none',76),
                                  (2,'Wide, forced','#5c53aa','6 4',349),
                                  (3,'Alternative, forced','#b14a0b','none',610)]:
        line(x,86,x+30,86,color,3,dash)
        text(x+40,91,name,15,color=color,weight=700)
        points=' '.join(f'{X(k)},{Y(a):.1f}' for k,a in enumerate(data[j]))
        out.append(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="3.2" stroke-linejoin="round" stroke-dasharray="{dash}"/>')
        for k in (5,24):
            y=Y(data[j][k])
            out.append(f'<circle cx="{X(k)}" cy="{y}" r="4" fill="{color}"/>')
        text(865,Y(data[j][24])+{1:4,2:18,3:-4}[j],format(data[j][24],'+.2f'),15,color=color,weight=700)
    text(X(5)+8,127,'+1.35',15,color='#b14a0b',weight=700)
    text(843,228,'Free Wide',14,'end')
    out.append('</g></svg>')
    dst.write_text('\n'.join(out)+'\n')
if __name__=='__main__':render(*map(Path,sys.argv[1:]))
