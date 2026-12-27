"""Read the archived evidence, or use newly generated plaintext with --local."""
import lzma,sys,json
from collections import Counter
from game import Game


def read(name):
    with (open('target/'+name) if '--local' in sys.argv else
          lzma.open('evidence/'+name+'.xz')) as f:
        yield from map(json.loads,f)


def report():
    counts={i:Counter()for i in (3,4,5,0)}
    origins=set()
    cases={}
    extremes=[]
    for i,(x,t,r,s,f) in enumerate(zip(*map(read,['input','input.graph','analysis','strong','families']),strict=True)):
        origins.add(tuple(x['id'][:2]))
        h=x['g']
        row=Counter(roots=1,worlds=9*len(x['words']),graph=len(t[-1]))
        if r:
            score,metrics,solutions=r
            a,(after,floor,first,initial,letters),upper,k=score
            one=[len(p)for p,m in solutions]
            allp=list(map(len,s[0]))
            assert all(u<=v for u,v in zip(one,allp))
            for name,(l,m,n,d,e) in zip(('one','all'),(one,allp)):
                row.update({name+'_up1':int(m>l), name+'_up2':int(n>m),
                            name+'_down1':int(m<l), name+'_down2':int(n<m),
                            name+'_mix1':int(e<min(l,m,n)), name+'_mix2':int(d<min(m,n)),
                            name+'_early':l, name+'_mid':m, name+'_late':n,
                            name+'_free':e})
            row.update(positive=1,strict=a,oracle=upper,gt_after=int(a>after),
                       gt_floor=int(a>floor),lt_first=int(a<first),
                       lt_initial=int(a<initial),lt_letters=int(a<letters),
                       lt_oracle=int(a<upper),Zonly=int(k['Z']>max(k['D'],k['C'])),
                       family_gap=int(any(f)),more=int(allp[-1]>one[-1]),
                       atoms=metrics[1],exits=metrics[2])
            for label,v in [('floor',s[2][1]),('after',s[2][2])]:
                if k['Z']>max(k['D'],k['C']) and v['D']>=v['Z']:
                    cases.setdefault(label+(' flip' if v['D']>v['Z'] else ' tie'),[]).append(i)
            if allp[0]>allp[1] or allp[1]>allp[2]:
                cases.setdefault('drops',[]).append((i,one,allp))
            extremes.append((allp[-1]-one[-1],i,one,allp))
        else:assert not t[-1] and not s and not f
        counts[h].update(row)
        counts[0].update(row)
    print('source games',len(origins))
    print('g 3 4 5 pooled')
    for key in counts[0]:print(key,*(a[key]for a in counts.values()))
    print('large gaps',sorted(extremes,reverse=True)[:4])
    for k,v in cases.items():print(k,v)


def cases():
    for i,(x,t,s) in enumerate(zip(*map(read,['input','input.graph','strong']),strict=True)):
        if i not in (49,139,592):continue
        g=Game(x,t)
        print('R',i,x)
        print(g.score(),s[2])
        for k in ([0,3,4] if i==592 else [0]):
            for j,m,c in g.edges[k]:
                u=g.states[j]
                print(k,'->',j,c,g.kind(k,j),u[0],u[1],u[2][:5],u[3:],
                      'winning x with full info at destination',
                      [h for h in g.valid if g.U[j]>>h&1])


if __name__=='__main__':
    report()
    cases()
