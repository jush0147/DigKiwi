"""Regression only. Full-information successes never enter the policy."""
from screen import *
from attain import supported
from obstruction import bound


def oracles():
    queries=[]
    for f in sorted((ROOT/'research/wp_phase5_compat').glob('cert_*pcs.csv')):
        trace=list(csv.DictReader(f.open()))
        for n,(prev,row) in enumerate(zip(trace,trace[1:]),1):
            rows=[int(v,16) for v in prev['board_hex_after'].split(':')]
            assert int(prev['lost_cells_cum'])==0
            h=row['hold_before']
            o=obs(n,int(prev['rem_g_after']),int(prev['g_rows_after']),rows,
                  row['next5_before'],h if h!='-' else None)
            mapping={'L':'Left','R':'Right','H':'Hold','180':'Rot180'}
            cmd=[mapping.get(k,k) for k in row['inputs'].split()]
            queries.append(dict(o=o,keys=[cmd]))
    assert len(queries)==319
    counts=Counter()
    for q,r in zip(queries,batch(queries),strict=True):
        assert r['s']==resource_margin(q['o'])>=0 and r['state']!='Excluded'
        counts['state_'+r['state']]+=1
        if r['state']=='Open':
            a,=r['actions']
            assert a['status']!='Excluded'
            verify_action(q['o'],q['keys'][0],a,False)
            counts['inc_'+a['status']]+=1
        else:
            assert not r['actions']
    print(counts)


def edges():
    assert supported(sum(1<<(10*i) for i in range(4)),1022)
    assert not supported(1<<12,1)
    assert bound(dict(g=1,rows=[1022]+[1]*12,h=0,q=[0]*6,deadline=False))['prep']==0
    o=next(e['o'] for r in json.load(gzip.open(DATA/'dev_screen.json.gz'))
           for e in r['events'] if e['replace'] is not None)
    bad=[dict(o,h=None),dict(o,deadline=True),dict(o,rows=o['rows']+[1]*8),
         dict(o,rows=[o['rows'][1]]+o['rows'][1:])]
    for a in batch([dict(o=x,keys=[['HD']]) for x in bad]):
        assert a['state']=='Skip' and not a['actions']
    a,=batch([dict(o=o,keys=[[],['HD','HD'],['Hold','Hold','HD'],['SD','Hold','HD']])])
    assert all(v['status']=='Skip' for v in a['actions'])
    print('floor, ceiling, domain and malformed input guards passed')


if __name__=='__main__':
    assert __debug__
    oracles()
    edges()
