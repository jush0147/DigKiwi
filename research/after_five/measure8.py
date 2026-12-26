"""Recompute legal, fixed and clairvoyant values from each root-pair table."""
from input8 import *
from fractions import Fraction
from functools import reduce
from operator import or_

def rows(raw,expected=None):
    lines=iter(raw.splitlines())
    for line in lines:
        a,b={},{}
        limit=next(expected) if expected is not None else None
        while line!='@':
            if line=='perfect':
                if expected is not None:assert max(m for m,p in a.values())==limit
                assert not b and a
                b={k:m for k,(m,p) in a.items()}
                assert next(lines)=='@'
                break
            mode,key,mask=line.split()
            if mode=='2':
                paths={}
                for j in range(42):
                    if int(mask)>>j&1:
                        w,k,*v=next(lines).split()
                        assert w=='W' and int(k)==j
                        paths[j]=v
                assert key not in a
                a[key]=int(mask),paths
            else:
                assert mode=='1' and key not in b
                b[key]=int(mask)
            line=next(lines)
        assert all(not m&~b[k] for k,(m,p) in a.items())
        yield a,b

def evaluate(sets,pool):
    groups=defaultdict(int);by=defaultdict(list)
    for j,w in enumerate(pool):groups[w[0]]|=1<<j
    for k in sets:by[k.split('/')[0]].append(k)
    def plan(keys):
        # Ties only use the public mask and the canonical placement tokens.
        if not keys:return 0,{}
        selected={p:min(keys,key=lambda k:(-(sets[k]&g).bit_count(),k)) for p,g in groups.items()}
        value=sum((groups[p]&sets[k]) for p,k in selected.items())
        return value,selected
    best,policy=max((plan(by[k]) for k in sorted(by)),key=lambda v:v[0].bit_count(),default=(0,{}))
    fixed=max((v.bit_count() for v in sets.values()),default=0)
    informed,_=plan(list(sets))
    oracle=reduce(or_,sets.values(),0)
    counts=[fixed,best.bit_count(),informed.bit_count(),oracle.bit_count()]
    assert sorted(counts)==counts and counts[-1]<=len(pool)
    return counts,best,policy,oracle

def analyse(raw,dst=None):
    # A perfect marker must have a witness for every possible word.
    flags=iter((1<<len(worlds))-1 for _,_,_,jobs,worlds in cases() for _ in jobs)
    it=rows(raw,flags);out=[];proof=[];policies={}
    for i,access,tape,jobs,pool in cases():
        src=jobs[0][5]
        actual=tape[6][0]['current']+tape[7][0]['current']
        assert actual==''.join(tape[2][0]['next'][-2:])
        assert actual in pool
        row=dict(i=i,blocked=1-int(access['possible3']),word=actual,n=len(pool),target=jobs[0][1])
        policies[i]={}
        actual_bit=1<<pool.index(actual)
        for tag,job in zip(('exit','late','two','same','total','six','seven'),jobs,strict=True):
            start,pattern,goal,done=job[:4]
            paths,upper=next(it)
            lower={k:m for k,(m,ps) in paths.items()}
            assert all(0<m<(1<<len(pool)) for m in upper.values())
            low,legal,plan,oracle=evaluate(lower,pool)
            high,_,_,outer=evaluate(upper,pool)
            assert low==high and oracle==outer,(i,tag,low,high)
            policies[i][tag]=[plan,legal,oracle]
            if start:
                assert len(set(low))==1
                row[tag]=low[0]
            else:
                for k,v in zip(('fixed','legal','informed','oracle'),low):row[tag+'_'+k]=v
            row[tag+'_hit']=int(bool(legal&actual_bit))
            row[tag+'_oracle_hit']=int(bool(oracle&actual_bit))
            if tag=='exit' and row['blocked']:assert not oracle&actual_bit
            for k,(m,ps) in paths.items():
                for j,path in ps.items():
                    if not start:assert '/'.join(path[:2])==k
                    assert 6<=start+len(path)<=8
                    gain=[int(v.endswith(',-1')) for v in path]
                    assert sum(gain)==goal+1-done and gain[-1]
                    if start<5:
                        cut=5 if pattern>=-1 else 4-pattern
                        assert sum(gain[:cut-start])>=goal-done
                        if pattern>=0:assert all(v==(pattern>>(4-z)&1) for z,v in enumerate(gain[:5-start],start))
                    obs=tape[start][0]
                    supply=(src+pool[j])[start:]
                    o=dict(obs,current=supply[0],next=list((supply[1:]+'IIIII')[:5]))
                    proof.append((o,supply[6:],path))
        assert row['exit']<=row['late']<=row['two']<=row['same_legal']<=row['total_legal']<=row['six_legal']<=row['seven_legal']
        out.append(row)
    assert next(it,None) is None
    print('records',len(out),'witnesses',len(proof),'locks',sum(len(x[2]) for x in proof))
    for a in [out,[r for r in out if r['blocked']]]:
        for k in a[0]:
            if k in ['i','blocked','word','target','n']:continue
            if k.endswith('_hit'):print(k,sum(r[k] for r in a))
            else:print(k,round(float(sum(Fraction(r[k],r['n']) for r in a)/len(a)),5),sum(r[k]>0 for r in a),sum(r[k]==r['n'] for r in a))
    if dst:
        for j in range(0,len(proof),256):
            batch=proof[j:j+256]
            for (o,extra,path),(steps,g,h) in zip(batch,check(batch),strict=True):
                assert [s['digs'] for s in steps]==[int(v.endswith(',-1')) for v in path]
        dst.mkdir(exist_ok=True,parents=True)
        table(dst/'values.csv',out)
        (dst/'policies.json').write_text(json.dumps(policies,indent=2)+'\n')
        dump(dst/'paths.gz',raw.encode())
    return out

if __name__=='__main__':
    build=Path(sys.argv[1])
    data=encode([*rules(),*(r for x in cases() for r in x[3])])
    raw=subprocess.check_output([build/'rescue'],text=True,input=data)
    assert raw==subprocess.check_output([build/'rescue','full'],text=True,input=data)
    analyse(raw,Path(sys.argv[2]))
