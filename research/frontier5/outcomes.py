"""Post hoc. Certify both sides and check which opportunity was used after handoff."""
from policy5 import *

def effect(src,build,dst):
    records=[]
    for i,tape in tapes(src):
        alt,game=json.loads(gzip.decompress((src/f'{i:02}.json.gz').read_bytes()))
        if not alt:continue
        t=alt['t']
        start=tape[t]['observation']
        g=start['garbage_rows']
        top=start['rows'][g-5-alt['dig']:g-alt['dig']]
        for arm,trace in [('before',[r['observation'] for r in tape[t:]]),
                          ('after',[o for o,k in game['trace']])]:
            o=trace[1]
            v=o['garbage_rows']
            q=query(o,5)
            assert q[1]==''.join(start['next']) and o['rows'][v-5:v]==top
            actual=sum((trace[j+1]['remaining']-trace[j+2]['remaining'])<<(4-j) for j in range(5))
            records.append((i,arm,o,q,alt[arm],actual))
    qs=[r[3] for r in records]
    raw=solve(build,qs,True)
    assert raw==solve(build,qs)
    replay=[];expected=[];bygame=[];details=Counter()
    for r,line in zip(records,raw.splitlines(),strict=True):
        i,arm,o,q,bounds,actual=r
        lo,hi,p=decode(line)
        assert [lo,hi]==bounds and lo>>actual&1
        for a,path in p.items():
            replay.append((dict(o,next=o['next'][:4]+['I']),'',path))
            expected.append(a)
        if arm=='before':
            old=hi
            base=actual
            continue
        assert subset(old,lo)
        row=dict(i=i,wide_box=envelope(old),sub_box=envelope(lo),wide_actual=base,sub_actual=actual,
            wide_max=C[envelope(old)][-1],sub_max=C[envelope(lo)][-1],wide_dug=C[base][-1],sub_dug=C[actual][-1],
            exclusive=int(not old>>actual&1))
        bygame.append(row)
        for name in ('wide','sub'):
            details[name+'_attained']+=int(row[name+'_dug']==row[name+'_max'])
        details['novel_profile']+=row['exclusive']
        details['more_than_old_max']+=int(row['sub_dug']>row['wide_max'])
        details['total_max_gain']+=row['sub_max']-row['wide_max']
        details['total_actual_gain']+=row['sub_dug']-row['wide_dug']
    for a,(steps,g,h) in zip(expected,check(replay),strict=True):
        assert sum(s['digs']<<(4-j) for j,s in enumerate(steps))==a
        details['witness_locks']+=len(steps)
    details['witnesses']=len(replay)
    details['changed']=len(bygame)
    print(details)
    table(dst/'follow.csv',bygame)
    dump(dst/'frontiers.gz',raw.encode())
    (dst/'follow.json').write_text(json.dumps(details,indent=2)+'\n')
if __name__=='__main__':effect(*map(Path,sys.argv[1:]))
