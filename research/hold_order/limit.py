"""Game 25. Even the geometric relaxation forces the last reserve slot."""
from margin_check import stream,cap,holes,permutations,emit,sys,json

def jobs():
    o=list(stream('wide'))[25][31]['observation']
    for h in 'OZ':
        for letters in permutations('IOZJ'):
            w=''.join(letters)
            yield '+'+h+'/'+w,o['hold'],cap(o),holes(o)[:9],o['current']+''.join(o['next'])+w

def check(log,filename):
    upper={k[1:]:v[:-1]for k,n,m,v in map(str.split,open(log))}
    assert set(upper)=={v[0][1:]for v in jobs()}
    assert {k:v for k,v in upper.items()if v}=={'O/IZJO':'ITSJL','O/IJZO':'ITSJL'}
    found={}
    for v in map(json.loads,open(filename)):
        if (v['i'],v['t'])!=(25,31):continue
        h=v['h']
        assert all(upper[h+'/'+w]==s for w,s in v['score'].items())
        assert v['third']['wins']==0
        witness={}
        for e in v['full']['scripts']:
            if len(e['keys'])!=11:continue
            w=e['word']
            source='TIJSTL'+w
            hold='L'
            output=''
            for t,(p,k) in enumerate(zip(source,e['keys'],strict=True)):
                if t==6:r=hold
                if k[0]=='Hold':p,hold=hold,p
                output+=p
            assert output[6:10].index(r)==3
            assert w[4]in upper[h+'/'+w[:4]]
            witness[w]=dict(output=output,reserve=r,end=e['end'])
        assert len(witness)==sum(len(s)for key,s in upper.items()if key[0]==h)
        found[h]=witness
    assert set(found)=={'O','Z'}
    print(json.dumps(found,indent=2))

if __name__=='__main__':
    if sys.argv[1]=='input':emit(jobs())
    else:check(*sys.argv[2:])
