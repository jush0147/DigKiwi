"""Native reachability and legal policy reconstruction for the extra reflected board."""
from direct import solve,Pool
from game import draws,json
from commands import advance,follow,run,pad

def main():
    case,result=json.load(open('target/reflected'))
    _,old,b,tape,bag,left=case
    paths=result[3]
    words=draws(bag,3)
    prefixes={int(row['tag']):row for row in map(json.loads,open('target/reflected_keys'))}
    t=case[0][-1]
    pay={}
    with Pool(3) as pool:
        for k in (727,737):
            ok=solve(pool,case,words,old+str(k))[8]
            expected=set()
            for j,(h,masks) in enumerate(paths):
                key=tuple((p,d,tuple(v)) for p,d,v in h)
                for w,mask in zip(words,masks):
                    pay[j,w,k]=int(mask or '0',16)>>k&1
                    if pay[j,w,k]:expected.add((key,w))
            assert ok==expected
            print('native agrees',k,len(ok),'history/word pairs')
    # Optimize full trees. Each node uses only the prefix of U,V,W revealed by then.
    def policy(routes,draws_left,d,ks):
        if d==3:
            best={w:max(routes,key=lambda r:sum(pay[r,w,k] for k in ks)) for w in draws_left}
            return sum(pay[r,w,k] for w,r in best.items() for k in ks),best
        actions={}
        for j in routes:actions.setdefault(str(paths[j][0][d]),[]).append(j)
        branches={}
        for w in draws_left:branches.setdefault(w[d],[]).append(w)
        options=[]
        for group in actions.values():
            answer={}
            score=0
            for ws in branches.values():
                a,sub=policy(group,ws,d+1,ks)
                score+=a
                answer.update(sub)
            options.append((score,answer))
        return max(options,key=lambda a:a[0])
    items=[]
    for ks,expected in [([727],13),([737],20),([727,737],23)]:
        score,plan=policy(range(len(paths)),words,0,ks)
        print('scores',ks,score,'routes',sorted(set(plan.values())))
        assert score==expected
        common={}
        for w in words:
            j=plan[w]
            hist=paths[j][0]
            seq=tape[1:]+w
            for k in ks:
                state=tape[0],9,tuple(b),0,old+str(k)
                keys=[]
                for n,(p,d,v) in enumerate(hist):
                    key,state=advance(seq,state,p,d,tuple(v))
                    assert common.setdefault((n,w[:n]),key)==key
                    keys.append(key)
                if not pay[j,w,k]:continue
                pats=['DDD'] if len(hist)==6 else ['DDD','PDDD','DPDD','DDPD']
                for pat in pats:
                    rest=follow(seq,state,pat)
                    if rest:break
                assert rest
                prefix=prefixes[k]
                pieces,holes=pad(prefix['pieces'][:t+7]+w,prefix['garbage'])
                tag=f'{len(ks)}.{k}.{w}.{j}'
                items.append(dict(tag=tag,keys=prefix['keys']+keys+rest,pieces=pieces,garbage=holes))
    traces=run(items)
    assert len(traces)==len(items)==56
    with open('target/reflected_scripts','w') as out:
        for item in items:
            tag=item['tag']
            _,k,w,j=tag.split('.')
            path=traces[tag]
            for n,(p,d,v) in enumerate(paths[int(j)][0],t):
                assert path[n][6]==p and path[n][8]==int(d)
                assert path[n+1][2]==v+[0]*(15-len(v))
            assert path[-1][0]==100-left+8 and len(path)<=t+10
            assert all(path[t+1+n][5][-1]==p for n,p in enumerate(w))
            print(json.dumps(item,separators=(',',':')),file=out)
    print('replays',len(items),'locks',sum(len(a['keys']) for a in items))

if __name__=='__main__':main()
