"""Post-trial decomposition of the first-five regret for all slot-one ties."""
import json,sys
from pathlib import Path
from report import games,write,aggregate

def run(d):
    groups={(v['i'],v['t']):v['choices']for v in map(json.loads,open(d/'ranges.jsonl'))}
    items=[];windows=[]
    for i,s,tr,end,data in games():
        for v in data:
            rows=groups.pop((i,v['t']))
            assert rows.keys()==v['choices'].keys()
            if not rows:continue
            for h,a in rows.items():
                actual=v['choices'][h]['lock'][-1]
                assert a['low']<=actual<=a['high']
                items.append(dict(i=i,t=v['t'],h=h,actual=actual,**a))
            # Distinguish optimizing choice of h separately in each arm
            # from being committed to an h that maximizes slot one.
            base=max(a['base'] for a in rows.values())
            best=[a for a in rows.values() if a['base']==base]
            windows.append(dict(i=i,t=v['t'],base=base,
                 low=min(a['low']for a in best),high=max(a['high']for a in best),
                 any=max(a['any']for a in rows.values()),full=max(a['full']for a in rows.values())))
    assert not groups
    names=['base','low','high','any','full']
    sums={}
    for k,data in [('fixed',items),('window',windows)]:
        write(d,'ties_'+k,data)
        sums[k]=dict(total=aggregate(data,names),counts={x+'_'+y:sum(r[y]>r[x]for r in data)
                       for x,y in zip(names,names[1:])})
    print(json.dumps(sums,indent=2))

if __name__=='__main__':run(Path(sys.argv[1]))
