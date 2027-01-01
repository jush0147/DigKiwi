"""Independent static upper bound, a matching controller and native input checks."""
from collections import defaultdict
from itertools import combinations_with_replacement as pairs
import sys
from worlds import BAGS, GOALS, cases, save, read, invoke, replay_task
from geo import blocks

def partitions(obs):
    if not obs:
        yield ()
        return
    head,*tail=obs
    for p in partitions(tail):
        yield ((head,),)+p
        for j,t in enumerate(p):yield p[:j]+((head,)+t,)+p[j+1:]

def relaxed(board,held,queue,holes):
    # Ignore movement altogether. The lowest cell of a dig fixes its translation.
    layer={(board,held,None)}
    for cur,hole in zip(queue,holes):
        layer={(b,cur if p==old else old,act or (p,b))
               for v,old,act in layer for p in {cur,old}
               for x,b in blocks(v,p) if x==int(hole)}
    return {act for v,h,act in layer}

def public(w,t):
    o,u,s=w
    return u,(o+s)[:t+1]

def choices(w,paths,t=0):
    # A lower bound. Keep the entry register unchanged after refill.
    # Each public node uses at most two distinct actions.
    if not paths:return {}
    if not paths[0][1]:return {i:[] for i,p in paths}
    groups=defaultdict(lambda:defaultdict(list))
    for i,p in paths:groups[public(w[i],t)][p[0][-1]].append((i,p[1:]))
    result={}
    for menus in groups.values():
        options=[]
        for k,d in menus.items():
            options.append({i:[k]+seq for i,seq in choices(w,d,t+1).items()})
        result.update(max((a|b for a,b in pairs(options,2)),key=len))
    return result

def analyze(tag):
    w=cases(tag)
    roots=list(read(tag+'-roots'))
    full=list(read(tag+'-paths'))
    z,=[j for j,r in enumerate(roots) if tuple(r[2])==GOALS[tag] and r[0]==BAGS[tag][0]]
    print(tag,'roots',len(roots),'plans',len(full),'target',z,roots[z])
    native=defaultdict(set)
    for i,j,p in full:native[i,j].add((p[0][0],tuple(p[0][1])))
    possible=defaultdict(set)
    for i,(o,u,s) in enumerate(w):
        for j,(_,held,b,_) in enumerate(roots):
            possible[i,j]=relaxed(tuple(b),held,BAGS[tag][2:]+u,o+s)
            assert native[i,j]<=possible[i,j]
        assert len(possible[i,z])==1 and possible[i,z]==native[i,z]
    save(tag+'-upper',[[i,j,sorted(opts)]for (i,j),opts in possible.items() if opts])
    old=sorted({o for o,u,s in w})
    us=sorted({u for o,u,s in w})
    acts=sorted(set().union(*(possible[i,z]for i in range(len(w)))))
    print('actions',acts)
    sigs=[]
    for o in old:
        indices=[i for i,r in enumerate(w)if r[0]==o]
        common=set.intersection(*({j for j in range(len(roots)) if possible[i,j]} for i in indices))
        assert common=={z}
        sig=[]
        for u in us:
            words=[(w[i][2],acts.index(next(iter(possible[i,z]))))for i in indices if w[i][1]==u]
            assert len(words)==len({a for s,a in words})==2
            print(o,u,*words)
            sig.append(tuple(sorted(a for s,a in words)))
        sigs.append(tuple(sig))
    assert len(set(sigs))==len(old)
    if tag=='twenty':
        outside=[(i,j)for (i,j),opts in possible.items() if opts and j!=z]
        assert {i for i,j in outside}=={13}
        print('other roots',outside)

    def upper(group):
        # At z, after learning U, the first dig has only two answer branches.
        count=0
        for u in us:
            sets=[{i for i,(o,v,s)in enumerate(w)
                   if o in group and u==v and a in possible[i,z]} for a in acts]
            count+=max(len(x|y)for x,y in pairs(sets,2))
        return count

    book=[]
    best=[]
    for M in range(1,len(old)+1):
        # At most M labels at z. The report gives the bound for alternative z.
        score,par=max((sum(upper(g)for g in p),p)for p in partitions(old)if len(p)<=M)
        plans={}
        slots={}
        for label,g in enumerate(par):
            slots.update({o:label for o in g})
            outcome=choices(w,[(i,p)for i,j,p in full if j==z and w[i][0]in g])
            assert len(outcome)==upper(g)
            plans.update(outcome)
        assert len(plans)==score
        best.append(score)
        print('M',M,score,par,'lost',sorted(set(range(len(w)))-set(plans)))
        book.append([M,z,slots,sorted(plans.items())])
    assert best==([4,5,6] if tag=='six' else [14,16,18,19,20])
    if tag=='twenty':
        # Counterfactual. U is known immediately BEFORE the lock-43 question.
        # Store the J partition using two questions at locks 41,42.
        early={}
        all_found={}
        for idx,u in enumerate(us):
            codes={o:sorted({s[idx]for s in sigs}).index(s[idx])for o,s in zip(old,sigs)}
            assert len(set(codes.values()))==3
            early[u]=codes
            for k in range(3):
                group=[(i,p)for i,j,p in full if j==z and w[i][1]==u and codes[w[i][0]]==k]
                all_found.update(choices(w,group))
        start=early['J']
        for code in set(start.values()):
            for u in us:
                assert len({early[u][o]for o in old if start[o]==code})<=2
        assert len(all_found)==20
        print('early U',start,early,len(all_found))
        book.append([3,z,early,sorted(all_found.items())])
    save(tag+'-plans',book)

