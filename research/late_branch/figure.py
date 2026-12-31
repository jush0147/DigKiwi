"""Plot a constant set of games at equal dig counts."""
import csv,sys
from statistics import mean
from collections import defaultdict
from html import escape
values=defaultdict(dict)
for row in csv.DictReader(open(sys.argv[1])):
    values[int(row['relative'])][row['game']]=int(row['saved'])
marks=range(-3,9)
assert len(values[0])==51 and all(values[j].keys()==values[0].keys() for j in marks)
def label(x,y,s,size=15,anchor='start',color='#18344a',weight=400):
    print(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{anchor}">{escape(s)}</text>')
print('''<svg xmlns="http://www.w3.org/2000/svg" width="900" height="376" viewBox="0 0 900 376" font-family="Arial, sans-serif">
<title>Mean locks saved against Wide at equal dig counts, same 51 triggered games</title>
<desc>The rescue leads by 2.59 locks at dig 7 and trails by 3.10 at dig 8. The deficit persists through dig 15.</desc>
<rect width="900" height="376" fill="#f9fbfc"/>''')
label(30,35,'One extra dig reverses the lead',23,weight=700)
label(30,60,'Mean locks saved vs V2 Wide at the same garbage row  •  51 triggered games',16)
for i in range(-4,4):
    y=179-i*30
    print(f'<path d="M60 {y}H873" stroke="{("#a1b4bd" if i==0 else "#e1e8ec")}"/>')
    label(46,y+5,str(i),14,'end')
for i in marks:
    x=100+(i+3)*67
    v=mean(values[i].values())
    y=179-v*30
    color='#007367' if v>0 else '#b5432a'
    print(f'<rect x="{x-21}" y="{min(y,179):.2f}" width="42" height="{abs(y-179):.2f}" fill="{color}"/>')
    label(x,round(y)+(-8 if v>0 else 17),f'{v:+.2f}',15,'middle',color,700 if i in (0,1) else 400)
    label(x,324,str(i+7),16,'middle',weight=700 if i in (0,1) else 400)
label(460,356,'Digs since the original window opened',16,'middle')
print('</svg>')
