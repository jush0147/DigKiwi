"""Post hoc. Compare constructive and upper envelopes on known previews."""
from single import *
def panels(src):
    for i in range(64):
        alt,game=json.loads(gzip.decompress((src/f'{i:02}.json.gz').read_bytes()))
        if not alt:continue
        t=alt['t']
        assert alt['dig']==0
        trace=gzip.decompress((src/f'{i:02}.jsonl.gz').read_bytes()).splitlines()
        o=json.loads(trace[t])['observation']
        g=o['garbage_rows']
        holes=''.join(str((1023^r).bit_length()-1) for r in o['rows'][:g][::-1][:4])
        src5=''.join(o['next'])
        for arm,child in enumerate([json.loads(trace[t+1])['observation'],game['trace'][1][0]]):
            v=child['garbage_rows']
            assert v>=4 and o['rows'][g-4:g]==child['rows'][v-4:v]
            assert src5==child['current']+''.join(child['next'][:4])
            rows=child['rows'][v:]
            while rows and not rows[-1]:rows.pop()
            yield i,arm,child,(holes,src5,child['hold'],v,len(rows),*rows)

def run_window(src,build,dst):
    cases=list(panels(src))
    payload=encode([*rules(),*(a[-1] for a in cases)])
    raw=subprocess.check_output([build/'window'],input=payload,text=True)
    assert raw==subprocess.check_output([build/'window','full'],input=payload,text=True)
    lines=iter(raw.splitlines())
    rows=[]; replay=[]; wanted=[]
    for i,arm,o,request in cases:
        row=dict(i=i,arm=('wide','sub')[arm])
        for k in range(1,6):
            line=next(lines)
            left,high=line.split('|')
            low,*path=left.split()
            lo,hi=int(low),int(high)
            assert lo<=hi<=min(k,4) and len(path)<=k
            if lo:
                # The final preview slot is hidden at decision time. Suppress
                # it even in the independent replay of these short witnesses.
                truncated=dict(o,next=o['next'][:4]+['I'])
                replay.append((truncated,'',path))
                wanted.append(lo)
            row['lo'+str(k)]=lo
            row['hi'+str(k)]=hi
        rows.append(row)
    assert next(lines,None) is None
    for need,(steps,g,h) in zip(wanted,check(replay),strict=True):
        assert sum(z['digs'] for z in steps)==need
    dump(dst/'window.gz',raw.encode())
    table(dst/'window.csv',rows)
    print(len(rows),len(replay),'witnesses',sum(len(p[-1]) for p in replay),'locks')
    for k in range(1,6):
        l,h='lo'+str(k),'hi'+str(k)
        a=Counter()
        for x,y in zip(rows[::2],rows[1::2]):
            a['wide' if x[l]>y[h] else 'sub' if x[h]<y[l] else 'equal' if x[l]==y[h]==x[h]==y[l] else 'open']+=1
        print(k,a)
if __name__=='__main__':run_window(*map(Path,sys.argv[1:]))
