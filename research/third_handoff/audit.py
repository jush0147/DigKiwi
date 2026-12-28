"""Check rule sizes by a separate partition test and score selected shared rules on the route tensor."""
from cells import *
from collections import defaultdict

def impossible(mask,k):
    @cache
    def can(left,t):
        if not left:return True
        if not t:return False
        b=left&-left
        other=left^b
        z=other
        while True:
            if mask>>(b|z)&1 and can(other^z,t-1):return True
            if not z:return False
            z=(z-1)&other
    return not can(1023,k)

def key(i,h,ctx,scope,mode):
    stem=str(i) if scope=='root' else h[-int(scope):] if scope!='0' else ''
    return (stem,(-1,ctx//10,ctx%10,ctx)[mode])

def main():
    cases=list(read('input'))
    raw=list(map(json.loads,open('target/contexts')))
    rules=defaultdict(dict)
    for j,scope,mode,stem,z,c in map(json.loads,open('target/rules')):
        assert sum(c)==1023 and sum(x.bit_count() for x in c)==10
        rules[j,scope,mode][stem,z]=c
    assert len(rules)==33
    for (j,scope,mode),table in rules.items():
        bound=max(map(len,table.values()))
        test=next(k for k,m in table.items() if len(m)==bound)
        mask=ALL
        for i,r,a,c,m,v in raw:
            if r!=j:continue
            for ctx,hex_mask in v.items():
                k=key(i,cases[i][1],int(ctx),scope,mode)
                assert all(int(hex_mask,16)>>b&1 for b in table[k])
                if k==test:mask&=int(hex_mask,16)
        assert impossible(mask,bound-1)
    print('checked upper and lower widths',len(rules))
    rows=list(csv.DictReader(open('target/values.csv')))
    staged={(i,j,d):m for i,j,d,_,m in map(json.loads,open('target/staged'))}
    cnt=0
    for i,c,s,l,r,n in roots():
        if not l:continue
        g=Game(c,s,l)
        value=int(rows[i]['live'])
        for j,base in enumerate(['yz','xz','xy']):
            assert (int(rows[i][base])<value)==((i,j,4) in staged)
        for j in (1,2):
            for d in (1,2,3):
                assert (int(rows[i]['xyz'[j]+str(d)])<value)==((i,j,d) in staged)
        for j,scope in [(0,'3'),(1,'3'),(2,'3'),(1,'0')]:
            # Distinct (side context, class) pairs are transmitted to the decoder.
            table=rules[j,scope,3]
            groups=np.zeros(1000,dtype=int)
            for ctx,order in enumerate(orders[j]):
                for b,m in enumerate(table.get(key(i,c[1],ctx,scope,3),[1023])):
                    for t in bits(m):groups[order[t]]=10*ctx+b
            assert g.score(groups)==value
            cnt+=1
        if i==1561:
            assert not np.any(g.l[:,:,380:400])
            assert not np.any(g.l[[13,41]])
            print('R1561 short success count 38,39',g.stages(g.s)[0][380],g.stages(g.s)[0][390],
                  'of',g.m,'long none, histories 13 and 41 empty')
    print('raw scores matched',cnt)
    print('unweighted rows with a loss',sum(int(r['live'])>int(r['original']) for r in rows))
    for k in ('original','best4','xy','shortfirst'):
        gap=sum((int(r['live'])-int(r[k]))/int(r['den']) for r in rows)
        total=sum(int(r['live'])/int(r['den']) for r in rows)
        print(k,'relative retained',round(100*(1-gap/total),6))
if __name__=='__main__':main()
