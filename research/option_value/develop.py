"""Prior archive counts. Never reuse them in prospective inference."""
from panel import HERE,ROOT,Path,recover,archived,eligible,sys,json,gzip,csv
from menu import choose
from collections import Counter

def scan(path):
    tables=recover(path/'masks.gz')
    c=Counter()
    first=[]
    with (path/'cases.csv').open('w') as f:
        out=csv.writer(f,lineterminator='\n')
        out.writerow('i t a b A B gain matched reverse fixed_A fixed_B global_fixed used'.split())
        for i,tape in enumerate(archived()):
            used=False
            c['games']+=1
            for o in tape:
                if not eligible(o):continue
                c['eligible']+=1
                t=o['locked']
                raw=tables.get((i,t),{})
                if not raw:continue
                c['possible']+=1
                if any(a!=b for a,b in raw.values()):c['gap']+=1
                m=choose(o,raw)
                if not m:continue
                c['menus']+=1
                out.writerow([i,t,*m['prefix'],*m['options'],m['gain'],m['matched'],m['reverse'],
                             *map(sum,m['counts']),m['global_fixed'],int(not used)])
                if not used:
                    first.append([i,t,m])
                    used=True
                    c['first']+=1
                    c['beats_global_fixed']+=m['matched']>m['global_fixed']
                    c['ties_global_fixed']+=m['matched']==m['global_fixed']
                    c['fixed_A']+=sum(m['counts'][0])
                    c['fixed_B']+=sum(m['counts'][1])
                    for j in ('matched','reverse','global_fixed','gain'):c[j]+=m[j]
    print(c)
    (path/'summary.json').write_text(json.dumps(c,indent=2)+'\n')

if __name__=='__main__':scan(Path(sys.argv[1]))
