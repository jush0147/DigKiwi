"""Static illustration generated from the certified paths of game 09."""
from release import *
def draw(d):
    v=json.loads((d/'cases.json').read_bytes())
    p=R.read(DIR/'blind/policies.gz')
    _,word,moves,alt=next(r for r in dict(p)[9]if r[0]==4)
    assert moves[:7]==v['prefix'] and alt[:4]==moves[:4]
    o=tape(DIR/'blind',9)[10]['observation']
    h=job(o)[0]
    (a,*_), (b,*_)=check([(o,word,moves),(o,'',alt)])
    assert a[:4]==b[:4]
    xml=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 425" font-family="DejaVu Sans, sans-serif">',
         '<rect width="960" height="425" fill="#f5f7fb"/>']
    def text(x,y,s,n=15,color='#24354c',bold=0):
        xml.append(f'<text x="{x}" y="{y}" font-size="{n}" font-weight="{700 if bold else 400}" fill="{color}">{s}</text>')
    text(32,40,'Game 09     /     A one-lock delay changes every outcome',23,bold=1)
    text(32,69,'Goal     6 digs in 9 locks      ·      24 possible bag endings      ·      columns 0–9 from left',16)
    panels=[(a,4,'After lock 4','O to play, T in Hold','#21415d','2 digs   /   choice still open'),
            (b,5,'Swap to T and dig','Meet the 3-in-5 demand','#a13929','3 digs   /   0 of 24 possible'),
            (a,5,'Place O at columns 2–3','Wait one lock to dig','#006959','2 digs   /   24 of 24 possible')]
    for j,(steps,t,title,subtitle,ink,bottom) in enumerate(panels):
        x=36+310*j
        text(x,111,title,18,ink,1)
        text(x,136,subtitle,15)
        start=steps[3]['cap'];end=steps[t-1]['cap']
        digs=sum(r['digs']for r in steps[:t])
        for y in range(-3,4):
            row=end[y]if 0<=y<len(end) else 0 if y>=0 else 1023^(1<<int(h[digs-y-1]))
            for u in range(10):
                color='#e4eaf2'
                if row>>u&1:
                    color='#9aaac0' if y<0 else '#334d68' if y<len(start)and start[y]>>u&1 else ink
                if y<0 and not row>>u&1:color='#ffffff'
                xml.append(f'<rect x="{x+u*25}" y="{155+25*(3-y)}" width="24" height="24" rx="2" fill="{color}"/>')
            if y<0:text(x+258,173+25*(3-y),h[digs-y-1],14)
        text(x,362,bottom,16,ink,1)
    text(36,402,'Dark cells show the existing stack. Colored cells come from lock 5. Three garbage rows are shown.',15)
    (d/'decision.svg').write_text('\n'.join(xml+['</svg>'])+'\n')
if __name__=='__main__':draw(Path(sys.argv[1]))
