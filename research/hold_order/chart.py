"""Diagram from the actual stored masks. X=0 is the leftmost column."""
import json,sys
from xml.sax.saxutils import escape

sample=next(v for v in map(json.loads,open(sys.argv[1]))if v['i']==13 and v['t']==10 and v['h']=='Z')
totals=json.load(open(sys.argv[2]))['totals']
ink='#152c3e'
teal='#006f68'
muted='#425c70'
def rect(x,y,w,h,color,r=0):
    print(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{color}"/>')
def label(x,y,text,size=18,c=ink,b=400):
    print(f'<text x="{x}" y="{y}" font-size="{size}" fill="{c}" font-weight="{b}">{escape(str(text))}</text>')

print('<svg xmlns="http://www.w3.org/2000/svg" width="960" height="780" viewBox="0 0 960 780">')
print('<title>Six different exits and the value of delaying the reserve</title>')
print('<g font-family="DejaVu Sans, sans-serif">')
rect(0,0,960,780,'#f3f7fa')
label(26,40,'One start, six necessary exits',26,ink,700)
label(26,69,'Game 13 at lock 10  /  8 digs in 10 locks  /  Hold Z  /  next hole in column 3 from the left',17)
for j,v in enumerate(sample['catalog']):
    x,y=26+306*(j%3),89+169*(j//3)
    rect(x,y,294,157,'#ffffff',8)
    label(x+14,y+27,v['rep'],19,ink,700)
    _,g,*cap=v['end'].split(',')
    assert g=='6'and len(cap)<=4
    for k,mask in enumerate([1019]+list(map(int,cap))+[0]*(4-len(cap))):
        for col in range(10):
            bit=(mask>>col)&1
            color=('#8295a3' if bit else '#f6b433') if not k else (ink if bit else '#e8eff3')
            rect(x+14+col*15,y+105-15*k,14,14,color,1)
    label(x+180,y+61,str(len(v['extra']))+' / 7',22,teal,700)
    label(x+180,y+88,v['extra']or 'none',16,muted)
    label(x+14,y+142,'Next dig on lock 11',15,muted)
label(26,451,'Actual tail LIZJ can use ZILJ instead of ZLIJ. This opens four more next pieces.',18,teal,700)
rect(26,479,906,1,'#c2d3dc')
label(26,519,'All 35 feasible (window, Hold) pairs',24,ink,700)
label(26,548,'Successful next digs out of 5,880 conditional scenarios, after guaranteeing the first eight',17)
for j,(arm,title) in enumerate(zip(['tight','expanded','second','third','full'],
                        ['Canonical only','Reserve first','By slot 2','By slot 3','All four slots'])):
    y=567+34*j
    n=totals[arm]
    label(26,y+18,title,17)
    rect(207,y,635,22,'#dae5eb',3)
    rect(207,y,round(635*n/5880,2),22,muted if not j else teal,3)
    label(860,y+18,f'{n:,}',17,ink,700)
label(26,763,'Exploratory local tasks on 13 selected windows. These are not game win rates.',16,muted)
print('</g></svg>')
