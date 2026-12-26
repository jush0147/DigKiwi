"""Independent ordered-pair loops and finite-grid algebra checks."""
from measure import *
def test():
    sample=np.random.default_rng(311).integers(-10,11,(80,3,3))
    sample[0]=5
    sample[1]=np.arange(3)[:,None]-1
    sample[2]=np.arange(3)[None,:]-1
    sample[3]=sample[1]*sample[2]
    a=pairing([sample,0],0,1)
    assert np.allclose([a[n][0] for n in ('repeat','pieces','holes','interaction')],[25,0,0,0])
    assert np.allclose(a['gain_fixed'][0],2.5)
    for i,z in enumerate(sample):
        inner=defaultdict(list)
        for x,y in permutations(range(9),2):
            r,c=divmod(x,3)
            u,v=divmod(y,3)
            inner[(r==u,c==v)].append(z[r,c]*z[u,v])
        base=np.mean(inner[False,False])
        assert np.isclose(base,a['repeat'][i])
        assert np.isclose(base+a['holes'][i],np.mean(inner[False,True]))
        assert np.isclose(base+a['pieces'][i],np.mean(inner[True,False]))
        assert np.isclose(a['total'][i],(z*z).mean())
        assert a['gain_grid_abs'][i]<=a['gain_three_abs'][i]+1e-10
        assert a['gain_three_abs'][i]<=a['gain_same'][i]+1e-10
        assert np.isclose(a['gain_grid_abs'][i]-a['gain_fixed'][i],a['gain_over_x'][i])
        assert np.isclose(a['gain_same'][i]-a['gain_grid_abs'][i],
                          min(np.maximum(z,0).mean(),np.maximum(-z,0).mean()))
    groups=np.array([2,2,3])
    values=np.array([1,1,4])
    check=estimate(groups,values)
    assert check['mean']==2 and check['game_equal']==2.5 and check['ci']==[1.,4.]
    print('moments, absolute envelopes, bootstrap OK')
if __name__=='__main__':test()
