from access import DATA,gzip,json,sys


def inspect():
    results=[]
    for i in range(0,16,4):
        with gzip.open(DATA/f'batch{i}.jsonl.gz') as f:
            for line in f:
                g=json.loads(line)
                for j in range(2):
                    x,y=g['arms'][2*j:2*j+2]
                    turns=list(zip(x['finite'],y['finite']))
                    changes=[k for k,(a,b) in enumerate(turns) if a['inputs']!=b['inputs']]
                    if not changes:
                        continue
                    k=changes[0]
                    a,b=turns[k]
                    assert a['before']==b['before']
                    promotions=b['performance']['searches'][0]['branches']['world_promotions']
                    assert promotions>0
                    same=[m+1 for m,(u,v) in enumerate(turns)
                          if m>k and u['before']==v['before']]
                    results.append(dict(seed=g['seed'],world=j,first=k+1,
                        rem=a['before']['garbage'],base=a['inputs'],alt=b['inputs'],
                        promotions=promotions,rejoin=next(iter(same),None),
                        exit_equal=x['exit']==y['exit'],
                        delta=len(y['finite'])-len(x['finite'])))
    return results


if __name__=='__main__':
    s=json.dumps(inspect(),indent=2)+'\n'
    print(s)
    path=DATA/'paths.json'
    if sys.argv[1]=='write':
        path.write_text(s)
    else:
        assert path.read_text()==s
