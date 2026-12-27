"""Draw the fixed exchange. The boards illustrate one archived hole stream."""
from windows import *
from xml.sax.saxutils import escape

def make(dst):
    tr=stream('blind',24)[114:]
    root=tr[0][0]
    h=material(tr,2)[1]
    assert h[:3]=='817' and h[4]=='6' and holes(tr[2][0])=='17861525'
    assert cap(root)==[31,4] and cap(tr[1][0])==[127,100] and cap(tr[2][0])==[100]
    vals=list(csv.DictReader((dst/'twins.csv').open()))
    rates={k:sum(F(int(v['weight'])*int(v[k]),320*int(v['den'])) for v in vals if v['limit']=='6')
           for k in ['short','tall']}
    out=['<svg xmlns="http://www.w3.org/2000/svg" width="988" height="590" viewBox="0 0 988 590" role="img">',
         '<title>Swapping a dig and a setup changes when the fifth hole becomes public</title>']
    navy='#122b42';teal='#08675c';orange='#9c441e';dim='#436279'
    def box(x,y,w,h,fill,r=0):
        out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}"/>')
    def label(x,y,s,size=16,color=navy,bold=False):
        out.append(f'<text x="{x}" y="{y}" font-family="DejaVu Sans, sans-serif" font-size="{size}" font-weight="{700 if bold else 400}" fill="{color}">{escape(s)}</text>')
    def board(x,bottom,c,holes,colors=None,highlight=-1):
        height=18*(len(c)+len(holes))
        y=bottom-height
        box(x-2,y-2,184,height+4,navy,2)
        for j,r in enumerate(c[::-1]):
            for i in range(10):
                if r>>i&1:
                    color=(colors or {}).get((len(c)-1-j,i),'#3bd1b5')
                    box(x+i*18,y+j*18,17,17,color,1)
        y+=18*len(c)
        for j,p in enumerate(holes):
            for i in range(10):
                if str(i)!=p:box(x+i*18,y+j*18,17,17,'#a8bbca',1)
                elif j==highlight:label(x+i*18+3,y+j*18+14,'Y',14,'#ffd269',True)
    box(0,0,988,590,'#f5f8fb')
    label(24,38,'The same stack, a different view',26,navy,True)
    label(24,64,'After two locks both routes have dug one line, kept I in Hold and left the same three cells.',16)
    box(23,88,219,415,'#e6eef4',8)
    label(41,119,'At lock 114',19,navy,True)
    label(41,151,'Current O    Hold T')
    label(41,177,'Next   I L S J O')
    board(42,315,cap(root),h[:3])
    label(41,349,'3 garbage rows',16,dim)
    label(41,396,'Top holes',15,dim)
    label(41,425,'8  1  7  ?  Y',20,navy,True)
    label(41,466,'Y is still hidden.',16)
    for j in [0,1]:
        y=88+j*213
        box(257,y,708,202,'#e8f4f1' if j else '#f7ede6',8)
        col=teal if j else orange
        label(275,y+30,['T first','O first'][j],20,col,True)
        label(275,y+59,['Dig, then clear','Refill, then dig'][j],16)
        label(275,y+104,['Y still hidden','Y visible'][j],16,col,True)
        label(275,y+145,f"{float(rates[['short','tall'][j]])*100:.2f}%",27,col,True)
        label(275,y+174,'Five digs in eight',15,dim)
        if j==0:
            board(482,y+131,[927,4],h[1:4],{(0,i):'#cf97ff' for i in range(7,10)})
            board(752,y+131,[100],h[1:4])
            label(484,y+166,'After T',15)
            label(751,y+166,'After O     3 rows',15)
        else:
            board(482,y+200,cap(tr[1][0]),h[:9],{(r,i):'#ffcd51' for r in (0,1) for i in (5,6)},4)
            board(752,y+200,[100],h[1:9],highlight=3)
            label(751,y+24,'After T     8 rows',15)
        label(680,y+109,'→',29,dim,True)
    label(24,538,'Boards show one recorded hole stream. Y marks the fifth hole from the original top.',15,dim)
    label(24,565,'Rates average all legal continuations for each fixed two-lock order, with optimal play afterward.',15,dim)
    out.append('</svg>')
    (dst/'exchange.svg').write_text('\n'.join(out)+'\n')
if __name__=='__main__':make(Path(sys.argv[1]))
