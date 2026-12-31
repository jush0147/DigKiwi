"""Replay the additional fixed-tape witnesses through their eighth dig."""
import json,sys
from collections import Counter
from score import inputs
sys.path.insert(0,'../o_choice')
from witness import advance

def audit(path):
    result=Counter()
    data=json.load(open(path))
    assert len(data)==46
    for v in data:
        assert v['outcome']!='open' and v['exact']!='open'
        if v['outcome']=='excluded':
            assert not v['unresolved']and not v['witness']
            result['incompatible']+=1
            continue
        t=v['t']
        r,end,z=inputs(v['game'])
        seq=[row['observation'] for row in r[t:]]
        a=seq[0]
        taps=v['witness']['keys']
        forced=z['first']['keys']
        kept=taps[:len(forced)]==forced
        assert kept==(v['exact']=='kept')
        result['keep' if kept else 'replace']+=1
        q=''.join(o['current']for o in seq)+''.join(seq[-1]['next'])+'I'
        h=[]
        for o in seq:
            offset=a['remaining']-o['remaining']
            for j,x in enumerate(reversed(o['rows'][:o['garbage_rows']]),offset):
                if j==len(h):h.append((1023^x).bit_length()-1)
        times=[]
        for j,keys in enumerate(taps):
            b=advance(a,keys,q[j:],h[len(times):])
            if b['remaining']<a['remaining']:times.append(j+1)
            a=b
            result['locks']+=1
        assert times==v['witness']['digs'] and times[-2]<=6 and times[-1]<=v['W8']
        assert len(times)==v['k']+1
    return result

if __name__=='__main__':print(json.dumps(audit(sys.argv[1]),indent=2))
