"""Draw the exact three-hole witness using the recorded row masks."""
import json
from pathlib import Path
steps=json.loads((Path(__file__).parent/'examples/five.json').read_bytes())
s=['<svg xmlns="http://www.w3.org/2000/svg" width="920" height="408" viewBox="0 0 920 408" role="img" aria-labelledby="title">',
   '<title id="title">Three holes 0 6 0. Four locks fail because O cannot fill two odd gaps. A five-lock replay clears the row with S.</title>',
   '<rect width="920" height="408" rx="15" fill="#101c30"/>']
def label(x,y,t,size=16,col='#f0f5ff',weight=500):
    s.append(f'<text x="{x}" y="{y}" fill="{col}" font-family="system-ui,sans-serif" font-size="{size}" font-weight="{weight}">{t}</text>')
colours=dict(L='#ffab56',J='#7fa7ff',O='#ffe075',S='#6ae0b7',T='#d58ef5')
def draw(x,y,line,mark=False,number=False):
    for j,p in enumerate(line):
        a=x+j*39
        if number:label(a+13,y-10,j,14,'#c3d3eb')
        color='#f48e99' if mark and p=='.' else '#35465f'
        s.append(f'<rect x="{a}" y="{y}" width="36" height="36" rx="4" fill="{colours.get(p,"#1c2c45")}" stroke="{color}"/>')
        if p!='.':label(a+12,y+24,p,17,'#101c30',750)
label(32,40,'Holes  0 → 6 → 0',24,weight=700)
label(592,39,'First bag   J   O   L   I   S   T   Z',18,'#cedbf2')
label(32,92,'Four locks fail',21,'#ffb3ba',700)
label(496,92,'Five locks work',21,'#79e9c6',700)
label(32,121,'After two digs, the bottom row needs O.')
label(496,121,'O and J prepare. L and S dig.')
draw(32,172,'LLL.JJJ...',True,True)
draw(496,172,'LLLOOSSJJJ',False,True)
assert sum(1<<i for i,c in enumerate('LLLOO..JJJ')if c!='.')==steps[2]['cap'][0]
assert steps[3]['cap']==[184]
draw(496,273,'...OOS.J..')
label(32,241,'Four empty cells in runs of 1 and 3.',16,'#ffb3ba')
label(32,277,'Every O slice spans two adjacent cells.')
label(32,303,'Column 0 stays blocked.')
label(496,241,'This row clears. The next row drops.',16,'#79e9c6')
label(496,339,'T can now dig at column 0.')
label(32,381,'Column numbers start at zero. Each strip shows one ordinary row above the garbage.',15,'#b0c0da')
print('\n'.join(s+['</svg>']))
