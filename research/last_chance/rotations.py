"""Normalized cell positions and inverse transitions from the deployment rules."""
from pathlib import Path
import json
rules=json.load(open(Path(__file__).resolve().parents[2]/'support/guideline.json'))['minos']
def prepare(p):
    m=rules[p]
    c=m['coords']
    poses=[]
    origins=[]
    for r in range(4):
        bottom=min(y for y,x in c)
        left=min(x for y,x in c)
        origins.append((bottom,left))
        poses.append(tuple(sorted((y-bottom,x-left)for y,x in c)))
        c=[(m['width']-1-x,y)for y,x in c]
    moves=[[]for _ in poses]
    for i,(y,x)in enumerate(origins):
        for dr in (1,3,2):
            r=(i+dr)%4
            v,w=origins[r]
            kicks=[(0,0)]if p=='O'else[(0,0),[(1,0),(0,1),(-1,0),(0,-1)][i]]if dr==2 else m['kicks'][('>'if dr==1 else'<')+str(r)]
            moves[r].append((i,[(dy+v-y,dx+w-x)for dy,dx in kicks]))
    return poses,moves

if __name__=='__main__':
    print('void setup(){')
    for j,p in enumerate('IOTSZJL'):
        poses,moves=prepare(p)
        for r,cells in enumerate(poses):
            masks=[sum(1<<x for y,x in cells if y==i)for i in range(1+max(y for y,x in cells))]
            print('P[%d][%d]={%d,%d,%d,{%s}};'%(j,r,10-max(x for y,x in cells),len(masks),poses.index(cells),','.join(map(str,masks))))
            for i,kicks in moves[r]:
                print('backs[%d][%d].push_back({%d,{%s}});'%(j,r,i,','.join('{%d,%d}'%kick for kick in kicks)))
    print('}')
