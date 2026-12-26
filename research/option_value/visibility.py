"""Separate exits where the eighth hole was visible throughout the choice."""
from paired_stats import Path,csv,json,gzip,sys

def run(src,dst):
    rows=[]
    cache={}
    for r in csv.DictReader((dst/'exit.csv').open()):
        i,n=int(r['i']),int(r['draw'])
        if i not in cache:
            ev=json.loads(gzip.decompress((src/f'{i:02}.json.gz').read_bytes()))
            cache[i]=dict(ev['worlds'])
        trace=cache[i][n][0]['trace']
        r['root']=trace[0][0]['garbage_rows']>=8
        o=trace[2][0]
        r['third']=trace[0][0]['remaining']-o['remaining']+o['garbage_rows']>=8
        assert not r['root'] or r['third']
        rows.append(r)
    report={}
    for k in ['root','third']:
        for yes in [True,False]:
            chosen=[r for r in rows if r[k]==yes]
            report[k+('_known' if yes else '_hidden')]=dict(
                n=len(chosen),games=len({r['i'] for r in chosen}),
                force_min7plus=sum(int(r['force_min8'])==7 for r in chosen),
                wide_min7plus=sum(int(r['wide_min8'])==7 for r in chosen),
                must_lose=sum(int(r['force7'])+int(r['force_min8'])>int(r['wide8']) for r in chosen))
    print(report)
    (dst/'visibility.json').write_text(json.dumps(report,indent=2)+'\n')

if __name__=='__main__':run(*map(Path,sys.argv[1:]))
