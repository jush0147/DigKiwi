"""Reconstruct a legal open-loop prefix of 98 locks from #93, game index 52."""
import lzma,json,sys
from pathlib import Path
keys=dict(Left='l',Right='r',CW='>',CCW='<',Rot180='2',Hold='H',SD='v',HD='!')
def build():
    game=0
    tape={}
    holes={}
    commands=[]
    for line in lzma.open('../visible_bridges/fresh.xz'):
        item=json.loads(line)
        if 'status' in item:
            game+=1
            continue
        if game!=52:continue
        o=item['observation']
        t=o['locked']
        for i,p in enumerate([o['current']]+o['next']):
            assert tape.setdefault(t+int(o['hold'] is not None)+i,p)==p
        for i,r in enumerate(reversed(o['rows'][:o['garbage_rows']])):
            h=(1023^r).bit_length()-1
            assert r==1023^(1<<h)
            assert holes.setdefault(100-o['remaining']+i,h)==h
        if t==98:break
        commands.append(''.join(keys[c] for c in item['decision']['inputs']))
    assert len(commands)==98 and len(holes)==56 and len(tape)==105
    assert commands[-1]=='H2r!' and holes[50]==6
    assert [holes[i] for i in range(51,56)]==[2,6,9,4,8]
    old=''.join(tape[i] for i in range(105))
    assert old[98:]=='LOJSTIZ'
    for line in sys.stdin:
        u=json.loads(line)
        p=old[:98]+u['tape']
        h=[holes[i] for i in range(51)]+list(map(int,u['holes']))
        assert len(h)==56 and all(i!=j for i,j in zip(h,h[1:]))
        assert len(p)==105 and p[:2] not in ['SZ','ZS']
        assert all(set(p[i:i+7])==set('IJLOSTZ') for i in range(0,105,7))
        assert u['remaining']==49 and u['q']=='IJLOSTZ' and u['pile']==[8,0,0,0,0]
        print(json.dumps(dict(id=u['id'],pieces=p,holes=h,commands=commands),separators=(',',':')))
build()
