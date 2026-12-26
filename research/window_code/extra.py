"""Extra single-context separations of the ten remaining pairs. Each condition has q at a bag boundary."""
from evaluate import *
import subprocess

# zero-based source root, old holes, hold+current+five before a, two labels x,y,q
jobs = [
    (1297,'397','ZTLZSOI','10L','10O'),
    (95,'6475','LJZSIOT','28L','28O'),
    (1297,'397','ZTLIZOS','28O','82J'),
    (1534,'748','SZTIOLJ','32J','32O'),
    (15,'4539','OLJISTZ','41J','41O'),
    (15,'4537','OLJITSZ','41L','41O'),
    (1225,'137','JLZTOIS','41L','41Z'),
    (95,'6415','LJTZSOI','41O','41Z'),
    (15,'4537','OLSZTJI','46I','46O'),
    (15,'4537','OLSIJTZ','97I','97O')]


def changed(roots):
    for idx,h,t,m,k in jobs:
        a=roots[idx]
        assert a['q']==P and a['tape'][:2]==t[:2] and sorted(a['tape'])==sorted(t)
        assert h[0]==a['holes'][0] and len(a['holes'])==len(h)
        assert all(u!=v for u,v in zip(h,h[1:]))
        new=dict(a,holes=h,tape=t)
        if (m,k)==('28O','82J'):
            # Also recorded at row 10327 of #183's short table.
            new.update(actual=[1,1,3,2,0,0,0,0,0],act='Hlll<!')
        yield idx,new,m,k


def scores(a,msg,mode):
    x,y,q=msg
    assert x!=y and x!=a['holes'][-1] and q in a['q']
    p=subprocess.run(['target/release/second-hole',mode,'2','quiet',x,y,q],
                     input=json.dumps(a),capture_output=True,text=True,check=True)
    result=json.loads(p.stdout)
    data=solve(a,result)
    v=table(data['data'][q])
    scores={b:s[int(x+y)] for b,s in v.items() if int(x+y) in s}
    return data['n'],scores,result


if __name__=='__main__':
    roots=list(map(json.loads,open('target/roots')))
    for j,(idx,a,m,k) in enumerate(changed(roots)):
        winners=[]
        for msg in (m,k):
            den,v,z=scores(a,msg,'lazy')
            n,t,w=scores(a,msg,'native')
            assert den==n and v==t and z['table']==w['table']
            winners.append({b for b,r in v.items() if r==max(v.values())})
            print(json.dumps([j,idx,msg,den,w['stats']['calls'],v],separators=(',',':')),flush=True)
        assert all(winners) and winners[0].isdisjoint(winners[1])
