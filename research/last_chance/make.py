from pathlib import Path
import json,sys
PATH=Path(__file__).resolve().parent
LIFE=PATH.parent/'lifeline'
sys.path.insert(0,str(LIFE))
from reference import poses,TYPES
def source(t,stop=159):
    src=json.loads((LIFE/'results/source.json').read_bytes())
    o=src['obs'][t-114]
    assert o['locked']==t
    h=src['h'][-o['remaining']:]
    q=src['q'][t-114:stop-114]
    a=o['rows'][o['garbage_rows']:]
    while a and not a[-1]:a.pop()
    assert len(q)==stop-t
    return 't'+str(t)+'_'+str(stop),o['hold'],a,h,q
def emit(group):
    for key,m in poses():print(*key,len(m),*m)
    for k,hold,a,h,q in group:
        print(k,len(q),len(h),TYPES.index(hold),len(a),*a,*h,*map(TYPES.index,q))
if __name__=='__main__':emit(source(*map(int,v.split('/')))for v in sys.argv[1:])

def panel():
    import gzip
    games={}
    for line in open(LIFE/'results/all.jsonl'):
        v=json.loads(line)
        i,t,L=v['i'],v['t'],v['L']
        if i not in games:
            with gzip.open(LIFE.parent/'return_path'/'blind'/f'{i:02}.jsonl.gz')as f:
                games[i]=[json.loads(row)for row in f]
        o=games[i][t]['observation']
        g=o['garbage_rows']
        assert o['locked']==t and g==o['remaining']
        q=o['current']+''.join(o['next'])+v['word']
        assert len(q)==L
        h=[(1023^a).bit_length()-1 for a in reversed(o['rows'][:g])]
        cap=o['rows'][g:]
        while cap and not cap[-1]:cap.pop()
        yield (f'w{i}_{t}_{L}',o['hold'],cap,h,q)
