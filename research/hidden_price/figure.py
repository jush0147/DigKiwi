"""Draw the two vertical I placements before either refill."""
from pathlib import Path
import json,sys
from validate import shape
out=Path(sys.argv[1])
o=json.load(open(out/'case48.json'))['observation']
s=json.load(open(out/'sixth.json'))
a,b=s['roots'][0],s['roots'][2]
assert [a['x'],b['x']]==[0,9]
ink='#182C3A'
quiet='#4F6475'
bg='#F5F8F9'
teal='#087B74'
clay='#A84327'
def rect(x,y,w,h,color,rx=0):
    print(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{color}"/>')
def label(x,y,v,f=19,c=ink,weight=400,anchor='start'):
    print(f'<text x="{x}" y="{y}" font-size="{f}" font-weight="{weight}" fill="{c}" text-anchor="{anchor}">{v}</text>')
print('<svg xmlns="http://www.w3.org/2000/svg" xml:space="preserve" width="1000" height="556" viewBox="0 0 1000 556" font-family="DejaVu Sans, sans-serif" role="img" aria-labelledby="title desc">')
print('<title id="title">One more garbage line reverses the preferred placement</title>')
print('<desc id="desc">The vertical I on the left gives better chances to dig five lines by locks six and seven. The vertical I on the right is uniquely best for a sixth dig by lock seven.</desc>')
rect(0,0,1000,556,bg,14)
label(32,45,'One more line changes the best move',31,ink,700)
label(33,79,'Start 48   /   120 locks   /   36 lines left                  Hold  J       Current  I       Next  Z  O  L  S  J',18,quiet)
for v,left,c,name in [(a,36,teal,'Left wall'),(b,323,clay,'Right wall')]:
    label(left,131,name,22,c,700)
    label(left+250,131,'x = '+str(v['x']),18,quiet,400,'end')
    k=v['k']
    g=o['garbage_rows']
    y0=g+(k&31)-1
    masks=shape[k>>12,(k>>9)&3,(k>>5)&15]
    for y in range(10):
        r=o['rows'][y]
        m=masks[y-y0] if 0<=y-y0<len(masks)else 0
        assert not r&m
        for x in range(10):
            color=c if m>>x&1 else (ink if y>=g else '#92A5B5')if r>>x&1 else '#DEE7EC'
            rect(left+x*25,153+(9-y)*25,23,23,color,3)
    label(left,434,str(v['counts']['wonSix'])+' winning triples',18,c,700)
for j,(target,limit)in enumerate([(5,6),(5,7),(6,7)]):
    top=103+117*j
    rect(605,top,365,109,'#FFFFFF' if j<2 else '#F8EAE4',9)
    label(621,top+28,f'{target} digs by lock {limit}',19,ink,700)
    for i,(v,name,color)in enumerate([(a,'Left',teal),(b,'Right',clay)]):
        score=100*v['scores'][j]/s['unit']
        wins=v['scores'][j]>[b,a][i]['scores'][j]
        y=top+59+i*30
        label(621,y,name,17,color,700 if wins else 400)
        rect(682,y-13,165,12,'#E6E9EB',3)
        rect(682,y-13,round(score*165/(5 if j==2 else 50),2),12,color,3)
        label(953,y,f'{score:.2f}%',18,color,700 if wins else 400,'end')
rect(33,466,935,1,'#C7D4DC')
label(33,498,'Either move reveals which of the 486 possible piece and hole combinations occurred.',18)
label(33,529,'Rates use the rounded rejection law. Bar scales run to 50% for five digs and 5% for six.',17,quiet)
print('</svg>')
