"""Unconditional paired study. Seeds stay on the simulator side."""
from twins import *
import entry_starts as base
from verify_forks import save
from hashlib import sha256

old=base.disjoint
def disjoint(seeds,freeze):
    old(seeds,freeze)
    assert not set(seeds).intersection(json.loads((PRE/'blind/draw.json').read_bytes())['seeds'])
def hashes(b):
    return {k:sha256((b/k).read_bytes()).hexdigest()for k in
            ['digkiwi-play','single','finish','shape-host']}

base.disjoint=disjoint
base.hashes=hashes

def outcomes(b,s,d,cases,audit):
    seeds=json.loads((s/'draw.json').read_bytes())['seeds']
    (d/'forks').mkdir(exist_ok=True)
    def run(i):
        f=f'{i:02}.json.gz'
        z=cases[i]
        if audit:arms=R.read(s/'forks'/f)
        elif not z:arms=[]
        else:
            t=z['t'];a=tape(s,i)
            job=dict(seed=seeds[i],o=a[t]['observation'],prefix=[r['decision']['inputs']for r in a[:t]],plans=z['plans'])
            raw=subprocess.check_output([b/'shape-host'],input=json.dumps(job)+'\n',text=True)
            arms=[[t,json.loads(raw)]]
        R.write(d/'forks'/f,arms)
    with ThreadPoolExecutor(4)as ex:
        for j,_ in enumerate(ex.map(run,range(len(seeds))),1):
            if j%8==0:print('forks',j,flush=True)
    save(s,d,['forks'],d/'fork_audit.json')

def compare(s,d,cases):
    records=[]
    for i,z in enumerate(cases):
        *rows,end=[json.loads(x) for x in gzip.open(s/f'{i:02}.jsonl.gz')]
        data=R.read(d/'forks'/f'{i:02}.json.gz')
        assert bool(data)==bool(z)
        t=z['t'] if z else 0
        w=dict(trace=[[r['observation'],r['decision']['inputs']]for r in rows[t:]if r['decision']['action']=='play'],
               pieces=end['pieces'],remaining=100-end['cleared'],status=end['status'])
        r=dict(i=i,t=t,active=int(bool(z)),routes=0,n=0,unseen='',hi_mask='',lo_mask='',chance=0.,revealed_gain=0)
        if z:
            (turn,(a,v)),=data
            assert turn==t
            x=rows[t+1]['observation']['next'][4]
            bit=1<<PIECES.index(x)
            hi,lo=z['opts']
            for branch,m,plan in zip((a,v),z['opts'],z['plans'],strict=True):
                assert branch['trace'][0]==[rows[t]['observation'],plan[0]]
                o=branch['trace'][1][0]
                assert o['rows'][o['garbage_rows']:]==m['cap']+[0]*(20-m['g']-len(m['cap']))
                assert o['garbage_rows']==m['g'] and o['hold']==z['held'] and o['next'][4]==x
            def without_cap(o):
                return dict(o,rows=o['rows'][:o['garbage_rows']])
            assert without_cap(w['trace'][1][0])==without_cap(a['trace'][1][0])==without_cap(v['trace'][1][0])
            gain=hi['mask']^lo['mask']
            assert bit&z['mask'] and gain
            r.update(routes=len(hi['exact']),n=z['mask'].bit_count(),unseen=x,hi_mask=hi['mask'],lo_mask=lo['mask'],
                     chance=gain.bit_count()/z['mask'].bit_count(),revealed_gain=int(bool(gain&bit)))
        else:a=v=w
        for label,p in [('wide',w),('hi',a),('lo',v)]:
            r[label]=p['pieces']if p['status']=='finish'else 241
            r[label+'_status']=p['status']
            r[label+'_keys']=sum(len(k)for o,k in p['trace'])
            def remaining(j):
                return p['trace'][j][0]['remaining'] if len(p['trace'])>j else p['remaining']
            for j in range(1,25):
                r[label+str(j)]=remaining(1)-remaining(1+j) if z else 0
            # Only a realized exact neutral block counts, with the actual bag letter.
            ok=0
            if z and len(p['trace'])>7:
                def cells(j):
                    o=p['trace'][j][0];return mass(o['rows'][o['garbage_rows']:])
                ok=int(r[label+'3']==2 and r[label+'6']==4 and cells(1)==cells(4)==cells(7))
                if ok and label!='wide':
                    assert bit&r[label+'_mask']
            r[label+'_both']=ok
        for j in range(1,25):r['d'+str(j)]=r['hi'+str(j)]-r['lo'+str(j)]
        r.update(saved=r['lo']-r['hi'],vswide=r['wide']-r['hi'],keydiff=r['hi_keys']-r['lo_keys'],
                 both=r['hi_both']-r['lo_both'],pace=int(r['hi24']>=16)-int(r['lo24']>=16))
        records.append(r)
    table(d/'paired.csv',records)
    return records

def stats(rows,d):
    assert len(rows)==64
    ids=np.random.default_rng(36164).integers(64,size=(10000,64))
    def interval(key):
        x=np.array([r[key] for r in rows])
        return dict(mean=float(x.mean()),ci=np.quantile(x[ids].mean(1),[.025,.975]).tolist(),
                    positive=int((x>0).sum()),negative=int((x<0).sum()))
    out={k:interval(k) for k in ['active','chance','revealed_gain','saved','vswide','keydiff','both','pace']+
         ['d'+str(j)for j in range(1,25)]}
    for label in ['wide','hi','lo']:
        a=[r[label]for r in rows]
        out[label]=dict(average=sum(a)/64,best=min(a),failed=a.count(241),
                        hits={str(h):sum(v<=h for v in a)for h in [156,159,165,170,175]},
                        cycles=sum(r[label+'_both']for r in rows),pace=sum(r[label+'24']>=16 for r in rows))
    (d/'stats.json').write_text(json.dumps(out,indent=1)+'\n')
    print({k:out[k]for k in ['active','chance','d6','d12','d24','saved','vswide','wide','hi','lo']})

def main(mode,b,s,d):
    if mode=='draw':
        assert s.resolve()==(DIR/'blind').resolve()
        return base.draw(b,s)
    assert mode in ('play','audit','repeat')
    m=json.loads((s/'draw.json').read_bytes())
    if mode=='play':
        reg='research/shape_credit/blind/draw.json'
        assert not base.git('status','--porcelain')and hashes(b)==m['binaries']
        assert base.git('show','HEAD:'+reg)==(s/'draw.json').read_bytes()
        assert not base.git('diff','--name-only',m['freeze'],'HEAD','--','.',':!'+reg)
    disjoint(m['seeds'],m['freeze'])
    d.mkdir(parents=True,exist_ok=True)
    def game(i):
        seed=m['seeds'][i]
        if mode=='repeat':
            a,x=base.generate(b,d,i,seed)
            old,y=base.generate(b,s,i,seed)
            for v in a+old:v.pop('wall_us',None)
            assert a==old and x==y
        elif mode=='play':base.generate(b,s,i,seed)
        else:assert (s/f'{i:02}.jsonl.gz').exists()
    with ThreadPoolExecutor(4)as ex:
        for j,_ in enumerate(ex.map(game,range(64)),1):
            if j%8==0:print('games',j,flush=True)
    base.verify(b,s,d,64)
    cases=proof(b,s,d,64)
    outcomes(b,s,d,cases,mode=='audit')
    stats(compare(s,d,cases),d)

if __name__=='__main__':
    mode=sys.argv[1];b,s=map(Path,sys.argv[2:4])
    main(mode,b,s,s if mode in ('play','draw')else Path(sys.argv[4]))
