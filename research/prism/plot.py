"""Plot exact reunions on original streams and changes in replacement worlds separately."""
import argparse
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import PercentFormatter

navy='#162C42'
muted='#50647A'
grid='#DBE4EA'
color={'scout':'#764EA9','prism':'#006D77'}
fill=['#BB482F','#E0E9F1','#00736B']
arms=('scout','prism')


def draw(folder):
    result=json.loads((folder/'crossed.json').read_bytes())
    plt.rcParams.update({'text.color':navy,'font.size':11,'axes.labelcolor':muted,
                         'xtick.color':muted,'ytick.color':muted})
    fig,(a,b)=plt.subplots(1,2,figsize=(12.5,5.25),gridspec_kw=dict(width_ratios=[1,1]))
    fig.subplots_adjust(left=.065,right=.97,top=.69,bottom=.228,wspace=.25)
    fig.text(.035,.89,'What survives a single move change?',fontsize=22,weight='bold')
    fig.text(.035,.815,'At the first disagreement, play the challenger once. Return both paths to V2 Wide on the next piece.',
             color=muted,fontsize=12)
    for ax in (a,b):
        for s in ax.spines.values():
            s.set_visible(False)
        ax.tick_params(length=0,pad=7)
        ax.set_axisbelow(True)
    for j,arm in enumerate(arms):
        r=result[arm]
        with (folder/f'{arm}-interventions.csv').open() as f:
            t=np.array([int(x['reunion'] or 100) for x in csv.DictReader(f)])
        n=len(t)
        assert n==r['positions']
        x=np.arange(43)
        y=np.array([(t<=k).mean() for k in x])
        a.step(x,y,lw=2.6,where='post',color=color[arm],label=f'{arm.title()}   {sum(t<=42)}/{n}')
        a.scatter([7,20,42],y[[7,20,42]],c=color[arm],s=25,zorder=3)
        pos=1-j
        b.text(0,pos+.29,f'{arm.title()}    ·    {r["cells"]} paired futures',weight='bold',color=color[arm])
        left=0
        for k,field in enumerate(('lost','flat','won')):
            length=r[field]/r['cells']
            b.barh(pos,length,left=left,height=.37,color=fill[k])
            if length>.07:
                b.text(left+length/2,pos,f'{length:.0%}',ha='center',va='center',
                       weight='bold',color=navy if k==1 else 'white')
            left+=length
    a.set_title('Same public state again',loc='left',weight='bold',pad=14,color=navy)
    a.grid(axis='y',color=grid,lw=.8)
    a.set_xlim(0,43)
    a.set_xticks([0,7,14,20,28,35,42])
    a.set_ylim(0,.5)
    a.yaxis.set_major_formatter(PercentFormatter(1))
    a.set_xlabel('Locks since the fork, including the change')
    a.legend(loc='upper left',frameon=False,ncol=2,handlelength=1.2,columnspacing=1.2)
    b.set_title('Progress after 20 locks',loc='left',weight='bold',pad=14,color=navy)
    b.set_xlim(0,1)
    b.set_ylim(-.54,1.74)
    b.set_yticks([])
    b.set_xticks([])
    for x,name,c in zip([0,.32,.7],['Fewer digs','Same count','More digs'],fill):
        b.scatter(x+.015,-.44,marker='s',s=85,color=c)
        b.text(x+.05,-.44,name,ha='left',va='center',color=muted,fontsize=10)
    fig.text(.035,.06,'Original stream  ·  one fork per eligible opening',color=muted,fontsize=10)
    fig.text(.565,.06,'Replacement streams  ·  two bag orders × two hole sequences per fork',color=muted,fontsize=9)
    fig.savefig(folder/'forks.png',dpi=155,metadata={'Software':'DigKiwi'})
    plt.close(fig)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    draw(p.parse_args().folder)
