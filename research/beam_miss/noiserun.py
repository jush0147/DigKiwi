"""Resumable: whole new games, every rule on the same seeds. look.csv: rule-width, pieces seed, holes seed, locks, seconds"""
import os, subprocess, time
from concurrent.futures import ThreadPoolExecutor
out='look.csv'
rules=[('plain','3000',{}),('look4','750',{'LOOK':'4'})]
rules2=[(f'noise{i}','3000',{'NOISE':str(i)}) for i in (1,2,3,4)]
done={tuple(l.split(',')[:2]) for l in open(out)} if os.path.exists(out) else set()
jobs=[(f'{n}-{w}',w,e,986000+i) for R,N in ((rules2,60),) for i in range(1,N+1) for n,w,e in R if (f'{n}-{w}',str(986000+i)) not in done]
def job(j):
    n,w,e,s=j
    if time.time()>float(os.environ['END']): return
    t=time.time()
    r=subprocess.run(['./lk2','small.bin+cel4.bin','crossed',w,'40'],input=f'{s} {s+1000}\n',capture_output=True,text=True,env={**os.environ,**e},check=True)
    open(out,'a').write(f'{n},{r.stdout.strip()},{time.time()-t:.1f}\n')
with ThreadPoolExecutor(3) as ex: list(ex.map(job,jobs))
