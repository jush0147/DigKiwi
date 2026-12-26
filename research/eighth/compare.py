"""Rejoin the recorded interventions by original start and conditional draw."""
from execute import *
from diagnose import labels

def results(data,folder):
    refs=labels()
    extra={}
    for n in ('clean','cover'):
        for f in sorted((folder/n).glob('*.json.gz')):
            for ix,pair in json.loads(gzip.decompress(f.read_bytes())):
                for k,g in enumerate(pair):
                    if g:
                        key=(int(f.name.split('.')[0]),ix,n)
                        assert key not in extra
                        extra[key]=g
    pairs=[]
    for ((i,ix),r,o,orig,old),(info,ends,masks,s) in zip(games(),data,strict=True):
        ref=refs[i,ix]
        row=dict(i=i,t=ref['t'],draw=ix,hole=info['h'],distinct=len(ends),
                 constructive=sum(e.level==2 for e in ends),**s)
        row['late']=int(int(ref['force7'])+int(ref['force_min8'])>int(ref['wide8']))
        clean=extra.pop((i,ix,'clean'))
        cover=clean if s['cover']==s['clean'] else extra.pop((i,ix,'cover'))
        for tag,game in [('wide',orig),('first',old),('clean',clean),('cover',cover)]:
            assert game['trace'][:3]==orig['trace'][:3] and len(game['trace'])==24
            ds=[digs(game,n) for n in range(25)]
            for n in range(8,25):row[tag+'_d'+str(n)]=ds[n]
            for d in (7,8,9,10):
                row[tag+'_t'+str(d)]=ds.index(d) if d in ds else 25
            if tag in ['clean','cover']:
                end=ends[s[tag]]
                a=game['trace'][end.t][0]
                assert ds.index(7)==end.t and ds[8]>=6
                assert (a['hold'],a['garbage_rows'])==(end.held,end.g)
                assert tuple(a['rows'][end.g:end.g+len(end.rows)])==end.rows
                assert not any(a['rows'][end.g+len(end.rows):])
        assert row['wide_t8']==int(ref['wide8']) and row['first_t7']==int(ref['force7'])
        pairs.append(row)
    assert not extra
    return pairs

def aggregate(rows,names=('wide','first','clean','cover')):
    stats={}
    for name in names:
        r=stats[name]={}
        get=lambda key:[a[name+'_'+key] for a in rows]
        r['sum_digs']={j:sum(get(f'd{j}')) for j in range(8,25)}
        r['hits']={j:sum(x>=j for x in get('d24')) for j in [14,15,16]}
        r['by12']=sum(x<=12 for x in get('t8'))
        r['joint']=sum(a>=6 and b>=7 for a,b in zip(get('d8'),get('d10')))
        for d in (8,9,10):
            diff=[v-a['wide_t'+str(d)] for v,a in zip(get(f't{d}'),rows)]
            r[f't{d}']=[sum((z>0)-(z<0)==j for z in diff) for j in (-1,0,1)]
    return stats
