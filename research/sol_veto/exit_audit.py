"""Secondary diagnostic on already collected states. Never feeds selection."""
from proof import *


def reprove(v,s):
    # Independent integer-board transitions. Count O by drawing it as early
    # as possible in each possible residual/fresh bag, allowing it in Hold.
    def exits(h,j,left,k,board):
        assert k<=4
        column=FULL^v['rows'][v['g']-j-1]
        blanks=0
        for _ in range(k):
            if board&column==0:
                break
            blanks+=(~board&FULL).bit_count()
            board>>=10
        draws=(blanks+3)//4
        budget=161-v['n']-len(v['q'])
        if draws+v['r']-j>budget:
            return False
        o=int(h==1)
        mask=v['mask']
        for _ in range(draws):
            if mask&2:
                o+=1
                mask^=2
            else:
                mask&=mask-1
            mask=mask or 127
        return left+o>=draws
    can,n=possible(v,len(v['q']),s,exit_ok=exits)
    assert not can
    return n


def test(v,s):
    result=prefix(v,s,charge=True)
    if result['status']=='Excluded':
        result['independent_nodes']=reprove(v,s)
    return result


def run(split):
    output=[]
    for rec in json.load(gzip.open(DATA/(split+'_screen.json.gz'))):
        for e in rec['events']:
            o=e['o']
            a=e['check']
            if a['state']!='Open':
                continue
            if a['actions'][0]['status'] not in ('Excluded','Open'):
                continue
            row=dict(seed=rec['seed'],n=o['n'],original=a['actions'][0]['status'])
            row['state']=test(o,a['s'])
            if row['state']['status']=='Open':
                post,h,d,l,z=apply(o,e['inc'])
                assert o['g']>d
                v=dict(o,n=o['n']+1,r=o['r']-d,rows=post,g=o['g']-d,h=h,q=o['q'][1:])
                row['inc']=test(v,a['s']-z)
            output.append(row)
    print(split,Counter((x['original'],x['state']['status'],x.get('inc',{}).get('status')) for x in output),flush=True)
    return output


if __name__=='__main__':
    assert __debug__
    out={split:run(split) for split in ('dev','val','history')}
    path=HERE/'exit_audit.json'
    if '--write' in sys.argv:
        path.write_text(json.dumps(out,indent=2)+'\n')
    else:
        assert json.loads(path.read_text())==out
