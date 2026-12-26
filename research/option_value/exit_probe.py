"""Post hoc. Project the cap after the seventh dig and bound the cost of the eighth."""
import sys,json,gzip,subprocess,tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from panel import ROOT,encode
from inputs import forms
from paired_stats import table

def turn(game,target):
    trace=game['trace']
    assert len(trace)==24
    left=trace[0][0]['remaining']
    counts=[left-o['remaining'] for o,inputs in trace]+[left-game['remaining']]
    return next((j for j,v in enumerate(counts) if v>=target),25)


def packet(game):
    j=turn(game,7)
    if j>=len(game['trace']):return None
    o=game['trace'][j][0]
    g=o['garbage_rows']
    h=(1023^o['rows'][g-1]).bit_length()-1
    return (o['hold']+o['current']+''.join(o['next']),h,*o['rows'][g:g+6])

def run(src,dst):
    rows=[]
    items=[]
    for i in range(len(json.loads((src/'draw.json').read_bytes())['seeds'])):
        ev=json.loads(gzip.decompress((src/f'{i:02}.json.gz').read_bytes()))
        if ev['t'] is None:continue
        extra=json.loads(gzip.decompress((dst/f'{i:02}.json.gz').read_bytes()))
        for (ix,pair),(j,played) in zip(ev['worlds'][1:],extra,strict=True):
            assert ix==j
            h=''.join(pair[0]['trace'][2][0]['next'][3:])
            k=ev['menu']['match'][h]
            if played[k] is None:continue
            r=dict(i=i,t=ev['t'],draw=ix,ab=h)
            for name,game in [('wide',pair[k]),('force',played[k])]:
                for d in (7,8,9,10):
                    r[name+str(d)]=turn(game,d)
                args=packet(game)
                r[name+'_entry']=','.join(map(str,args)) if args else ''
                r[name+'_min8']=None
                if args:items.append((r,name,args))
            rows.append(r)
    with tempfile.TemporaryDirectory() as tmp:
        exe=Path(tmp)/'lower'
        subprocess.run(['g++','-std=c++20','-march=native','-O3',ROOT/'exit_cost/cost.cpp','-o',exe],check=True)
        def block(j):
            tasks=items[j::4]
            buf=encode([*forms(),*(a for r,name,a in tasks)])
            results=subprocess.check_output([exe,'6','6'],input=buf,text=True).splitlines()
            for (r,name,a),v in zip(tasks,results,strict=True):
                d=int(v.split()[0])
                assert 1<=d<=7
                if r[name+'8']<=24:assert d<=r[name+'8']-r[name+'7']
                r[name+'_min8']=d
        with ThreadPoolExecutor(4) as pool:list(pool.map(block,range(4)))
    table(dst/'exit.csv',rows)
    report=dict(feasible=len(rows),games=len({r['i'] for r in rows}))
    for name in ('wide','force'):
        report[name]={}
        for d in (7,8,9,10):
            vals=[r[name+str(d)] for r in rows]
            report[name][str(d)]=dict(total=sum(vals),censored=vals.count(25))
        ds=[r[name+'_min8'] for r in rows if r[name+'_min8']]
        report[name].update(available=len(ds),at_least_7=ds.count(7),lower=sum(ds))
    assert all(r['force_min8'] for r in rows)
    complete=[r for r in rows if r['wide8']<=24]
    report.update(wide8_observed=len(complete),force_first7=sum(r['force7'] for r in complete),
                  wide_first7=sum(r['wide7'] for r in complete),
                  wide_actual8=sum(r['wide8'] for r in complete),
                  force_lower8=sum(r['force7']+r['force_min8'] for r in complete),
                  must_be_later=sum(r['force7']+r['force_min8']>r['wide8'] for r in complete))
    print(report)
    (dst/'exit.json').write_text(json.dumps(report,indent=2)+'\n')

if __name__=='__main__':run(*map(Path,sys.argv[1:]))
