"""Check actual histories, altered last holes, and independent direct values for the proposed codes."""
from score import *
from conflicts import transform
import subprocess,sys
sys.path.insert(0,'../multi_return')
from replay import prefix,pad,games,event,run

def check_inputs(rows):
    checks=locks=0
    ix={tuple(a[0]):(i,a) for i,a,r in rows}
    chosen={i:(j,case,res) for i,j,case,res in map(json.loads,open('target/altered'))}
    variants=[]
    for src,i,g in games():
        t=len(g)
        item=prefix(src,i,g,t-1,'whole')
        from replay import keys
        item['keys'].append(''.join(keys[k] for k in g[-1]['decision']['inputs']))
        path=run([item])['whole']
        assert path[-1][:2]==[100,0]
        locks+=t
        for j,r in enumerate(path[:-1]):
            obs=g[j]['observation']
            d,m,b,h,c,q,*_=r
            assert [100-d,m,h,c,q]==[obs[k] for k in ['remaining','garbage_rows','hold','current','next']]
            assert b==obs['rows'][m:m+15]+[0]*max(0,15-len(obs['rows'][m:]))
            if (src,i,j) not in ix:continue
            idx,a=ix[src,i,j]
            _,old,cap,tape,bag,left=a
            assert m==9 and left==100-d and path[j-1][1]==len(old) and event(path[j-1])=='Z'
            assert item['garbage'][d:d+len(old)]==old
            assert h+c+''.join(q)==tape and b==cap+[0]*(15-len(cap))
            assert bag==''.join(sorted(set('IJLOSTZ')-set(item['pieces'][j+7-j%7:j+7])))
            checks+=1
            if idx not in chosen:continue
            delta,case,res=chosen[idx]
            c=int(case[1][-1])
            assert old[:-1]==case[1][:-1] and c!=int(old[-1]) and a[2:]==case[2:]
            m,words,us,tr=data(case,res,'spare')
            pair=[transform(10*z,c) for z in [7,delta]]
            one,two=[value(tr,us,1<<k) for k in pair]
            joint=value(tr,us,union(1<<k for k in pair))
            assert one+two>joint
            print('variant',idx,case[1],pair,one,two,joint)
            assert json.loads(subprocess.check_output(['target/release/one-spare','audit'],
                   text=True,input=json.dumps(case)+'\n'))==res
            for k in pair:
                pieces,holes=pad(item['pieces'][:j+7],item['garbage'][:d]+case[1]+f'{k:02d}')
                point=dict(tag=f'{idx}.{k}',pieces=pieces,garbage=holes,keys=item['keys'][:j])
                actual=run([point])[point['tag']]
                assert actual[-1]==path[j][:6] and all(x[:5]+x[6:]==y[:5]+y[6:] for x,y in zip(actual[:-1],path[:j]))
                variants.append(point)
    assert checks==1842 and locks==41400 and len(variants)==4
    print('verified',checks,'roots and',locks,'locks')
    with open('target/variants','w') as f:
        for pt in variants:print(json.dumps(pt,separators=(',',':')),file=f)

def codes(rows):
    vals=list(csv.DictReader(open('target/values.csv')))
    tests=0
    for i,ff,chosen,k,labels in map(json.loads,open('target/menus')):
        m,words,us,tr=data(*rows[i][1:],'spare')
        goal=int(vals[i]['spare_live'])
        cells=[int(ff[j],16) for j in chosen]
        assert union(cells)==m
        for sets in [cells,[u<<(10*x) for x in range(10) for u in labels]]:
            done=tot=0
            for u in sets:
                z=(m&u)&~done
                done|=z
                if z:tot+=value(tr,us,z)
            assert done==m and tot==goal
            tests+=1
        for a,b in [(60,70),(70,90)]:
            x,y=[transform(p,int(rows[i][1][1][-1])) for p in (a,b)]
            assert value(tr,us,(1<<x)|(1<<y))==sum(value(tr,us,1<<j) for j in (x,y))
    print('optimal code values reproduced',tests)
if __name__=='__main__':
    rows=list(roots())
    check_inputs(rows)
    codes(rows)
