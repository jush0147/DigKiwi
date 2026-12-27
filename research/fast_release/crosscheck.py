"""Extra differential checks after registration. Do not use these for selection."""
from jobs9 import *
from release import table,csv,json,np,subprocess

def check(b,d):
    s=HERE/'blind'
    d.mkdir(exist_ok=True,parents=True)
    def records(name):
        return list(csv.DictReader((s/(name+'.csv')).open()))
    old={i:[p for p in paths if p[0]==0] for i,paths in R.read(s/'policies.gz')}
    new=dict(R.read(s/'winning.gz'))
    assert old==new
    answers=records('probes')
    for k in [1,2,3]:
        for a,v in zip([z for z in answers if z['k']==str(k)],[z for z in answers if z['k']=='0'],strict=True):
            assert all(a[key]==v[key] for key in ('answer','keep_lo','keep_hi','free_lo','free_hi','keep_move','witness','i'))
    cases=inputs(s,s)
    assert list(cases)==list(new)
    cmd=encode([*rules(),*cases.values()])
    ref=records('release')
    # Same full eight-slot profile, filter only. Preserve both movement models.
    raw=subprocess.check_output([b/'fast','2','1','1','profile'],input=cmd,text=True)
    extra=[]
    for i,line in zip(cases,raw.splitlines(),strict=True):
        n,m,*vals,nodes,branches,us,qry,visits,excluded,hits=map(int,line.split()[1:])
        row=ref[i]
        assert (n,m,branches)==tuple(int(row[k])for k in ('n','first','branches'))
        assert vals==[int(row[k+str(j)])for k in ('lo','hi')for j in range(8)]
        extra.append(dict(i=i,nodes_ref=row['nodes'],nodes_new=nodes,projected=visits,queries=qry,excluded=excluded,us=us))
    table(d/'profiles.csv',extra)
    # Same free policy without projection or reverse exclusions.
    raw=subprocess.check_output([b/'fast','0','1','0','policy'],input=cmd,text=True)
    it=iter(raw.splitlines())
    for i in cases:
        for k,w,p,q in new[i]:
            assert next(it)=='W 0 '+w+' '+' '.join(p)+' /'
        tag,n,a,c,*_=next(it).split()
        assert tag=='@' and (a,c)==(ref[i]['lo0'],ref[i]['hi0'])
    assert next(it,None) is None
    # The word for this check is read only AFTER both games have finished.
    hits=0;active=0
    for r in records('paired'):
        i=int(r['i'])
        if not int(r['used']):continue
        (t,(arm,)),=R.read(s/'forks'/f'{i:02}.json.gz')
        word=''.join(o['next'][4] for o,k in arm['trace'][1:4])
        if len(word)!=3:continue
        hit=word in {z[1]for z in new[i]}
        assert hit==(int(r['p9'])>=6)
        hits+=int(hit);active+=1
    out=dict(positions=len(new),profile_slots=16*len(new),paths=sum(map(len,new.values())),
             active=active,realized_hits=hits,reference_nodes=sum(int(z['nodes_ref'])for z in extra),
             remaining_nodes=sum(z['nodes_new']for z in extra),projected_calls=sum(z['projected']for z in extra))
    print(out)
    (d/'checks.json').write_text(json.dumps(out,indent=1)+'\n')
if __name__=='__main__':check(*map(Path,sys.argv[1:3]))
