"""Construct an input word and a legal trajectory before the three-slot example."""
import lzma,json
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
        if game!=27:continue
        o=item['observation']
        t=o['locked']
        for i,p in enumerate([o['current']]+o['next']):
            assert tape.setdefault(t+int(o['hold'] is not None)+i,p)==p
        for i,r in enumerate(reversed(o['rows'][:o['garbage_rows']])):
            h=(1023^r).bit_length()-1
            assert r==1023^(1<<h)
            assert holes.setdefault(100-o['remaining']+i,h)==h
        if t==148:break
        commands.append(''.join(keys[c] for c in item['decision']['inputs']))
    assert len(commands)==148 and len(holes)==86 and len(tape)==155
    assert [holes[i] for i in range(81,86)]==[7,6,3,6,8]
    holes[84]=1
    assert all(holes[i-1]!=holes[i] for i in range(1,86))
    p=''.join(tape[i] for i in range(155))
    assert p[:2] not in ['SZ','ZS'] and p[-1]=='S'
    assert all(set(p[i:i+7])==set('IJLOSTZ') for i in range(0,154,7))
    return dict(pieces=p,holes=[holes[i] for i in range(86)],commands=commands)
print(json.dumps(build(),separators=(',',':')))
