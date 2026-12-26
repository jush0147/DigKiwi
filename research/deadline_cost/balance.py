"""Exact sums over starts. Terminal paths contribute zero to later changes."""
from fractions import Fraction as F
from pathlib import Path
import csv,json,sys

def tabulate(dst):
    records=list(csv.DictReader((dst/'ledger.csv').open()))
    picks={r['i']:r for r in csv.DictReader((dst/'picks.csv').open())}
    result={}
    for arm in ['wide','single','pick']:
        data=[r for r in records if (int(r['picked']) if arm=='pick' else r['arm']==arm)]
        roots=[r for r in data if r['lock']=='1']
        n=len(roots)
        assert len({r['i'] for r in roots})==n==sum(int(r['terminal']) for r in data)
        def total(k,rows):return sum((F(r[k]) for r in rows),F(0))
        loss=[total('loss',[r for r in data if int(r['lock'])==j]) for j in range(1,11)]
        noise=[total('innovation',[r for r in data if int(r['lock'])==j]) for j in range(1,11)]
        assert all(F(r['innovation'])==0 for r in data if int(r['lock'])>=5)
        success=sum(int(picks[r['i']][arm+'_d10'])>=7 for r in roots)
        assert total('V',roots)-sum(loss)+sum(noise)==success
        final=[r['i'] for r in data if int(r['lock'])==10 and F(r['loss'])]
        certain=[r['i'] for r in roots if F(r['Q'])==1]
        def reach(ids):return {str(j):sum(int(picks[i][arm+'_d'+str(j)])>=7 for i in ids) for j in [10,12]}
        result[arm]=dict(n=n,optimal=total('V',roots),first=total('Q',roots),achieved=success,
            loss=loss,innovation=noise,later_loss=sum(loss[1:]),observed_shift=sum(noise),
            certain=certain,certain_hits=reach(certain),lost_at_ten=final,lost_at_ten_hits=reach(final))
    (dst/'balance.json').write_text(json.dumps(result,indent=2,default=str)+'\n')

if __name__=='__main__':tabulate(Path(sys.argv[1]))
