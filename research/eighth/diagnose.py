"""Tape oracle. Neither Wide's deadline nor the recorded next bag is a policy input."""
from position import *

def labels():
    return {(int(r['i']),int(r['draw'])):r for r in csv.DictReader((BASE/'diagnostic/exit.csv').open())}

def probes(data):
    refs=labels()
    for (k,r,o,game,old),(info,ends) in zip(games(),data,strict=True):
        b=refs[k]
        lim=int(b['wide8'])
        assert r['remaining']-game['trace'][lim-1][0]['remaining']==7
        assert r['remaining']-(game['trace'][lim][0]['remaining'] if lim<24 else game['remaining'])==8
        assert lim>=10
        if int(b['force7'])+int(b['force_min8'])<=lim:continue
        tape=''.join(v[0]['current'] for v in game['trace'])
        assert tape[3:10]==packet(o,r['remaining']-o['remaining'])[0][1:]
        yield k,lim,info['h'],ends,tape

def rescue(data,build,forward=False):
    probes123=list(probes(data))
    assert len(probes123)==123
    result={}
    for level in [2,1]:
        remain=[]
        for k,lim,h,ends,tape in probes123:
            if k in result:continue
            options=sorted((e for e in ends if e.level>=level and e.t<lim),key=lambda e:e.burden(h))
            remain.append((k,lim,h,options,tape))
        while remain:
            todo=[]; queries=[]
            for k,lim,h,options,tape in remain:
                if options:
                    e=options[0]
                    queries.append(e.query(level,h,tape[e.t:lim]))
                    todo.append((k,lim,h,options,tape))
            remain=[]
            for (k,lim,h,options,tape),steps in zip(todo,reach(build,queries,forward),strict=True):
                if steps:result[k]=(level,options[0],steps)
                else:remain.append((k,lim,h,options[1:],tape))
    return {k:result.get(k,(0,None,[])) for k,*_ in probes123}
