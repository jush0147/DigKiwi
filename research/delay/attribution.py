"""Keep geometry-only exclusions separate from the visible-lock upper model."""
from public7 import *

def summarize(folder):
    def read(name):
        with (folder/(name+'.csv')).open() as f:return list(csv.DictReader(f))
    cross=read('cross')
    assert len(cross)==49 and all(int(r['excluded']) for r in cross)
    tests={(int(r['i']),int(r['j'])) for r in cross}
    kinds=defaultdict(dict)
    for key in ('retro','tight'):
        for r in read(key):
            i,j=int(r['i']),int(r['j'])
            v=r['result']
            if key=='tight':assert kinds[i][j]=='unresolved'
            elif v=='excluded':assert any(i==z and (0<=a<=j or j==a==-1) for z,a in tests)
            kinds[i][j]=('geometry' if key=='retro' else 'motion') if v=='excluded' else v
    def combine(v):
        return 'excluded' if v in ('geometry','motion') else v
    rows=[]
    for i,v in kinds.items():
        assert set(v)==set(range(-1,8)) and v[7]=='geometry'
        name=['rolling','both']+[f'fix{j}' for j in range(1,8)]
        vals=[v[j] for j in range(-1,8)]
        assert 'unresolved' not in vals[:2]
        first=next(j for j,x in enumerate(vals) if combine(x)=='excluded')
        assert all(x!='witness' for x in vals[first:])
        rows.append(dict(i=i,**dict(zip(name,vals))))
    table(folder/'attribution.csv',rows)
    print('paired',Counter((x['both'],x['rolling']) for x in rows))
    print('independent geometry',sum(int(r['visits']) for r in cross))
    for j in range(-1,8):print(j,Counter(r[j] for r in kinds.values()))
if __name__=='__main__':summarize(Path(sys.argv[1]))
