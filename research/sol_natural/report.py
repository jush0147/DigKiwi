import gzip,csv
from run import *


def compare(r,s):
    c,d=s
    t=r['second'][c]
    alt=r['first']['nodes'][c]
    o=t['obs']
    rows,_=lock(o['board_bottom_up'],o['hold'],o['current_and_next_five'][0],alt)
    ids=[z['id'] for z in t['roots'] if z['hold']==('Hold' in alt)
         and z['rows']==bits(rows)[:len(rows)]]
    info=dict(event=s,alternative=alt,chosen=t['action'],matched=ids)
    if not t['scores']:
        return dict(info,stage='no rank')
    ranked=[i for i in ids if str(i) in t['scores']]
    if not ranked:
        return dict(info,stage='shortlist' if ids else 'generation')
    layer=t['layer']
    a=min((t['scores'][str(i)] for i in ranked),key=lambda x:x['weighted'])
    b=t['scores'][str(layer['pick'])]
    sims={i for i,q in enumerate(layer['queues']) if q[6]==BAG.index(d)}
    na,nb=[len(sims.intersection(z['hits'])) for z in [a,b]]
    return dict(info,alt=a,pick=b,samples=len(sims),hits=[na,nb],
                stage='unsampled' if not sims else 'search' if not na else 'score' if not nb else 'check')


def summary(split):
    records=[]
    detail={}
    for a in panel(split):
        name=HERE/'data'/f"{split}{a['source_index']:02}"
        r=json.load(gzip.open(name.with_suffix('.json.gz')))
        e=r['e']
        assert a['case_id']==r['id'] and a['entry']==e
        o=entry(a)
        den=len(support(o))
        f=r['free']
        x=r.get('first',f)
        y=r.get('two',x)
        assert 'first' in r or f['U']==0
        audit={}
        if x['L']>y['U'] or f['L']>x['U']:
            audit=json.loads(name.with_suffix('.audit.json').read_text())
        u=min(f['U'],audit.get('compat',{}).get('U',den))
        yl=y['L']
        xl=max(x['L'],yl)
        fl=max(f['L'],xl)
        assert fl<=u and xl<=x['U'] and yl<=y['U']
        mid=e['r_true']>e['g_vis']
        assert mid==(e['w_true']>=0)
        info=dict(id=name.name,group='mid' if mid else 'dead',n=e['pieces_locked_n'],
                  r=e['r_true'],w=e['w_true'],g=o['garbage'],D=den,
                  unknown=sum(v['status']=='UNKNOWN' for v in r['free_table'].values()),
                  world=f['U'],F=fl,FU=u,A=xl,AU=min(u,x['U']),B=yl,BU=min(u,y['U']),
                  loss1=max(0,fl-x['U']),loss2=max(0,xl-y['U']),
                  liveA=max(x['live_L'],y['live_L']) if mid else '',liveB=y['live_L'],
                  cpu=round(r['cpu']+sum(v.get('cpu',0) for v in audit.values()),3),rss=r['rss'])
        records.append(info)
        detail[name.name]=[compare(r,s) for s in x['events'] if r['two_table'][s]['status']=='UNSAT']
        print(*info.values())
    with open(split+'.csv','w') as f:
        w=csv.DictWriter(f,fieldnames=records[0],lineterminator="\n")
        w.writeheader()
        w.writerows(records)
    Path(split+'.json').write_text(json.dumps(detail,indent=2)+'\n')
    print('CPU',sum(z['cpu'] for z in records),'support',sum(z['D'] for z in records))


if __name__=='__main__':
    summary(sys.argv[1])
