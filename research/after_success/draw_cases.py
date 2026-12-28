"""Small reproducible diagrams from the two enumerated cases."""
import json,sys
from pathlib import Path
d=Path(sys.argv[1])
ink='#14283d'
muted='#455f73'
purple='#724bba'
green='#007567'
blue='#285da4'
red='#b93138'
def begin(w,h,title):
    global parts
    parts=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img">',
           f'<title>{title}</title>','<g font-family="DejaVu Sans,sans-serif">']
    box(0,0,w,h,'#f6f9fb')
    label(30,42,title,27,ink,700)
def box(x,y,w,h,c,r=3):
    parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{c}"/>')
def label(x,y,s,size=16,c=ink,bold=400,align='start'):
    parts.append(f'<text x="{x}" y="{y}" fill="{c}" font-size="{size}" font-weight="{bold}" text-anchor="{align}">{s}</text>')
def close(f):
    parts.append('</g></svg>')
    (d/f).write_text('\n'.join(parts)+'\n')
def board(x,top,a,g,next_holes=(),target=False):
    for j in range(10):label(x+12+j*24,top-8,str(j),14,muted,500,'middle')
    for t,mask in enumerate(a):
        for j in range(10):
            c=('#95a9be' if t>=g else ink) if mask>>j&1 else '#e0e8f0'
            if t>=g and j==next_holes[t-g]:c='#ffda73'
            if target and t<2 and mask>>j&1:c=purple
            if target and 3<=t<=5 and [32,48,16][t-3]>>j&1:
                assert not (mask>>j&1)
                c='#de6761'
            box(x+j*24,top+t*24,22,22,c)
def first():
    c=json.loads((d/'blind/check11.json').read_bytes())
    # Apply the four common normalized placements in both orders.
    def play(seq):
        a=[892]
        g=5
        for k,_ in seq[:4]:
            y=int(k.split('/')[-1])
            piece={'6/1/0/0':[3,1,1],'0/1/7/-1':[128]*4,
                   '0/1/1/-1':[2]*4,'5/2/2/-1':[16,28]}[k]
            for j,x in enumerate(piece):
                if j+y<0:continue
                if j+y==len(a):a.append(0)
                assert a[j+y]&x==0
                a[j+y]|=x
            g=max(g-1,3) if y<0 else g if 1023 in a else 9
            a=[v for v in a if v!=1023]
        return a,g
    cap,h=play(c['all'][0]['path'])
    assert (cap,h)==([159,131,2],6) and play(c['all'][4]['path'])==(cap,3)
    begin(1040,479,'The same cap, one extra piece of information')
    label(30,77,'Blind game 11    /    After four locks    /    Hold T    /    Current Z    /    First new hole at 3',18,muted)
    for i,(x,title,holes) in enumerate([(30,'L then I',[8,5,3,6]),(328,'I then L',[8,5,3])]):
        label(x,123,title,21,ink,700)
        board(x,167,cap[::-1]+[1023^1<<v for v in holes],3,holes)
        if i:
            box(x,311,238,22,'#e0e8f0')
            label(x+119,327,'not yet visible',14,ink,600,'middle')
        label(x,365,'S is visible at 6' if not i else 'S is still unknown',17,green if not i else red,700)
        label(x,406,'30 / 567' if not i else '20 / 567',26,ink,700)
    label(625,124,'Move 5',21,ink,700)
    label(625,157,'If the next new hole S is visible,',17)
    label(625,182,'one bit is enough for this choice.',17)
    label(625,225,'S at 6 or 8',18,blue,700)
    label(815,225,'Play Z before T',18,blue,700)
    label(625,261,'Other columns',18,purple,700)
    label(815,261,'Play T before Z',18,purple,700)
    label(625,316,'Both orders preserve the same 126',17)
    label(625,342,'first-hole wins. Counts at left cover',17)
    label(625,368,'all legal draws and hole pairs.',17)
    label(30,453,'Gold squares mark holes. The left stack continues two more rows below the crop. Columns start at zero.',16,muted)
    close('early.svg')
def second():
    c=json.loads((d/'dev/motion.json').read_bytes())
    begin(1040,429,'One Z target, three different approaches')
    label(30,78,'Development game 37    /    Hold O    /    17 ordinary cells    /    The same bottom three ordinary rows',17,muted)
    for z,x,name,col in zip(c['summary'],[30,382,732],['T clockwise','T half-turn','T counterclockwise'],[green,red,green]):
        a=z['example']['cap']
        label(x,127,name,19,ink,700)
        board(x,169,(a+[0]*(5-len(a)))[::-1]+[1007],5,[4],True)
        test=z['example']['tests'][0]
        label(x,350,' → '.join(test['keys']) if test['keys'] else 'Unreachable',19,col,700)
    label(30,399,'Red marks the target Z. Purple marks the cells above the three matching rows. Only the top garbage row is shown.',15,muted)
    close('motion.svg')
first()
second()
