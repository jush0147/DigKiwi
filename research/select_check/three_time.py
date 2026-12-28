"""three_time.py THREADS     Run from a checkout of `research/opus/trial-wide` with `digkiwi-decide` built: the time of a decision on 60 stored boards, twice over, the players taking turns."""
import json,subprocess,sys,time
B=[l for l in open('/home/user/digkiwi-headroom/research/headroom/console/boards.jsonl')]; T=sys.argv[1]
P={'Net':[],'Trial':['--trial'],'Trial wide':['--trial-wide']}; W={n:[] for n in P}
E={n:subprocess.Popen(['target/release/digkiwi-decide','--strategy','wide_v2','--samples','4','--threads',T,'--leaf',*(a)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) for n,a in P.items()}
for i,l in enumerate(B+B):
    for n,p in E.items():
        t=time.time(); p.stdin.write(l); p.stdin.flush(); p.stdout.readline(); W[n].append(1000*(time.time()-t))
for n,w in W.items(): w=sorted(w[8:]); print(f'{n}: mean {sum(w)/len(w):.0f} ms, half within {w[len(w)//2]:.0f}, 95% within {w[int(.95*len(w))]:.0f}, longest {w[-1]:.0f}')
