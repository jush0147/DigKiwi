"""Tabulate post-trial competing deadlines and check the constructive side."""
from validate import games,verify,Counter,TYPES
import json,sys
def run(filename):
    f=iter(map(json.loads,open(filename)))
    stats=Counter()
    both=[]
    for i,s,tr,end,data in games():
        for b in data['jobs']:
            if not b['at']:continue
            stats['vetoes']+=1
            c=b['calls'][-1]
            L,D,t=c['L'],c['D'],c['t']
            o=tr[t]['observation']
            if L>4 or D+1>o['garbage_rows'] or tr[t]['decision']['action']!='play':continue
            x=next(f)
            assert (i,t,L,D)==tuple(x[k]for k in ('i','t','L','D'))
            stats['eligible']+=1
            k=('both'if x['r']else 'wideOnly')if x['w']else('rescueOnly'if x['r']else 'neither')
            stats[k]+=1
            if x['actual']:stats[k+'Observed']+=1
            if k=='wideOnly':
                stats['blockedEvenRelaxed']+=int(not x['loose'])
                both.append([i,t,L,D,x['actual'],x['loose']])
            for m in 'wr':
                if not x[m]:continue
                r=x[m]
                codes=[p*4096+rot*512+col*32+y+1 for p,rot,col,y in r['path']]
                assert len(codes)<=L+2
                q=o['current']+''.join(o['next'])+TYPES
                assert (sum(y==-1 for p,rot,col,y in r['path'][:L])>=D)==(m=='r')
                stats['locks']+=verify(o,q,r['keys'],codes,D+1)
    assert next(f,None)is None
    print(json.dumps(dict(counts=stats,wideOnly=both),indent=2))
if __name__=='__main__':run(sys.argv[1])
