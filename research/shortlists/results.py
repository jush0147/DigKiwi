"""Percentile uncertainty from resampling whole starts. Fixed contrasts."""
from boards import *
def readcsv(d,name):
    return [{k:int(v) for k,v in r.items()} for r in csv.DictReader((d/(name+'.csv')).open())]

def stats(d,n):
    import numpy as np
    pick=np.random.default_rng(420656).integers(n,size=(10000,n))
    def total(data,f):return np.bincount([z['i'] for z in data],weights=[f(z) for z in data],minlength=n)
    def point(data,num,den=lambda z:1):
        a,b=total(data,num),total(data,den)
        def ratio(a,b):return a.sum(axis=-1)/b.sum(axis=-1)
        assert b.sum()>0 and b[pick].sum(axis=-1).min()>0
        return [round(float(x),9) for x in [ratio(a,b),*np.quantile(ratio(a[pick],b[pick]),[.025,.975])]]
    def contrasts(data):
        res=dict(n=len(data))
        for k in ['full','fixed','holes1','holes2','pieces1','pieces2']:
            res[k]=point(data,lambda z:z[k]/z['den'])
        for m in ['1','2']:
            res['gap'+m]=point(data,lambda z:(z['holes'+m]-z['pieces'+m])/z['den'])
        # 'holes' holds holes fixed and varies pieces. Reverse for 'pieces'.
        for k,v in [('holes','change_pieces'),('pieces','change_holes')]:
            res[v+'_flip']=point(data,lambda z:z[k+'Flip']/z[k+'Den'])
            res[v+'_clash']=point(data,lambda z:z[k+'Clash']/z[k+'Den'],lambda z:z[k+'Both']/z[k+'Den'])
        return res
    def swaps(data):
        res=dict(n=len(data))
        for k in ('hole34','piece34','piece56'):
            for tag in ['flip','both','clash']:res[k+'_'+tag]=sum(z[k+'_'+tag] for z in data)
            res[k+'_changes']=point(data,lambda z:z[k+'_flip']/4)
            res[k+'_conditional']=point(data,lambda z:z[k+'_clash'],lambda z:z[k+'_both'])
            res[k+'_conflict']=point(data,lambda z:z[k+'_clash']/4)
            if k!='hole34':
                res[k+'_contrast']=point(data,lambda z:(z['hole34_clash']-z[k+'_clash'])/4)
        return res
    a=readcsv(d,'atlas')
    info=dict(n=len(a),needs=Counter(z['need'] for z in a),relaxed_needs=Counter(z['relaxed_need'] for z in a),
              masks_open=sum(z['gap'] for z in a),unions_open=sum(z['possible']!=z['relaxed'] for z in a))
    for k in ['possible','one','two','two_new','refine']:
        info[k]=point(a,lambda z:z[k]/z['n'])
        info[k+'_missing']=sum(z[k]<z['possible'] for z in a)
    for k in ['direct','two_new','refine']:
        info[k+'_hit']=sum(z[k+'_hit'] for z in a)
        info[k+'_nodes']=sum(z[k+'_nodes'] for z in a)
        info[k+'_lost']=point(a,lambda z:z['realized']-z[k+'_hit'])
    info['two_loss']=point(a,lambda z:(z['possible']-z['two'])/z['n'])
    info['refine_loss']=point(a,lambda z:(z['possible']-z['refine'])/z['n'])
    info['refine_extra']=point(a,lambda z:(z['two']-z['refine'])/z['n'])
    out=dict(games=n,atlas=info)
    for tag in ('','_hi'):
        out['cross'+tag]=contrasts(readcsv(d,'cross'+tag))
        out['swap'+tag]=swaps(readcsv(d,'swap'+tag))
    (d/'stats.json').write_text(json.dumps(out,indent=2)+'\n')
    print(info,flush=True)
    return out

if __name__=='__main__':stats(Path(sys.argv[1]),int(sys.argv[2]))
