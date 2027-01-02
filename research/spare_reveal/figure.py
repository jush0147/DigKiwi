"""Two mutually exclusive legal preparations before a lossy signal is observed."""
import json,sys
from pathlib import Path
from forward import expand
from validate import shape
root=Path(sys.argv[1])
z=json.load(open(root/'ex126.json'))
o=z['o']
def add(rows,k):
    a=rows[:]
    p,r,x,y=k>>12,k>>9&3,k>>5&15,(k&31)-1
    for j,m in enumerate(shape[p,r,x],3+y):
        assert not a[j]&m
        a[j]|=m
    return a
first=add(o['rows'],12800)
assert first[2]==1023
board=[1023^(1<<7)]+[v for v in first if v!=1023]
navy,muted,blue,teal,rust='#112F46','#496275','#2265BD','#006B5C','#A03B19'
def rect(x,y,w,h,c,r=3):
    print(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{c}"/>')
def label(x,y,s,n=17,color=navy,bold=0,anchor='start'):
    print(f'<text x="{x}" y="{y}" font-size="{n}" text-anchor="{anchor}" fill="{color}" font-weight="{700 if bold else 400}">{s}</text>')
print('<svg xmlns="http://www.w3.org/2000/svg" width="1100" height="610" viewBox="0 0 1100 610" font-family="DejaVu Sans,sans-serif" role="img" aria-labelledby="t">')
print('<title id="t">Each pair can be merged, but merging both loses one successful continuation</title>')
rect(0,0,1100,610,'#EFF4F7',16)
label(32,44,'Two safe merges can conflict',31,navy,1)
label(32,79,'After the S piece digs, the first new hole is at 7. Choose a J placement before seeing the next hole.',19,muted)
label(32,108,'Each panel shows the J just before lock. One more dig will reveal the exact column in either model.',17,muted)
for x,key,name,signal,conflict,ok in [(26,20995,'Left','8','6 + 8','1 + 3'),(558,21250,'Right','1','1 + 3','6 + 8')]:
    rect(x,132,516,338,'white',14)
    label(x+19,168,name+' J',23,navy,1)
    b=add(board,key)
    for j in range(10):
        for i in range(8):
            color=blue if (b[i]^board[i])>>j&1 else ('#9BAEBA' if i<3 else navy)if board[i]>>j&1 else '#E7EFF3'
            rect(x+20+24*j,191+(7-i)*24,22,22,color)
        label(x+31+24*j,404,j,15,muted,0,'middle')
    label(x+281,208,'Next dig can win on',17,navy,1)
    label(x+281,244,'I     '+('5, 8' if signal=='8' else '1, 5'),20,blue,1)
    label(x+281,275,'L    3, 5, 6',20,blue,1)
    label(x+281,320,'Merge '+ok,17,teal,1)
    label(x+281,344,'Full coverage retained',16,muted)
    label(x+281,379,'Merge '+conflict,17,rust,1)
    label(x+281,403,'No single reply works',16,muted)
    label(x+19,449,'Column '+signal+' needs I. Columns 3 and 6 need L.',18,navy,1)
label(32,512,'Merge both pairs and neither preparation preserves all winning cases.',22,navy,1)
label(32,549,'Optimal probability at the original board falls from 32/64 to 31/64. All other moves were checked.',18,muted)
label(32,583,'DigKiwi   /   #441  •  start 126  •  83 locks   /   zero-based columns   /   local target of five digs in six locks',15,muted)
print('</svg>')
