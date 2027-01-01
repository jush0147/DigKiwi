"""Audit projected state and produce native, short answers to the examples."""
import sys
from collections import defaultdict,Counter
from itertools import combinations
from witnesses import items
from native import read,save,run,worlds
from exhibit import route_to_seam,task
from graph import bits,union
from pack import Problem
from machine import controller,decode
from families import chain

def show(base,tag,d,inputs,prob,paths):
    # The same data, in native search order. No solver indices are assumed.
    print(tag,'prefixes',len(paths),'worlds',list(bits(union(d.values()))))
    for j,p in enumerate(paths):
        print(j,' '.join(inputs[p]),''.join(a[0] for a in p),
              [prob.ids[p[:i]][2] for i in range(1,len(p)+1)],
              list(bits(d[p])))
    if tag in ('history','rise'):
        j=0 if tag=='history' else 1
        test=(72,45,57) if j==0 else (2,42,27)
        # Each of the three worlds forces a distinct exit at a common projected state.
        first=[]
        last=[]
        for xy in test:
            good=[p for p in paths if d[p]>>xy&1]
            assert len(good)==2 and all(len(p)==4 for p in good)
            first.extend(prob.ids[p[:-1]] for p in good)
            assert len({p[-1] for p in good})==1
            last.append(good[0][-1])
        assert len(set(last))==3
        assert len({(t,n,h,b) for t,n,G,h,b in first})==1
        assert {s[2] for s in first}==({7} if j==0 else {7,8})
        print('forced',test,'before last',sorted(set(first)),'exits',last)
    else:
        assert len(paths)==10
        for xy in (69,85,95):
            group=[p for p in paths if d[p]>>xy&1]
            assert len(group)==3
        assert len({prob.codes[3][p[:-1]] for p in paths if d[p]>>69&1})==1

    for cap in (1,2):
        fam=chain(prob,cap)
        values=[max(m.bit_count()for m in f) for f in fam]
        print('M',cap,'maxima',values)
        if cap==1:
            assert values=={'history':[16,15,15,15,15],'rise':[23,23,22,22,22],
                            'roof':[6]*5}[tag]
            if tag=='roof':
                target=sum(1<<xy for xy in (69,85,86,95,96,97))
                for j,f in enumerate(fam):
                    n=max((m&target).bit_count() for m in f)
                    assert n==(6 if j<4 else 5)
                print('roof required',list(bits(target)),'maxima',6,6,6,6,5)
        else:
            assert min(values)==union(d.values()).bit_count()
        for j,options in enumerate(fam):
            # Include a compact policy for every maximal success set.
            for m,mask in options.items():
                code,machine=controller(prob,j,cap,mask)
                assert machine[code[()],0][0]==m
                selected=defaultdict(list)
                for xy in bits(m):
                    p=decode(prob,code,machine,xy)
                    assert d[p]>>xy&1
                    selected[paths.index(p)].append(xy)
                base.append([tag,cap,j,list(bits(m)),sorted(selected.items())])
            if cap==1 and j<3:
                print('plan',j,base[-len(options)][-1])

def verify(deep=False):
    history={tag:v for tag,*v in read('starts')}
    logs=iter(read('found'))
    tasks=[]
    check=[]
    examples=[]
    plans=[]
    for tag,a,k,i,z,u,left,w,h,us,(piece,held,after,raw) in items():
        steps,pieces,holes,cards=history[tag]
        assert len(steps)==k and cards==held+w[2:] and holes[-3:]==h
        assert pieces[-6:]==w[1:] and steps[-1][-1]==after
        expected=defaultdict(int)
        for full,at,maps in raw:
            path=tuple((p,*b)for p,b in full[:3+int(at<3)])
            for xy,mask in maps:
                if mask>>us.index(u)&1:
                    expected[path]|=1<<xy
        prefix=None
        count=0
        ways={}
        d=defaultdict(int)
        for xy in worlds(h):
            name,v,start,found,_,_=next(logs)
            assert name==tag and int(v)==xy and len(start)==k
            if prefix is None: prefix=start
            assert prefix==start
            compared=[]
            for moves,ends in found:
                path=route_to_seam(after,moves)
                compared.append([[[p,b]for p,b,_ in moves],sum(1<<us.index(c)for c,r in ends)])
                if u not in dict(ends):continue
                key=dict(ends)[u]
                d[path]|=1<<xy
                action=[key for _,_,key in moves]
                assert ways.setdefault(path,action[:len(path)])==action[:len(path)]
                name=tag+'-'+str(len(tasks))
                tasks.append(task(name,pieces,holes,xy,u,prefix,action+([key] if key else [])))
                check.append((tag,k,path,xy,after,cards,u,left))
            assert sorted(compared)==sorted([r,m]for r,at,ms in raw for q,m in ms if q==xy)
            count+=len(compared)
        assert d==expected
        print(tag,'file',a,'lock',k,'permutation',i,'z',z,'post',after,cards,u,
              'trigger',prefix[-1],'all native prefixes',count)
        prob=Problem(d,(after,held,w[2:],left),3)
        show(plans,tag,d,ways,prob,list(d))
        examples.append((tag,prob))
    assert next(logs,None) is None
    save('policies',plans)
    if deep:
        save('replays',tasks)
        run('verify','replays','traces')
    locks=0
    prob=dict(examples)
    for ref,saved,(name,tr,end),(tag,k,path,xy,b,cards,u,left) in zip(
            tasks, read('replays'),read('traces'),check,strict=True):
        assert ref==saved and ref['tag']==name and len(tr)==len(ref['keys'])
        assert tr[k-1][7]==0 and tr[k][0]==100-left and tr[k][1]==9
        assert tr[k][3:6]==[cards[0],cards[1],list(cards[2:]+u)]
        for j in range(len(path)+1):
            t,d,G,hold,board=prob[tag].ids[path[:j]]
            assert j==t and tr[k+j][:4]==[100-left+d,G,list(board)+[0]*(15-len(board)),hold]
            if j<len(path):
                assert tr[k+j][6]==path[j][0]
        assert end[0]==105-left and len(tr)<=k+6
        locks+=len(tr)
    print('replayed',len(tasks),'locks',locks)
if __name__=='__main__':
    verify(sys.argv[1:]==['deep'])
