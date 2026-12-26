"""Hindsight audit only. Read the actual suffix after play. Never used by a policy."""
from public10 import *

def account(src,dst):
    panel=json.loads(gzip.decompress((dst/'atlas.gz').read_bytes()))
    picks=list(csv.DictReader((dst/'picks.csv').open()))
    values={int(r['i']):r for r in csv.DictReader((dst/'values.csv').open())}
    history=dict(tapes(src))
    out=[]
    for item in panel:
        i=item['i']
        p=picks[i]
        assert int(p['i'])==i and int(p['eligible'])
        t=int(p['t'])
        tape=history[i]
        word=''.join(tape[t+j]['observation']['next'][-1] for j in range(1,5))
        words=suffix(pool(tape[t]['observation']))
        idx=words.index(word)
        r=dict(i=i,actual=word,select=int(p['select']))
        assert int(item['packet'][0][3])==7
        event=json.loads(gzip.decompress((src/f'{i:02}.json.gz').read_bytes()))['first']
        for policy,mode,key in [
                ('wide','free',event['wide']),('single','free',event['move']),
                ('guard','both',event['move']),('pick','free',event['move' if r['select'] else 'wide']),
                ('best','free',values[i]['free_tok'])]:
            lo,hi,clair,upper=item['masks'][mode].get(key,[0]*4)
            assert lo.bit_count()==hi.bit_count() and clair==upper
            r[policy+'_expected']=lo.bit_count()/len(words)
            r[policy+'_feasible']=(clair>>idx)&1
            r[policy+'_public']=(lo>>idx)&1
            assert r[policy+'_public']<=r[policy+'_feasible']
            if policy=='best':continue
            r[policy+'_achieved']=int(int(p[policy+'_d10'])>=7)
            assert r[policy+'_achieved']<=r[policy+'_feasible']
        out.append(r)
    table(dst/'conversion.csv',out)
    for group in [out,[v for v in out if v['select']],[v for v in out if not v['select']]]:
        print(len(group),{k:[round(sum(v.get(k+'_'+m,float('nan')) for v in group),3)
            for m in ['expected','public','feasible','achieved']] for k in ['wide','single','guard','pick','best']})

if __name__=='__main__':account(*map(Path,sys.argv[1:]))
