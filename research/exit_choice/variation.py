from score import *
def cases_to_try():
    for idx in [174,24,48,162,81,116,134,188,175,191,187]:
        z=list(read('input'))[idx]
        assert z['left']==6
        seq=z['tape']
        # Keep the bag boundaries. Start with the actual 6 then replace
        # the last source with another piece available at that position.
        for p in seq[-1]+''.join(q for q in P if q not in z['seen']):
            seen=z['seen'][:-1]+p
            assert len(z['seen']) or p==seq[-1]
            if not z['seen']:seen=''
            for y in '0123456789':
                if y==z['holes'][-2]:continue
                a=dict(z,tape=seq[:-1]+p,seen=seen,holes=z['holes'][:-1]+y,words=list(words(seen,2)),root=idx)
                yield a
            if not z['seen']:break
def job():
    with open('target/v','w') as f:
        for x in cases_to_try():dump(f,x)
if __name__=='__main__':job()
