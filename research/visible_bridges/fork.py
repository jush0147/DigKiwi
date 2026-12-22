"""Generate all admissible next holes for the split on the *last* old lock."""
import json
from pathlib import Path
from analyze import calc
import subprocess
def run():
    a=dict(id='adaptive',holes='146',pile=[961,896,0,0,0],tape='OLTJSIO',q='Z')
    p=Path('target/split.jsonl')
    p.write_text(json.dumps(a)+'\n')
    out=subprocess.check_output(['target/release/solve'],input=p.read_bytes())
    Path('target/split.out').write_bytes(out)
    b=json.loads(out)
    z=calc(a,b)
    assert z['k']==2 and z['live']==16 and z['fixed']==14 and z['choices']==41
    print(z)
    script='H<rrr!2l!<lll!>rrrr!<rr!>rrrr!'
    paths={}
    for act,_,_,ends in b['plans']:
        for m,cap,c,final in ends:
            xs=sorted(set(k[0] for k in final))
            print(act,m,c,cap[:4],''.join(xs))
            if act=='Hll!':
                for x in xs:
                    assert x not in paths and (m.endswith('Hrr>!')==(x=='5'))
                    paths[x]=script+act+m+final[x+'I']
    assert set(paths)==set('012345789')
    with open('target/fork.jsonl','w') as dst:
        for x in sorted(paths):
            print(json.dumps(dict(n=1,pieces='OILSZTJLTJSIOZ',holes='721868146'+x,path=paths[x])),file=dst)
if __name__=='__main__':run()
