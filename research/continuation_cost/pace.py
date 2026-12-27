"""Post hoc local pace at three lengths. No independence between sliding windows."""
from rank import R,Path,sys,table
import csv,gzip
from statistics import mean

def series(folder):
    s=folder/'blind'
    for i,v in enumerate(R.read(s/'events.gz')):
        (t,arms),=R.read(s/'forks'/f'{i:02}.json.gz')
        a=[z['observation']for z in [R.json.loads(x)for x in gzip.open(R.HERE/'blind'/f'{i:02}.jsonl.gz')][:-1]]
        assert t==v['t']
        def gain(x,k):
            return a[t+k]['remaining']-(x['trace'][k][0]['remaining'] if k<14 else x['remaining'])
        z={}
        for k in range(1,15):
            y=[gain(x,k)for x in arms]
            z.update({f'wide{k}':a[t]['remaining']-a[t+k]['remaining'],f'stored{k}':y[v['first']],
                      f'ranked{k}':y[v['rank']],f'best{k}':max(y)})
        yield z

def chart(a):
    marks=[]
    def txt(x,y,s,size=16,style='',color='#24364a',align='start'):
        marks.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" text-anchor="{align}" {style}>{s}</text>')
    def line(x,y,w,h,color='#d6dfe6',px=1):
        marks.append(f'<path d="M{x},{y} L{w},{h}" stroke="{color}" stroke-width="{px}"/>')
    def X(k):return 100+51*(k-1)
    def Y(v):return round(224-105*v,2)
    txt(36,43,'What happens after repairing a deadline?',26,'font-weight="700"')
    txt(37,72,'Mean extra garbage lines cleared relative to Wide  ·  64 fresh starts',17)
    for y in [1,.5,0,-.5,-1,-1.5,-2]:
        line(X(1),Y(y),X(14),Y(y),'#70859b' if y==0 else '#dfe6ed',2 if y==0 else 1)
        txt(80,Y(y)+5,f'{y:+.1f}'if y else '0',15,align='end')
    for k in range(1,15):txt(X(k),463,str(k),15,align='middle')
    txt(433,491,'Locks since the intervention',16,'font-weight="600"',align='middle')
    for col,label,color,offset in [('stored','First path','#9c3c32',16),('ranked','Fitted exit','#5842aa',-5),('best','Hindsight','#00695d',3)]:
        vals=[mean(r[f'{col}{k}'] for r in a)for k in range(1,15)]
        points=' '.join(f'{X(j)},{Y(u)}' for j,u in enumerate(vals,1))
        marks.append(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="3.5" stroke-linejoin="round"/>')
        for k in [6,10,14]:
            marks.append(f'<circle cx="{X(k)}" cy="{Y(vals[k-1])}" r="5" fill="{color}" stroke="white" stroke-width="1.5"/>')
        txt(778,Y(vals[-1])+offset,f'{label}  {vals[-1]:.2f}',15,'font-weight="700"',color)
    txt(36,535,'Hindsight takes the best exit separately at each lock. It cannot be played as one policy.',15,color='#485c71')
    return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 560" font-family="DejaVu Sans, sans-serif">\n<rect width="960" height="560" fill="#fff"/>\n'+'\n'.join(marks)+'\n</svg>\n'

def make(d):
    blind=list(series(d))
    for r,s in zip(blind,csv.DictReader((d/'blind/per_start.csv').open()),strict=True):
        for k in [1,6,10,14]:
            for col,v in [('first','stored'),('rank','ranked'),('best','best')]:
                assert r[f'{v}{k}']==int(s[f'{col}{k}'])
    (d/'curve.svg').write_text(chart(blind))
    old=[v for v in csv.DictReader((d/'data/contrast.csv').open()) if int(v['probed'])>1]
    out=[]
    for panel,group in [('old',old),('fresh',blind)]:
        for h in [6,10,14]:
            target=(100*h+155)//156
            for threshold in range(target-1,target+2):
                def hit(r,name):
                    return int(r[f'wide{h}'])+(0 if name=='wide'else int(r[f'{name}{h}']))>=threshold
                wins={k:sum(hit(r,k) for r in group)for k in ['wide','stored','ranked','best']}
                lost=sum(hit(r,'wide')and not hit(r,'best')for r in group)
                new=sum(not hit(r,'wide')and hit(r,'best')for r in group)
                out.append(dict(panel=panel,n=len(group),locks=h,need=threshold,**wins,lost=lost,gained=new))
    table(d/'pace.csv',out)
if __name__=='__main__':make(Path(sys.argv[1]))
