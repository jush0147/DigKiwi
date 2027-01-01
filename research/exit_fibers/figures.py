"""Original vector diagrams from the certificates and the registered panel."""
import json,sys,csv
from pathlib import Path
sys.path.insert(0,'../hidden_price')
from validate import shape
out=Path(sys.argv[1])
ink='#152F40'
blue='#1A536F'
gray='#506979'
muted='#B5C5CC'
green='#007969'
red='#AB4120'
pale='#F1F6F6'
def svg(h,title):
    print(f'<svg xmlns="http://www.w3.org/2000/svg" width="1050" height="{h}" viewBox="0 0 1050 {h}" font-family="DejaVu Sans, sans-serif" xml:space="preserve" role="img" aria-labelledby="title">')
    print(f'<title id="title">{title}</title>')
    rect(0,0,1050,h,pale,14)
def rect(x,y,w,h,fill,r=0):
    print(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}"/>')
def text(x,y,s,size=18,color=ink,bold=False,anchor='start'):
    print(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{700 if bold else 400}" text-anchor="{anchor}">{s}</text>')
def five():
    data=json.load(open(out/'construction.json'))[0]
    svg(352,'Five different exits on the same J and O')
    text(29,44,'One final J, five incompatible routes',30,ink,True)
    text(30,79,'After six locks     /     Current J     /     Hold O     /     Green shows the winning placement',18,gray)
    for i,z in enumerate(data['exits']):
        s,m=z['s'],z['code']
        x=30+i*201
        text(x+93,125,f'Hole {s}',21,green,True,'middle')
        rows=[1023^(1<<s)]+z['cap']
        piece=shape[m>>12,(m>>9)&3,(m>>5)&15]
        assert m&31==0
        for h in range(4):
            cells=piece[h]if h<len(piece)else 0
            assert not rows[h]&cells
            for j in range(10):
                col=green if cells>>j&1 else (ink if h else muted)if rows[h]>>j&1 else '#DFE8EB'
                rect(x+19*j,148+19*(3-h),17,17,col,2)
        for j in range(10):
            text(x+19*j+8,243,j,13,green if j==s else gray,j==s,'middle')
        text(x+93,275,' '.join(z['types'][:-1]),17,ink,True,'middle')
    rect(30,295,990,1,'#CDDADD')
    text(30,328,'Only one of columns 2, 4, 6, 7 and 8 is open on the bottom ordinary row of each board.',18)
    print('</svg>')
def panel():
    z=json.load(open(out/'summary.json'))
    a=list(csv.DictReader(open(out/'pairs.csv')))
    assert len(a)==45
    svg(468,'Adaptive questions versus a fixed encoding')
    text(28,43,'Which hole positions can share a label?',30,ink,True)
    text(29,79,'Each cell counts starts where merging just those two columns costs a local opportunity.',18,gray)
    tab={(int(v['left']),int(v['right'])):int(v['starts'])for v in a}
    high=max(tab.values())
    for j in range(10):
        text(76+j*34,117,str(j),14,gray,True,'middle')
        text(38,144+j*32,str(j),14,gray,True,'middle')
        for k in range(10):
            count=tab.get((k,j))
            if count is None:continue
            x,y=60+k*34,123+j*32
            c=count/high
            rgb=[round(b*(1-c)+d*c)for b,d in zip((227,241,239),(0,106,94))]
            rect(x,y,32,30,'#%02x%02x%02x'%tuple(rgb),3)
            text(x+16,y+20,str(count),14,'white' if c>.60 else ink,True,'middle')
    text(439,129,'Value of seeing the second hole early',22,ink,True)
    text(440,157,'Share recovered versus delaying it until the first hole is dug',15,gray)
    for j,(k,name)in enumerate([('half','Fixed middle split'),('fit','Fixed learned split'),('cut','Adaptive threshold'),('k2','Adaptive yes/no'),('k3','Adaptive 3 labels'),('k4','Adaptive 4 labels')]):
        y=181+39*j
        val=z['rates'][k]['recovered']
        text(440,y+16,name,16,ink,k=='k2')
        rect(645,y,257,19,'#D7E4E7',4)
        rect(645,y,round(257*val,2),19,green if j>=2 else blue,4)
        text(1010,y+16,f'{val:.2%}',17,ink,True,'end')
    text(440,437,'192 starts   /   3,240 windows   /   local probabilities only',16,gray)
    print('</svg>')
for filename,render in [('five',five),('panel',panel)]:
    with (out/(filename+'.svg')).open('w')as f:
        old=sys.stdout
        sys.stdout=f
        render()
        sys.stdout=old
