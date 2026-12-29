"""Within-root paired transposition checks and estimates."""
from switches import *
def verify_game(g,plan,root,q,h):
    t=root['locked']
    assert len(g['trace'])==12 and g['pieces']==t+12
    assert g['trace'][0][0]==root and [r[1]for r in g['trace'][:len(plan)]]==plan
    hold=root['hold']
    for j,(o,k) in enumerate(g['trace']):
        assert o['locked']==t+j and o['hold']==hold and k[-1]=='HD' and 'Hold' not in k[1:] and len(k)<=40
        assert o['current']+''.join(o['next'])==q[j:j+6]
        if k[0]=='Hold':hold=q[j]
        d=root['remaining']-o['remaining']
        assert list(reversed(o['rows'][:o['garbage_rows']]))==[1023^1<<x for x in h[d:d+o['garbage_rows']]]
    L=len(plan)
    return dict(at1=progress_at(g,L,1),at3=progress_at(g,L,3),cycle=converted(g,L),d12=root['remaining']-g['remaining'])
def progress_at(g,L,k):
    return left(g,L)-left(g,L+k)

def main(dst):
    m=json.loads((PROBE/'manifest.json').read_bytes())
    assert generate(m['master'])==m['worlds']
    rows=[]
    by=[]
    with TemporaryDirectory()as tmp:
        for idx,job in m['worlds'].items():
            i=int(idx)
            _,f,_,raw,_=load(i)
            seq=read(PROBE/f'{i:02}.json.gz')
            assert len(seq)==4*K
            o=raw[f['t']]['observation']
            p=f['pair']
            n=p['D']-2
            labels={w:a+b for w,a,b in zip(p['W'],p['pos']['labels'],p['neg']['labels'],strict=True)}
            roots=[]
            for j,t in enumerate(job['tests']):
                a,b=t['plus'],t['off']
                diff=[l for l in range(18)if a[l]!=b[l]]
                u,v=diff
                assert 6<=u<6+n and (o['locked']+1+u)//7==(o['locked']+1+v)//7
                assert a[u]==b[v] and a[v]==b[u]
                for x in [a,b]:
                    buckets={}
                    for l,c in enumerate(x):
                        seen=buckets.setdefault((o['locked']+1+l)//7,set())
                        assert c not in seen
                        seen.add(c)
                assert all(x!=y and 0<=x<10 for x,y in zip(t['h'],t['h'][1:]))
                row=dict(i=i,rep=j,yn=a[6:6+n],nn=b[6:6+n],swap0=u,swap1=v)
                for word,offset,typ in [(a,0,'YN'),(b,2,'NN')]:
                    assert labels[word[6:6+n]]==typ
                    plus,minus=seq[j*4+offset:j*4+offset+2]
                    s,r=[verify_game(g,keys,o,word,t['h'])for g,keys in [(plus,f['good']),(minus,f['other'])]]
                    for metric in s:
                        row[typ+'_'+metric]=s[metric]-r[metric]
                    assert not r['cycle'] and (typ=='YN' or not s['cycle'])
                for metric in s:row['change_'+metric]=row['YN_'+metric]-row['NN_'+metric]
                roots.append(row)
                rows.append(row)
            names=list(row)[6:]
            by.append(dict(i=i,**{k:sum(r[k]for r in roots)/K for k in names}))
            save(Path(tmp)/f'{i:02}.json.gz',[[j,seq[4*j:4*j+4]]for j in range(K)])
        check=audit(src,Path(tmp))
        assert check['second_locks']==len(rows)*48 and not check['shifts']
    table(dst/'edges.csv',rows)
    table(dst/'boards.csv',by)
    stats=dict(check=check,n=len(by),edges=len(rows),reps=K)
    ix=np.random.default_rng(126126).integers(len(by),size=(10000,len(by)))
    for k in names:
        x=np.array([r[k] for r in by])
        stats[k]=dict(mean=float(x.mean()),ci=np.quantile(x[ix].mean(1),[.025,.975]).tolist(),
                      positive_zero_negative=[int((np.sign(x)==s).sum())for s in [1,0,-1]])
    (dst/'edge_summary.json').write_text(json.dumps(stats,indent=2)+'\n')
    print(check,stats['change_d12'])
if __name__=='__main__':main(Path(sys.argv[1]))
