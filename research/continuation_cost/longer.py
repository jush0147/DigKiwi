"""Development after seeing the 14-lock test. No new draws or primary tests."""
from trigger import R,Path,sys,subprocess,table,json
from verify_forks import save
from paired_forks import stats
from concurrent.futures import ThreadPoolExecutor
import gzip
from statistics import mean

def follow(b,d,play):
    s=R.HERE/'blind'
    seeds=json.loads((s/'draw.json').read_bytes())['seeds']
    events=R.read(s/'events.gz')
    (d/'ends').mkdir(exist_ok=True,parents=True)
    def one(i):
        name=f'{i:02}.json.gz'
        *rows,end=[json.loads(x) for x in gzip.open(s/f'{i:02}.jsonl.gz')]
        v=events[i]
        assert end['status']=='finish' and v
        (t,arms),=R.read(s/'forks'/name)
        assert t==v['t'] and all(len(x['trace'])==14 for x in arms)
        # Ties in hindsight use the first in menu order.
        choices=dict(first=v['first'],rank=v['rank'],hindsight=min(range(len(arms)),key=lambda j:arms[j]['remaining']))
        ids=sorted(set(choices.values()))
        if play:
            jobs=[dict(seed=seeds[i],prefix=[r['decision']['inputs']for r in rows[:t]],
                       o=rows[t]['observation'],plan=v['plans'][j]) for j in ids]
            raw=subprocess.check_output([b/'delay-host'],text=True,input=''.join(json.dumps(job)+'\n' for job in jobs))
            R.write(d/'ends'/name,[[t,[json.loads(x)for x in raw.splitlines()]]])
        (start,games),=R.read(d/'ends'/name)
        assert start==t
        out=dict(i=i,t=t,wide=end['pieces'])
        pieces={}
        for j,a in zip(ids,games,strict=True):
            assert a['trace'][:14]==arms[j]['trace']
            assert a['trace'][14][0]['remaining']==arms[j]['remaining']
            pieces[j]=a['pieces'] if a['status']=='finish' else 241
        for k,j in choices.items():
            out[k+'_index']=j
            out[k]=pieces[j]
        return out
    with ThreadPoolExecutor(4)as ex:
        result=[]
        for i,row in enumerate(ex.map(one,range(64)),1):
            result.append(row)
            if i%16==0:print(i,flush=True)
    table(d/'finish.csv',result)
    summary={}
    for k in ['wide','first','rank','hindsight']:
        x=[v[k]for v in result]
        delta=[v[k]-v['wide'] for v in result]
        summary[k]=dict(stats([(n,1)for n in delta]),mean_pieces=mean(x),best=min(x),
                        wins=sum(n<0 for n in delta),losses=sum(n>0 for n in delta),
                        hits175=sum(n<=175 for n in x),failures=x.count(241))
    (d/'finish.json').write_text(json.dumps(summary,indent=1)+'\n')
    save(s,d,['ends'],d/'finish_audit.json')
if __name__=='__main__':follow(Path(sys.argv[1]),Path(sys.argv[2]),'play' in sys.argv)
