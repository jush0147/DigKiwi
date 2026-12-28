"""Check the actual q=8, tail=3 table on a case where future preview changes the route."""
from replay_cells import *
from itertools import permutations

def main():
    i=1561
    (src,num,t),old,b,tape,rem,left=cases[i]
    assert (t,old,tape,rem,left)==(102,'68482','ZJSIJLS','OTZ',48)
    table,d=next((t,d) for q,k,t,d in map(json.loads,open('target/ytables')) if (q,k)==(8,'3'))
    assert d['482']==0 and 768 in table[0]
    game=next(g for s,n,g in games() if (s,n)==(src,num))
    orig=prefix(src,num,game,t,'root')
    assert orig['garbage'][100-left:105-left]==old
    raw=list(read('paths'))[i][3]
    words=[''.join(p) for p in permutations(rem,2)]
    assert words==['OT','OZ','TO','TZ','ZO','ZT']
    def hits(j,w,p):
        return any(int(z,16)>>p&1 for z in raw[j][1][w])
    def scores(j):
        return [sum(hits(j,w,p) for w in range(6)) for p in (38,39)]
    attainable={(w,p) for w in range(6) for p in (38,39) if any(hits(j,w,p) for j in range(len(raw)))}
    assert len(attainable)==11 and (1,39) not in attainable
    # Even if U,V were known immediately, a fixed preparation phase loses.
    for w,p in sorted((w,p) for w in range(6) for p in (38,39)):
        alternatives=[j for j in range(len(raw)) if hits(j,w,p)]
        print('all successful old routes',words[w],p,alternatives)
        assert set(alternatives)<={13,24,41}
        if words[w]=='OT' and p==39:assert alternatives==[13,41]
        if words[w]=='ZO' and p==39:assert alternatives==[24]
    for j in (13,41):
        hist=raw[j][0]
        n,=[n for n,(_,d,_) in enumerate(hist) if not d]
        assert sum(a.bit_count() for a in hist[n][2])-sum(a.bit_count() for a in hist[n-1][2])==4
        print('route',j,'zero-clear at',n+1,'from garbage',9-n,'to 9')
    assert raw[13][1]==raw[41][1] and len(raw[24][0])==5
    for name,ids in [('early',[13,41]),('late',[24])]:
        possible={(w,p) for w,p in attainable if any(hits(j,w,p) for j in ids)}
        print(name,'oracle count',len(possible),'weighted',sum(2 if p==38 else 1 for w,p in possible))
    fixed=[scores(j) for j in range(len(raw))]
    print('old routes',len(raw),'best fixed count',max(map(sum,fixed)),'weighted',max(2*a+b for a,b in fixed))
    print('route 13',scores(13),'route 24',scores(24))
    assert raw[13][0][:3]==raw[24][0][:3]
    items=[]
    common={}
    weighted=0
    for w,p in sorted(attainable):
        # After the first three locks, branch only on the now visible first letter.
        j=24 if words[w][0]=='Z' else 13
        pair=str(p)
        hist,rows=raw[j]
        assert hits(j,w,p)
        weighted+=2 if p==38 else 1
        seq=tape[1:]+words[w]
        state=(tape[0],9,tuple(b),0,old+pair)
        keys=[]
        for n,(piece,d,v) in enumerate(hist):
            key,state=advance(seq,state,piece,d,tuple(v))
            decision=n,('' if n<3 else words[w][0])
            assert common.setdefault(decision,key)==key
            keys.append(key)
        pat=next(pat for z,pat in zip(rows[w],['DD','PDD','DPD']) if int(z,16)>>p&1)
        suffix=follow(seq,state,pat)
        assert suffix
        pieces,holes=pad(orig['pieces'][:t+7]+words[w],orig['garbage'][:105-left]+pair)
        tag=f'{words[w]}.{p}.{j}'
        items.append(dict(tag=tag,keys=orig['keys']+keys+suffix,pieces=pieces,garbage=holes))
    assert weighted==17
    replay=run(items)
    with open('target/branch_scripts','w') as out:
        for a in items:
            s,p,j=a['tag'].split('.')
            path=replay[a['tag']]
            assert path[t][:6]==[100-left,9,b+[0]*12,tape[0],tape[1],list(tape[2:])]
            assert path[t-1][1]==5 and event(path[t-1])=='Z'
            assert path[t+1][5][-1]==s[0] and path[t+2][5][-1]==s[1]
            for n,(piece,d,v) in enumerate(raw[int(j)][0],t):
                assert path[n][6]==piece and path[n][8]==int(d)
                assert path[n+1][2]==v+[0]*(15-len(v))
            st=''.join(map(event,path[t:-1]))
            assert st.count('D')==7 and st[-1]=='D' and len(st)<=8 and path[-1][0]==107-left
            if j=='13':
                assert st=='DDDZDDDD' and path[t+3][1]==6 and path[t+4][1]==9
            else:
                assert st=='DDDDDDCD'
            print(a['tag'],st,*a['keys'][t:])
            print(json.dumps(a,separators=(',',':')),file=out)
    print('weighted',weighted,'/ 18, replays',len(items),'locks',sum(len(a['keys']) for a in items))
if __name__=='__main__':main()
