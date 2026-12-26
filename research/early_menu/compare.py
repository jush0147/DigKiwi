"""Ablate shared-action clipping. Audit ties even with optimal tie breaking."""
from collections import Counter,defaultdict
import json,lzma
from study import pairs,strength,ZERO

def run():
    count=Counter()
    examples={}
    streams=(map(json.loads,lzma.open(p)) for p in ('evidence/bounds.xz','corrected/rows.xz'))
    for idx,((_,bounds),z) in enumerate(zip(*streams,strict=True)):
        truth=defaultdict(dict)
        for q,rows in z['data'].items():
            for b,arr in rows.items():
                for x,s in arr:
                    truth[z['q'].index(q)*10+x][b]=s
        groups=defaultdict(dict)
        for b,j,l,h in bounds:groups[j][b]=l,h,truth[j].get(b,ZERO)
        for j,d in groups.items():
            if len(d)<=2:continue
            count['groups']+=1
            scores={p:tuple(strength(*t) for t in zip(d[p[0]],d[p[1]])) for p in pairs(list(d))}
            low,high,best=map(max,zip(*scores.values()))
            low_loss,high_loss=[max(v[2] for v in scores.values() if v[k]==limit)<best for k,limit in enumerate([low,high])]
            count.update(lower_always_loses=low_loss,upper_always_loses=high_loss,both=low_loss and high_loss)
            simple=robust=s_map=r_map=False
            for pair,(l,h,t) in scores.items():
                if l!=low:continue
                plain=all(p==pair or v[1]<=low for p,v in scores.items())
                a,b=pair
                c=list(map(max,zip(d[a][0],d[b][0])))
                u={r:(list(map(min,c,v[1])) if r in pair else v[1]) for r,v in d.items()}
                clip=all(strength(u[r],u[s])<=low for r,s in scores)
                assert not plain or clip
                if not clip:continue
                assert t==best
                simple|=plain
                robust=True
                mapped=all(x>=v or y>=w for x,w,y,v in zip(*d[a][:2],*d[b][:2]))
                s_map|=plain and mapped
                r_map|=mapped
                if s_map:break
            count.update(simple=simple,robust=robust,simple_mapping=s_map,robust_mapping=r_map)
            for key,flag in [('clip',r_map and not simple and low<high and max(strength(l,l) for l,_,_ in d.values())<low),('both',low_loss and high_loss),('lower',low_loss),('upper',high_loss)]:
                if flag and (key not in examples or len(d)<len(examples[key][-1])):
                    examples[key]=[idx,j,z['q'][j//10],list(scores.values()),d]
    assert count['robust']==5537 and count['robust_mapping']==4373
    print(dict(count))
    for k,v in examples.items():print(k,json.dumps(v,separators=(',',':')))
if __name__=='__main__':run()
