"""Follow up all observed gaps for no_cover, no_double or oracle and include four selected cases."""
from audit import *
from collections import defaultdict
def select():
    idx={i for i,r in enumerate(csv.DictReader(open('points.csv'))) if r['all']!=r['no_double'] or r['all']!=r['no_cover'] or r['all']!=r['oracle']}|{236,1602,1574,1838}
    with open('target/alt','w') as f:
        for l in open('target/options'):
            if json.loads(l)['idx'] in idx:f.write(l)
    print('selected',len(idx))
def values():
    out=[]
    for a,z,u in zip_longest(*map(read,['alt','alt.full','alt.free'])):
        v=get(a,z)
        upper=get(a,u)
        assert keys(z)<=keys(u)
        out.append(dict(idx=a['idx'],act=a['act'],observed=int(a['observed']),**v,
                        **{'hi_'+k:upper[k] for k in policies+extra}))
    with open('target/alternatives.csv','w') as f:dump(f,out)
def summary(path='target/alternatives.csv'):
    data=defaultdict(list)
    for r in csv.DictReader(open(path)):data[int(r['idx'])].append(r)
    obs=list(csv.DictReader(open('points.csv')))
    for i,v in data.items():
        a,=[r for r in v if int(r['observed'])]
        assert all(obs[i][p]==a[p] for p in policies+extra+['den','id'])
    for p in ['no_double','no_cover','split','no_block','early_r','early_s','both','oracle']:
        bigger=upper=0
        rows=[]
        for i,v in data.items():
            if p in ['no_double','no_cover'] and obs[i]['all']==obs[i][p]: continue
            if p in extra and obs[i]['all']==obs[i]['oracle']: continue
            best=lambda p:max(int(x[p]) for x in v)
            yes=best('all')!=best(p)
            bigger+=yes
            if best('all')>best('hi_'+p):upper+=1
            if yes:
                rows.append((best('all')-best('hi_'+p),i,best('all'),best(p),best('hi_'+p),v[0]['den'],
                            [r['act'] for r in v if int(r['all'])==best('all')][:3]))
        print(p,bigger,upper,sorted(rows,reverse=True)[:5])
if __name__=='__main__':
    if sys.argv[1]=='select':select()
    elif sys.argv[1]=='run':values();summary()
    else:summary()
