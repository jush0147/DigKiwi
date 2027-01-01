"""Show each landing just before its line clear, with no hidden S drawn."""
import json,sys
from pathlib import Path
sys.path.insert(0,'../hidden_price')
from validate import shape
folder=Path(sys.argv[1])
case=json.load(open(folder/'ex5.json'))
o=case['o']
ex=json.load(open(folder/'examples.json'))[0]
ink='#153247'
muted='#45647A'
teal='#00796B'
gold='#AD5407'
def rect(x,y,w,h,c,r=2):
    print(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{c}" rx="{r}"/>')
def label(x,y,s,size=17,c=ink,bold=False,anchor='start'):
    print(f'<text x="{x}" y="{y}" font-size="{size}" fill="{c}" text-anchor="{anchor}" font-weight="{700 if bold else 400}">{s}</text>')
def landing(key):
    p,r,x,y=key>>12,key>>9&3,key>>5&15,(key&31)-1
    return {j+3+y:m for j,m in enumerate(shape[p,r,x])}
def show(x,cap,key,color,title,line):
    label(x,104,title,20,color,True)
    label(x,130,line,16,muted)
    m=landing(key)
    for i in range(8):
        row=cap[i]if i<len(cap)else 0
        assert not m.get(i,0)&row
        for j in range(10):
            c=color if m.get(i,0)>>j&1 else ('#A8BFCA'if i<3 else ink) if row>>j&1 else '#DFE9ED'
            rect(x+j*27,149+(7-i)*27,25,25,c)
    for j in range(10):label(x+j*27+12,384,j,14,muted,False,'middle')
print('<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="497" viewBox="0 0 1000 497" font-family="DejaVu Sans, sans-serif" role="img" aria-labelledby="head">')
print('<title id="head">The same first I, then two different moves after hole 3 is revealed</title>')
rect(0,0,1000,497,'#F3F7F9',15)
label(30,37,'When does the player need to know the deadline?',27,ink,True)
label(30,67,'Start 5 after 103 locks. Dig five rows. Colored cells show the landing before lines clear.',18,muted)
show(30,o['rows'],576,'#3457A0','Both budgets','Move 1   ·   Play the I')
a=o['rows'][:]
for i,m in landing(576).items():a[i]|=m
assert a[2]==1023
a=[1023^(1<<3)]+[x for x in a if x!=1023]
show(364,a,12800,teal,'Five locks','Move 2   ·   Swap to S')
show(698,a,4164,gold,'Six locks','Move 2   ·   Play the O')
label(30,425,'After move 1, R appears',18,ink,True)
label(30,454,'in column 3. S is hidden.',17,muted)
for x,k,j,c in [(364,12800,0,teal),(698,4164,1,gold)]:
    label(x,425,'Reachable positions of S',17,ink,True)
    for h in range(10):
        hit=h in ex['R3'][str(k)][j]
        rect(x+27*h,441,25,28,c if hit else '#DFE9ED')
        label(x+27*h+12,461,'×'if h==3 else h,16,'white'if hit else muted,hit,'middle')
print('</svg>')
