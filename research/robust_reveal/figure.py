"""Use the exact examples and label restrictions in the diagram."""
from pathlib import Path
import sys,json
z=json.load(open(Path(sys.argv[1])/'examples.json'))[0]
assert z['i']==99 and z['loose']['plan']=='0000010000'and z['both']['plan']=='0000012000'
ink,muted,teal,red,blue='#132F45','#466479','#006C63','#AC421D','#275BAB'
def rect(x,y,w,h,c,r=8):
    print(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{c}"/>')
def text(x,y,s,n=18,c=ink,b=0,a='start'):
    print(f'<text x="{x}" y="{y}" font-size="{n}" font-weight="{700 if b else 400}" text-anchor="{a}" fill="{c}">{s}</text>')
def edge(x,y,u,v,c):
    print(f'<path d="M{x} {y} L{u} {v}" stroke="{c}" stroke-width="4"/>')
def triangle(x,dual):
    y=216
    pos={2:(x+92,y+112),5:(x+196,y-16),6:(x+300,y+112)}
    for a,b in z['forbidden']:
        if (a,b)==(2,6) and not dual:continue
        edge(*pos[a],*pos[b],red if (a,b)==(2,6)else muted)
    for k,(u,v)in pos.items():
        c=red if dual and k==6 else blue if k==5 else teal
        print(f'<circle cx="{u}" cy="{v}" r="28" fill="{c}"/>')
        text(u,v+8,k,23,'white',1,'middle')
    text(x+196,393,'Three labels required' if dual else 'Two labels suffice',20,red if dual else teal,1,'middle')

print('<svg xmlns="http://www.w3.org/2000/svg" width="1040" height="688" viewBox="0 0 1040 688" font-family="DejaVu Sans,sans-serif" role="img" aria-labelledby="title">')
print('<title id="title">Requiring tight successes forces columns two and six to be distinguished</title>')
rect(0,0,1040,688,'#EFF4F7',18)
text(34,49,'One earlier deadline forces a third label',31,ink,1)
text(34,84,'An edge means the two columns of the second hole must receive different early labels.',19,muted)
for x,dual in [(32,False),(531,True)]:
    rect(x,112,477,306,'white',14)
    text(x+238,151,'7 digs in 7 or 8 locks' if dual else '7 digs in 8 locks',22,ink,1,'middle')
    triangle(x+42,dual)
text(36,459,'Three tests for the same board',22,ink,1)
text(36,490,'Each row asks one policy to win all three continuations. The extra queue letters are S then O.',17,muted)
for j,(x,t) in enumerate(zip([39,260,480,701],['Merge columns','First target','Second target','Third target'])):
    text(x,525,t,16,muted,1)
for j,tr in enumerate(z['triples']):
    y=555+32*j
    a,b=tr['merge']
    c=red if (a,b)==(2,6)else ink
    text(39,y,f'{a} and {b}',18,c,1)
    for x,(w,r,s,e)in zip([260,480,701],tr['required']):
        text(x,y,f'({r}, {s}) in {8-e} locks',18,red if e else ink,e)
text(36,663,'Pairs show (first hole, second hole), zero-based. Each merge loses one target. Start 99 after 152 locks.',16,muted)
print('</svg>')