def confirm(tag,deep):
    roots=list(read(tag+'-roots'))
    w=cases(tag)
    jobs=[]
    raw={(i,j,tuple(k for p,b,k in path)):path for i,j,path in read(tag+'-paths')}
    physical={}
    for (i,j,keys),path in raw.items():
        o,u,s=w[i]
        before=roots[j][2]
        for t,(p,b,k) in enumerate(path):
            code=(t,(o+s)[t],tuple(before),p,tuple(b),(BAGS[tag][2:]+u)[t])
            assert physical.setdefault(code,k)==k
            before=b
    for M,j,slots,plans in read(tag+'-plans'):
        nodes=defaultdict(set)
        early='J' in slots
        entry=slots['J'] if early else slots
        width=(len(set(entry.values()))-1).bit_length()
        assert width<=3-int(early)
        for i,keys in plans:
            o,u,s=w[i]
            # Serial binary encoding of the class, ending at lock 43.
            mem=0
            for shift in reversed(range(width)):
                mem=2*mem+((entry[o]>>shift)&1)
                assert mem<M
            assert mem==entry[o]
            if early:mem=slots[u][o]
            assert mem<M and (i,j,tuple(keys))in raw
            for t,k in enumerate(keys):
                node=mem,public(w[i],t),tuple(keys[:t])
                nodes[node].add(k)
            jobs.append(replay_task(tag,i,[roots[j][-1]]+keys))
        assert max(map(len,nodes.values()))<=2
        if M==len(slots):assert len(plans)==len(w)
    if deep:
        save(tag+'-input',jobs)
        save(tag+'-trace',invoke('verify',jobs))
    locks=0
    for obj,job,(name,tr,end) in zip(jobs,read(tag+'-input'),read(tag+'-trace'),strict=True):
        assert obj==job and obj['tag']==name and len(tr)==len(job['keys'])
        i=int(name.split('-')[-1])
        o,u,s=w[i]
        assert tr[31][1]==8 and tr[32][:2]==[17,9]
        assert all(d+g==26 and d<=23 for d,g,*_ in tr[40:43])
        assert all(''.join(row[5])==job['pieces'][j+2:j+7]for j,row in enumerate(tr[40:43],40))
        assert tr[42][:3]==[23,3,[103]+[0]*14] and tr[42][7]==0
        assert ''.join([tr[42][3],tr[42][4]]+tr[42][5])==BAGS[tag]
        assert tr[43][:3]==[23,9,list(GOALS[tag])+[0]*(15-len(GOALS[tag]))]
        assert tr[43][5][-1]==u and end[0]==23+len(o+s)
        assert all(row[8]==1 for row in tr[43:])
        j,=[idx for idx,root in enumerate(roots)if root[-1]==job['keys'][42]]
        for r,(p,b,k) in enumerate(raw[i,j,tuple(job['keys'][43:])],43):
            assert tr[r][6]==p and (tr+[end])[r+1][2]==b+[0]*(15-len(b))
        locks+=len(tr)
    print('all plan replays',len(jobs),locks)

if __name__=='__main__':
    for tag in BAGS:
        analyze(tag)
        confirm(tag,sys.argv[1:]==['deep'])
