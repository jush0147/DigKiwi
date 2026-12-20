"""Paired event study. Reference time is the first change in an opening."""
from pathlib import Path
import csv
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
import numpy as np

D=Path(__file__).resolve().parent/'results'
rows=list(csv.DictReader((D/'horizon.csv').open()))
seq=np.array([int(x['branch'])-int(x['wide']) for x in rows]).reshape(-1,30)
assert seq.shape==(73,30)
x=np.arange(1,31)
m=seq.mean(axis=0)
boot=np.random.default_rng(15608).choice(len(seq),size=(10000,len(seq)))
lo,hi=np.quantile(seq[boot].mean(axis=1),[.025,.975],axis=0)
events=list(csv.DictReader((D/'interventions.csv').open()))
durations=np.array([[int(e[a+'_cost'+str(k)]) for a in 'wb' for k in (6,7)] for e in events])
widths=durations.mean(axis=0).reshape(2,2)
navy='#152d43'
grey='#486071'
green='#057667'
red='#bd462e'
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'text.color':navy,
                     'axes.labelcolor':grey,'xtick.color':grey,'ytick.color':grey})
fig,(a,b)=plt.subplots(1,2,figsize=(12.8,5.45),gridspec_kw={'width_ratios':[1.32,1]})
fig.subplots_adjust(left=.068,right=.964,top=.740,bottom=.24,wspace=.29)
fig.text(.052,.902,'An early lead disappears at the next hole',fontsize=20,weight='bold')
fig.text(.052,.839,'73 of 80 paired openings changed course. Both arms received the same piece and hole streams.',fontsize=12,color=grey)
for ax in (a,b):
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0,pad=5)
    ax.set_axisbelow(True)
a.grid(axis='y',color='#e4e9eb')
a.fill_between(x,lo,hi,color='#dae6ec')
a.axhline(0,color=grey,lw=.9)
a.plot(x,m,color=navy,lw=2.5)
a.set_title('Extra digs relative to Wide',loc='left',pad=14,fontsize=13,weight='bold',color=navy)
a.set_xticks([1,4,8,12,16,20,24,28,30])
a.set_yticks([-2,-1,0,1])
a.set_ylim(-2.55,1.83)
a.set_xlim(.8,30.3)
a.set_xlabel('Locks since intervention',labelpad=8)
for t,c in ((8,green),(20,red)):
    y=m[t-1]
    a.scatter(t,y,color=c,s=55,zorder=3)
    a.text(t,y+(.32 if y>0 else -.84),f'{y:+.2f}',fontsize=12,color=c,ha='center',weight='bold')
b.set_title('Locks to clear the same seven holes',loc='left',pad=14,fontsize=13,weight='bold',color=navy)
b.grid(axis='x',color='#e4e9eb')
for j,(name,(six,seven)) in enumerate(zip(['Wide','Branch'],widths)):
    y=1-j
    b.barh(y,six,color=green,height=.41)
    b.barh(y,seven-six,left=six,color=red,height=.41)
    b.text(0,y+.31,name,weight='bold')
    b.text(six/2,y,f'{six:.2f}',ha='center',va='center',color='white',weight='bold')
    b.text((six+seven)/2,y,f'{seven-six:.2f}',ha='center',va='center',color='white',weight='bold',fontsize=10)
    b.text(seven+.18,y,f'{seven:.2f}',va='center',weight='bold')
b.set_yticks([])
b.set_ylim(-.6,1.8)
b.set_xlim(0,16.7)
b.set_xticks([0,4,8,12,16])
b.set_xlabel('Mean locks since intervention',labelpad=8)
fig.text(.066,.054,'Shading shows pointwise 95% paired bootstrap intervals.',color=grey,fontsize=10)
fig.text(.615,.054,'■  First six holes',color=green,weight='bold')
fig.text(.785,.054,'■  Seventh hole',color=red,weight='bold')
fig.savefig(D/'horizon.png',dpi=160)
