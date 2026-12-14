from bench import *


def samples():
    for i in range(1,7):
        d=json.load(gzip.open(DATA/f'val{i}.json.gz'))
        for t in d['prefix']+d['runs'][0]['trace']:
            o=t['o']
            queue=o['q']
            start=0 if o['h'] is not None else 1
            mask=sum(1<<p for p in set(queue[start:start+3]))
            hand=o['h'] if o['h'] is not None else queue[0]
            yield ' '.join(map(str,[o['g'],o['r'],hand,mask,*o['rows']]))


def summary(s):
    times=Counter()
    wins=0
    for i,row in enumerate(s.splitlines()):
        order,*ns=row.split()
        assert order==('ALLA' if i%2==0 else 'LAAL')
        c=Counter()
        for mode,t in zip(order,ns,strict=True):
            c[mode]+=int(t)
        wins+=int(c['L']<c['A'])
        times.update(c)
    assert i==23
    return dict(n=352,blocks=24,block_wins=wins,ns=times,saving=1-times['L']/times['A'])


if __name__=='__main__':
    path=DATA/'kernel.txt'
    if '--check' in sys.argv:
        data=path.read_text()
    else:
        data=subprocess.check_output([REPO/'target/ordered-kernel'],cwd=REPO,
                                     input='\n'.join(samples())+'\n',text=True)
        if '--write' in sys.argv:
            with path.open('x') as f:
                f.write(data)
    print(summary(data))
