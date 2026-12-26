"""Paired commitment to a certificate through its final dig. Exploratory."""
from policy5 import *
from audit import second_audit
BASE=Path(__file__).resolve().parent

def forced(src,build,dst,generate=False):
    dst.mkdir(exist_ok=True,parents=True)
    seeds=json.loads((src/'draw.json').read_bytes())['seeds']
    lines=iter(gzip.decompress((src/'frontiers.gz').read_bytes()).decode().splitlines())
    forced=[];material={};jobs=[]
    for i,tape in tapes(src):
        alt,other=json.loads(gzip.decompress((src/f'{i:02}.json.gz').read_bytes()))
        if not alt:continue
        t=alt['t']
        orig=[[r['observation'],r['decision']['inputs']] for r in tape]
        free=[orig[t:],other['trace']]
        material[i]=free
        for j,seq in enumerate(free):
            l,h,paths=decode(next(lines))
            assert l==h
            a=max(paths,key=lambda x:(x.bit_count(),x))
            c=seq[1][0]
            jobs.append((dict(c,next=c['next'][:4]+['I']),'',paths[a]))
            forced.append((i,j,a,dict(o=seq[0][0],seed=seeds[i],prefix=[x[1] for x in orig[:t]],
                                     keys=[seq[0][1]])))
    assert next(lines,None) is None
    for (i,j,a,job),(steps,g,h) in zip(forced,check(jobs),strict=True):
        job['keys']+=[s['keys'] for s in steps]
    if generate:
        def play(z):
            return json.loads(subprocess.check_output([build/'forced-host'],text=True,
                input=json.dumps(z[-1])+'\n'))
        with ThreadPoolExecutor(4) as pool:recordings=list(pool.map(play,forced))
        for k in range(0,len(forced),2):
            dump(dst/f'{forced[k][0]:02}.json.gz',json.dumps([[0,recordings[k:k+2]]]).encode())
    rows=[]
    for i,j,a,job in forced:
        v=json.loads(gzip.decompress((dst/f'{i:02}.json.gz').read_bytes()))[0][1][j]
        assert v['status']=='limit' and len(v['trace'])==25
        assert [z[1] for z in v['trace'][:len(job['keys'])]]==job['keys']
        for k,game in enumerate([material[i][j],v['trace']]):
            start=game[1][0]
            area=sum(r.bit_count() for r in start['rows'][start['garbage_rows']:])
            for r in range(25):
                if k and r==24:
                    n=start['remaining']-v['remaining']
                    c=None
                else:
                    o=game[r+1][0]
                    n=start['remaining']-o['remaining']
                    used=area+4*r-n-sum(b.bit_count() for b in o['rows'][o['garbage_rows']:])
                    assert used%10==0
                    c=used//10
                if k and r==5:assert n==a.bit_count()
                rows.append(dict(i=i,alt=j,force=k,offset=r,digs=n,ordinary=c))
    proof=json.loads(subprocess.check_output(['node',BASE/'follow.mjs',src,dst]))
    review=second_audit(src,dst)
    assert proof['forced']==review['second_locks']
    assert proof['shifts']==review['shifts']
    table(dst/'outcomes.csv',rows)
    result=dict(proof=proof,review=review)
    for r in [5,8,12,16,20,24]:
        result[r]=[]
        for k in (0,1):
            for j in (0,1):
                sample=[v for v in rows if (v['alt'],v['force'],v['offset'])==(j,k,r)]
                assert len(sample)==len(material)
                result[r].append([sum(v['digs'] for v in sample),None if r==24 else sum(v['ordinary'] for v in sample)])
    print(result)
    (dst/'totals.json').write_text(json.dumps(result,indent=2)+'\n')
if __name__=='__main__':forced(*map(Path,sys.argv[1:4]),'--generate' in sys.argv)
