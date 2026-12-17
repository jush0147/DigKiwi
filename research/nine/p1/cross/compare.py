from second import *
out=[]
for a in load(dev/'second.json'):
    if a['id']!=4: continue
    o=a['public']
    t=trial(o,[])
    assert t['LAYER'][0]==a['layer'] and t['decision']==a['decision']
    for count in (2,3):
        r,h=s.lock(o['board_bottom_up'],o['hold'],o['current_and_next_five'][0],['Left']*count+['HD'])
        roots=[x for x in t['ROOT'] if x['rows']==bits(r) and not x['hold']]
        assert len(roots)==1 and roots[0]['id']==13+count
        l=a['layer']
        z=next(x for x in l['roots'] if x['id']==13+count)
        assert z['finished']==2**30-1
        samples=[w for w,q in enumerate(l['queues']) if q[6]==0]
        sc=z['scores']
        mean=sum(sc)//30
        tail=sum(sorted(sc)[-10:])//10
        score=(7*mean+3*tail)//10
        assert [z['id'],score] in l['rank']
        out.append(dict(reveal=a['reveal'],left=count,root=roots[0],mean=mean,tail=tail,weighted=score,
            seven=[w for w,v in enumerate(sc) if v<8000],new_I=samples,chosen=z['id']==l['pick']))
(dev/'compare.json').write_text(json.dumps(out,indent=1)+'\n')
