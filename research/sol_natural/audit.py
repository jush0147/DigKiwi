"""Independent negative checks and compatible relaxed upper."""
import gzip, signal
from run import *
from negative import check_negative,reachable
from check import upper


def expire(*_):
    raise TimeoutError


def limited(fn):
    start=time.process_time()
    signal.signal(signal.SIGPROF,expire)
    signal.setitimer(signal.ITIMER_PROF,19)
    try:
        result=fn()
    except TimeoutError:
        result=dict(status='UNKNOWN',reason='cpu')
    finally:
        signal.setitimer(signal.ITIMER_PROF,0)
    return dict(result,cpu=time.process_time()-start)


def audit(a,r):
    o=entry(a)
    out={}
    if o['garbage']==6:
        o['board_bottom_up']=[row.replace('H','T') for row in o['board_bottom_up']]
        def relax():
            k,n,roots=upper(o,compatible=True,reachable=reachable)
            assert k>=r['free']['L']
            return dict(U=k,n=n,roots=roots)
        out['compat']=limited(relax)
    for key in ('free_table','one_table','two_table'):
        for s,v in r[key].items():
            if 'query' in v and v['status']=='UNSAT':
                q=v['query']
                g=q['garbage_rows']
                if max(len(q['board_rows_bottom_up']),g+3)+4*(len(q['queue'])-g)<=20:
                    out[key+s]=limited(lambda:check_negative(q))
                else:
                    out[key+s]=dict(status='UNKNOWN',reason='height')
    return out


if __name__=='__main__':
    split=sys.argv[1]
    for a in panel(split):
        name=HERE/'data'/f"{split}{a['source_index']:02}"
        if not name.with_suffix('.json.gz').exists():
            continue
        r=json.load(gzip.open(name.with_suffix('.json.gz')))
        if 'first' in r and (r['first']['L']>r['two']['U'] or r['free']['L']>r['first']['U']):
            out=audit(a,r)
            name.with_suffix('.audit.json').write_text(json.dumps(out,indent=2)+'\n')
            print(name,len(out),sum(v.get('cpu',0) for v in out.values()))
