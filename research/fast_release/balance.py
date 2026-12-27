"""Exploratory decomposition. The registered outcomes are never modified."""
from jobs9 import *
from release import check,csv,table,suffix,pool,json
from statistics import mean

def study(b,d):
    d.mkdir(parents=True,exist_ok=True)
    s=HERE/'blind'
    ref=list(csv.DictReader((s/'release.csv').open()))
    events=R.read(s/'events.gz')
    records=[];paths=[];cases=[];indexes={};trace=[]
    it=iter((b/'balance.txt').read_text().splitlines())
    for i,original in R.read(s/'winning.gz'):
        o=tape(s,i)[events[i]['t']]['observation']
        possible=set(suffix(pool(o),3))
        groups=[original,[],[],[],[]]
        for line in it:
            if line.startswith('@'):break
            z,_,tail=line.partition(' /')
            tag,arm,word,*moves=z.split()
            assert tag=='W' and arm in ('0','7','1','2') and not tail
            groups[1+('0','7','1','2').index(arm)].append([0,word,moves,[]])
        n,c,w,l,h,a1,a2,uw,ul,uh,u1,u2,nodes=map(int,line.split()[1:])
        assert (w,l,h,a1,a2)==(uw,ul,uh,u1,u2)
        assert int(ref[i]['lo0'])==w and len(possible)==n and w>=h>=a1>=a2>=l
        assert c==sum(x.bit_count()for x in o['rows'][o['garbage_rows']:])
        rec=dict(i=i,n=n,initial=c,win=w,tie=l,hard=h,one=a1,two=a2,nodes=nodes)
        records.append(rec)
        paths.append((i,groups[1:]))
        for a,lines in enumerate(groups):
            seen={};keys=[]
            assert len(lines)==[w,w,h,a1,a2][a]
            assert {x[1]for x in lines}<=possible and len({x[1]for x in lines})==len(lines)
            for _,word,moves,_ in lines:
                assert 6<=len(moves)<=9
                for t,m in enumerate(moves):
                    key=t,word[:min(3,t)]
                    assert seen.setdefault(key,m)==m
                extra=word[:len(moves)-6]
                key=i,extra,tuple(moves)
                if key not in indexes:
                    indexes[key]=len(cases)
                    cases.append((o,extra,moves))
                keys.append(indexes[key])
            trace.append((rec,a,keys))
    assert next(it,None)is None
    assert len(records)==len(inputs(s,s))
    verified=[]
    for start in range(0,len(cases),192):
        batch=cases[start:start+192]
        for (o,word,moves),(steps,g,h) in zip(batch,check(batch),strict=True):
            assert len(steps)==len(moves) and steps[-1]['digs']==1 and sum(z['digs']for z in steps)==6
            before=sum(x.bit_count()for x in o['rows'][o['garbage_rows']:])
            cells=sum(x.bit_count()for x in steps[-1]['cap'])
            loss=before+4*len(moves)-6-cells
            assert loss>=0 and loss%10==0
            verified.append([cells,[z['keys']for z in steps]])
    for rec,a,ids in trace:
        clean=sum(verified[j][0]<=rec['initial'] for j in ids)
        if a==0:
            rec['original']=clean
            assert clean<=rec['tie']
        else:assert clean==rec[['original','tie','hard','one','two'][a]]
    R.write(d/'alternative.gz',paths)
    R.write(d/'terminations.gz',[[*k,*verified[j]]for k,j in indexes.items()])
    table(d/'balance.csv',records)
    positive=[z for z in records if z['win']]
    res=dict(eligible=len(records),positive=len(positive),paths=len(verified),
             locks=sum(len(z[1]) for z in verified),
             tie_improved=sum(z['tie']>z['original'] for z in positive),
             unavoidable=sum(z['win']>z['tie'] for z in positive),
             all_dirty=sum(not z['tie'] for z in positive),
             no_clean=sum(not z['hard'] for z in positive),
             more_if_hard=sum(z['hard']>z['tie'] for z in positive),
             means={k:mean(z[k]/z['n']for z in records)for k in ['win','original','tie','hard','one','two']})
    (d/'balance.json').write_text(json.dumps(res,indent=1)+'\n')
    print(res)
if __name__=='__main__':study(*map(Path,sys.argv[1:3]))
