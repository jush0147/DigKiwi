"""All nonempty first-two-move sets in the timing counterexample."""
from measure8 import *

def main(build,dst):
    i,a,tape,jobs,pool=next(z for z in cases() if z[0]==5)
    data=encode([*rules(),*jobs[4:]])
    exact=subprocess.check_output([build/'rescue','complete'],input=data,text=True)
    geom=subprocess.check_output([build/'rescue','geometry'],input=data,text=True)
    assert 'perfect' not in exact
    assert len(list(rows(exact)))==len(list(rows(geom)))==3
    groups=[]
    for k,((lower,upper),(relaxed,_)) in enumerate(zip(rows(exact),rows(geom),strict=True),5):
        best,policy,_,oracle=evaluate(upper,pool)
        assert best=={5:[0]*4,6:[6,6,9,9],7:[9]*4}[k]
        assert upper=={key:m for key,(m,paths) in lower.items()}
        geometric=evaluate({key:m for key,(m,p) in relaxed.items()},pool)[0]
        assert geometric==([0]*4 if k==5 else [12]*4)
        def words_for(bits):
            return [w for j,w in enumerate(pool) if bits>>j&1]
        groups.append(dict(deadline=k,values=best,geometry=geometric,
            success=words_for(policy),oracle=words_for(oracle),
            pairs={key:words_for(m) for key,m in upper.items()}))
    result=dict(i=i,observation=tape[0][0],pool=pool,groups=groups)
    (dst/'case5.json').write_text(json.dumps(result,indent=2)+'\n')
    dump(dst/'complete5.gz',exact.encode())
    print([g['values'] for g in groups])
if __name__=='__main__':main(*map(Path,sys.argv[1:]))
