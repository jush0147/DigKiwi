import re, statistics as st
v={}; k=None
for l in open('out.txt'):
    if l.startswith('>>>'): _,a,s=l.split(); k=(a,s[5:])
    m=re.search(r'rows/lock ([\d.]+) .*pieces/100 ([\d.]+) se ([\d.]+)',l)
    if m: v[k]=tuple(map(float,m.groups()))
seeds=[s for a,s in v if a[0]=='b']
print('seed 20261232 rows a lock', v['base_256_48','20261232'][0], v['replan_128_32','20261232'][0], '(Neon 0.53020 0.53645)')
d=[]
for s in seeds:
    if s=='20261232': continue
    b,r=v['base_256_48',s],v['replan_128_32',s]; d.append(r[1]-b[1]); print(s,b[1],r[1],f'{d[-1]:+.2f}')
m,se=st.mean(d),st.stdev(d)/len(d)**.5
se2=(sum(v[a,s][2]**2 for a,s in v if s!='20261232'))**.5/4
print(f'new seeds: base {100/st.mean(v["base_256_48",s][0] for s in seeds if s!="20261232"):.2f}, replan {100/st.mean(v["replan_128_32",s][0] for s in seeds if s!="20261232"):.2f}, difference {m:+.2f}, se from the 4 pairs {se:.2f}, from the chunks {se2:.2f}')
print(f'off from -1.18 by {(m+1.18)/(se2**2+.30**2)**.5:+.2f} standard errors')
w=[1/.30**2,1/se2**2]; print(f'both together {(-1.18*w[0]+m*w[1])/sum(w):+.2f} se {sum(w)**-.5:.2f}')
