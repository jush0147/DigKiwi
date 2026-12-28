"""Enumerate all Hold paths in one false negative after the third dig."""
from cert import moves,pad,run,pack,unpack
from bags import emit
import json

bag = 'IJLTZOS'
holes = '013574'


def extend(layer,t,p,x,swap):
    out = {}
    for b,keys in layer.items():
        for v,k in moves(b,9-t,int(x),p,False):
            out.setdefault(v,keys+[('H' if swap else '')+k])
    return out


def check():
    cases = []
    proofs = []
    for flags in range(64):
        w = emit(bag,flags)
        if not w:
            continue
        layer = {0:[]}
        for t in range(3):
            layer = extend(layer,t,w[t],holes[t],flags>>t&1)
        cols = {b:{x for x in range(10) if str(x)!=holes[2] and moves(
            b,6,x,w[3],False)} for b in layer}
        branches = []
        for b,keys in sorted(layer.items()):
            kept = not any(cols[b]<other for other in cols.values())
            tail = {b:keys}
            for t in range(3,6):
                tail = extend(tail,t,w[t],holes[t],flags>>t&1)
            assert not (kept and tail)
            branches.append([unpack(b),sorted(cols[b]),kept,len(tail)])
            pieces,garbage = pad(bag,holes)
            for v,way in tail.items():
                cases.append(dict(tag=f'{flags}.{b}.{v}',keys=way,pieces=pieces,garbage=garbage))
        proofs.append([flags,w,branches])
    assert cases
    paths = run(cases)
    for item in cases:
        flags,b,v = map(int,item['tag'].split('.'))
        path = paths[item['tag']]
        assert pack(path[3][2][:3]) == b and pack(path[6][2][:3]) == v
        assert all(row[8]==1 for row in path[:-1]) and path[-1][0]==6
        assert ''.join(row[6] for row in path[:-1])==emit(bag,flags)
        item['replay'] = path
    print(json.dumps(dict(bag=bag,holes=holes,options=proofs,solutions=cases),separators=(',',':')))


if __name__=='__main__':
    check()
