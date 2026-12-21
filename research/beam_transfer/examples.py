"""Extract public states from two frozen archives. Positions are 1-based."""
import lzma
from pathlib import Path
def show(file,count,arm_id,requests):
    with lzma.open(file,'rt') as f:
        for game in range(1,1+max(requests)):
            tag,seed,src,holes=next(f).split()
            for i in range(count):
                flag,arm,n,*_=next(f).split()
                d=0
                for j in range(1,int(n)+1):
                    line=next(f)
                    if arm!=arm_id or game not in requests:continue
                    g,h,b,*v=line.split()
                    g,h=int(g),int(h)
                    v=list(map(int,v))
                    if j in requests[game]:
                        a=j-1+(h!=7)
                        print(file,game,arm,j,'rows',f'{d+1}..{d+g}',holes[d:d+g],
                            'hold','IJLOSTZ-'[h],'queue',src[a:a+6],'board',b,'cmd',v[0],'backup',v[1],'lines',v[-2],'dig',v[-1],
                            'age3_net',v[7]-v[17] if arm=='T' else '-')
                    d+=v[-1]
show(Path('../refill_windows/trial.xz'),6,'F',{5:[147,148],13:[144,145]})
show(Path('trial.xz'),7,'T',{1:range(43,48),4:[22,23]})
