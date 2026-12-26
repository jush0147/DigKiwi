from score import expand,weight,pieces,Counter,defaultdict,zip_longest,csv,json
def info(a,z,detail=False):
    data=defaultdict(lambda:defaultdict(lambda:defaultdict(list)))
    for b,children in z['table']:
        for c,ts in children:
            ct=defaultdict(int)
            for x,q,r,m,_ in expand(a,ts):ct[x,q,r]|=m
            for (x,q,r),m in ct.items():data[x,q][str(b)][r].append(m)
    sums=[0]*5
    for (x,q),bb in data.items():
        allm=defaultdict(int);ar=Counter();ars=Counter();bc=bs=0
        mat={}
        for b,rv in bb.items():
            u=us=0
            mat[b]={}
            for r,ms in rv.items():
                mask=0
                for m in ms:mask|=m
                allm[r]|=mask
                v=max(m.bit_count() for m in ms)
                ar[r]=max(ar[r],v);ars[r]=max(ars[r],mask.bit_count())
                u+=v;us+=mask.bit_count()
                mat[b][pieces[r] if r!=7 else '-']=(v,mask.bit_count(),[''.join(p for j,p in enumerate(pieces) if m>>j&1)for m in sorted(set(ms))])
            bc=max(bc,u);bs=max(bs,us)
        res=bc,sum(ar.values()),bs,sum(ars.values()),sum(m.bit_count() for m in allm.values())
        for j,v in enumerate(res):sums[j]+=weight(x)*v
        A,R,S,B,O=res
        if O>A:
            cnt[(R>A,S>A,B+A-R-S,O>B)]+=1
        if detail and res[0]!=res[-1]:print(x,pieces[q],res,len(bb),str(mat)[:1000])
    return sums
for score,inp,tbl in [('points.csv','roots','full'),('alternatives.csv','alt','alt.full')]:
    cnt=Counter()
    gaps=0
    print(score)
    for i,(row,l,m) in enumerate(zip_longest(csv.DictReader(open(score)),open('target/'+inp),open('target/'+tbl))):
        a,r,s,b,o=[int(row[k]) for k in ['all','early_r','early_s','both','oracle']]
        if o==a:continue
        values=info(json.loads(l),json.loads(m),i==82 and inp=='roots')
        assert values==[a,r,s,b,o]
        gaps+=1
    print(gaps,sorted(cnt.items()))
