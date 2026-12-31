"""Can any six-lock rescue also match Wide at the following hole? Ex post only."""
from exits import jobs,endpoint,emit,inputs,sys,Path,json,strip
import csv
from collections import defaultdict,Counter

def first(log):
    by=defaultdict(list)
    for a in open(log):
        row=a.split()
        if row[0]=='B':i=int(row[1])
        if row[0]=='R':by[i].append([list(map(int,row[j:j+4])) for j in range(1,len(row),4)])
        if row[0]=='E':assert row[4]=='1'and len(by[i])==int(row[3])
    return by

def second(log):
    cases={}
    for a in open(log):
        row=a.split()
        if row[0]=='B':key=row[1];p=[]
        if row[0]=='R':p.append([list(map(int,row[j:j+4])) for j in range(1,len(row),4)])
        if row[0]=='E':
            assert row[1]==key and len(p)==int(row[3])
            cases[key]=p,row[4]=='1'
    return cases

def list_all(log):
    paths=first(log)
    for job,s,q,_ in jobs(64):
        i,t,x=s['game'],s['t'],s['next_hole']
        if s['C8']<=s['W8']:continue
        r,_,_=inputs(i)
        tape=''.join(v['observation']['current']for v in r[t:t+s['W8']])
        assert tape[:6]==q[:6]
        starts=defaultdict(list)
        for route in paths[i]:
            j,a,u=endpoint(job,route)
            if j+1+strip(a,x)<=s['W8']:starts[j,a,u].append(route)
        for k,((j,a,u),pres)in enumerate(starts.items()):
            yield (f'{i}_{k}',u,a,[x],tape[j:]),pres

def combos(log,more):
    by=second(more)
    groups=defaultdict(list)
    unfinished=set()
    unfinished_chosen=set()
    for (key,*_),pres in list_all(log):
        i=int(key.split('_')[0])
        suffixes,done=by.pop(key)
        if not done and not suffixes:
            unfinished.add(i)
            if inputs(i)[2]['first']['route'] in pres:unfinished_chosen.add(i)
        if suffixes:groups[i].append([pres,suffixes])
    assert not by
    for _,s,_,_ in jobs(64):
        i=s['game']
        if s['C8']<=s['W8']:continue
        print(json.dumps(dict(**s,unresolved=i in unfinished,unclear_fixed=i in unfinished_chosen,groups=groups[i]),separators=(',',':')))
if __name__=='__main__':
    if sys.argv[1]=='make':emit(x for x,_ in list_all(sys.argv[2]))
    else:combos(*sys.argv[2:])
