"""Where the search of width 3000 and list 40 loses the last board that can still finish in the fewest locks."""
import subprocess,os
def run(n,g,keep):
    e={**os.environ,'WIN':f'win{n}.txt','GAME':g,'FIRST':str(n)}
    if keep: e['KEEP']='1'
    return [l[1:].split(',') for l in subprocess.run(['./lk3','small.bin+cel4.bin','crossed','3000','40'],input=f'{g} {int(g)+1000}\n',capture_output=True,text=True,env=e).stdout.split() if l[0]=='#']
print('holes,seed,fewest,lost at lock,cause,rank when lost,boards,score past the cut,"worst rank later if kept","last rank if kept"')
for n in (6,8,10):
    if not os.path.exists(f'win{n}.txt'): continue
    rows=[l.strip().split(',') for l in open(f'win{n}.txt')]
    for l in open(f'w{n}.in'):
        g,_,_,T=l.split(); W=[r for r in rows if r[0]==g and len(r)==7]
        if not W or max(int(r[2]) for r in W)!=int(T)-1: print(f'{n},{g},{T},winners not computed'); continue
        for x in run(n,g,0):
            t,w,born,listed,left,rank,size=map(int,x[:7])
            if left==0:
                cause='width' if listed else 'list' if born else 'height' if all(r[4]=='1' for r in W if int(r[2])==t) else 'moves or height'
                break
        else: cause='kept to the end'
        k=run(n,g,1); r=[int(y[5]) for y in k if int(y[0])>=t]
        print(f'{n},{g},{T},{t},{cause},{rank},{size},{x[7]},{max(r)},{r[-1]}',flush=True)
