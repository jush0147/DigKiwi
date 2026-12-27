"""Validate each positive (exit, suffix) and form public menu upper bounds."""
from history_debt import *

def hypothetical(o,q,word,m,req):
    goal,h,src,hold,mask,k,g,n,*c=req
    # At k>=4 every letter used through lock ten has entered preview.
    seq=q[k:]+word
    rest=pool(o)
    for p in word:
        assert p in rest
        rest=rest.replace(p,'')or PIECES
    while len(seq)<6:
        seq+=rest[0]
        rest=rest[1:]or PIECES
    assert len(seq)==6
    while len(h)<g:h+='1'if h[-1]=='0'else '0'
    rows=[1023^(1<<int(z))for z in reversed(h)]+list(c)
    assert len(rows)<=20
    return dict(current=seq[0],next=list(seq[1:]),hold=hold,remaining=o['remaining']-m,
                locked=o['locked']+k,garbage_rows=g,rows=rows+[0]*(20-len(rows)))

def summarize(b,d):
    tasks=list(packets())
    lines=[]
    for start in range(0,len(tasks),2):
        raw=(b/f'suffixes0_{start}').read_text()
        lines.extend(raw.split('\n.\n')[:-1])
    levels=[(b/f'project{k}_0').read_text().splitlines() for k in (1,2,3)]
    data=[];masks=[];cert=[];refs=[];times=[];stock={}
    for idx,((key,o,v,req),line,*cuts) in enumerate(zip(tasks,lines,*levels,strict=True)):
        i,j,z,label,target,real,true_hole=key
        head,*routes=line.splitlines()
        n,low,high,states,cost=head.split()
        projections=[u.split()[1]for u in cuts]
        counts=[int(u.split()[2])for u in cuts]
        times.append([int(cost)]+[int(u.split()[3])for u in cuts])
        words=suffix(pool(o))
        assert int(n)==len(words) and req[0]+v['due'][6]==target
        series=[low,high,*reversed(projections)]
        fields=['low','high','K3','K2','K1']
        bits=[int(v,2)for v in series]
        assert all(len(z)==len(words)for z in series)
        assert all(not (x&~y)for x,y in zip(bits,bits[1:]))
        group=stock.setdefault((i,z),dict(i=i,hole=z,label=label,target=target,actual_hole=int(true_hole),
                    n=int(n),word=real,**dict.fromkeys(fields,0)))
        assert group['actual_hole']==true_hole
        for field,mask in zip(fields,bits):group[field]|=mask
        masks.append([i,j,z,*series])
        expected=[w for a,w in enumerate(words)if bits[0]>>a&1]
        assert len(expected)==len(routes)
        for word,route in zip(expected,routes,strict=True):
            tag,w,*moves=route.split()
            assert tag=='W' and w==word
            exit_board=hypothetical(o,req[2],word,v['due'][6],req)
            cert.append((exit_board,'',moves))
            refs.append([idx,word,moves])
        data.append(dict(i=i,exit=j,hole=z,n=int(n),**{k:m.bit_count() for k,m in zip(fields,bits)},
                         states=int(states),p1=counts[0],p2=counts[1],p3=counts[2]))
    outcomes=[]
    for (i,z),a in stock.items():
        ix=suffix(pool(tasks[next(j for j,t in enumerate(tasks)if t[0][0]==i)][1])).index(a['word'])
        assert a['low']==a['high']
        a['actual_word_hit']=int(bool((a['low']>>ix)&1))
        if a['actual_hole']:assert a['actual_word_hit']==int(a['label']=='yes')
        for name in fields:a[name]=a[name].bit_count()
        outcomes.append(a)
    print('menus',len(outcomes),'checks',len(cert),'times',np.sum(times,axis=0),flush=True)
    print('unconditional exclusions',[(z['i'],z['hole'])for z in outcomes if not z['high']],flush=True)
    for j in range(0,len(cert),192):
        for k,(steps,g,held) in enumerate(check(cert[j:j+192]),j):
            req=tasks[refs[k][0]][-1]
            assert len(steps)<=10-req[5] and sum(v['digs']for v in steps)==req[0]
            refs[k].append([v['keys']for v in steps])
    assert all(len(z)==4 for z in refs)
    table(d/'menus.csv',outcomes)
    table(d/'exits.csv',data)
    R.write(d/'masks.gz',masks)
    R.write(d/'routes.gz',refs)
if __name__=='__main__':summarize(*map(Path,sys.argv[1:]))
