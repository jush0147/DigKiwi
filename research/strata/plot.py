"""Two separate diagnostics on historical control spawns."""
import argparse
from pathlib import Path
import json

import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
import numpy as np


def plot(folder):
    plans=json.loads((folder/'transfer.json').read_bytes())['plans']
    parts=json.loads((folder/'cross.json').read_bytes())
    x=np.arange(4)
    dark='#132d47'
    muted='#496176'
    red='#be5227'
    teal='#007e72'
    plt.rcParams.update({'text.color':dark,'axes.labelcolor':muted,'xtick.color':muted,
                         'ytick.color':muted,'font.size':10,'axes.titleweight':'bold'})
    fig,(a,b)=plt.subplots(1,2,figsize=(12,4.8),dpi=155,gridspec_kw={'width_ratios':[1.13,1]})
    fig.subplots_adjust(left=.065,right=.98,wspace=.24,bottom=.23,top=.74)
    for ax in (a,b):
        for s in ax.spines.values():
            s.set_visible(False)
        ax.tick_params(length=0,pad=7)
        ax.set_axisbelow(True)
    def title(ax,head,note):
        ax.text(0,1.34,head,transform=ax.transAxes,fontsize=13,weight='bold')
        ax.text(0,1.24,note,transform=ax.transAxes,fontsize=10,color=muted)
    title(a,'How much of the apparent gain survives?', '85 positions  /  4 actions  /  192 planning units')
    a.grid(axis='y',color='#e0e8ef')
    a.axhline(0,c=muted,lw=.9)
    for i,(key,label,color) in enumerate([('pred','Selection draws',red),('independent','Fresh draws',teal)]):
        val=[plans[f'4x{d}x{48//d}'][key] for d in (2,4,8,16)]
        m=np.array([r['value'] for r in val])
        err=np.abs(np.array([r['ci95'] for r in val]).T-m)
        a.errorbar(x+.04*(2*i-1),m,err,color=color,marker='o',lw=2,elinewidth=1.2,
                   capsize=3,markersize=6,label=label)
    a.set(xticks=x,xticklabels=['2 × 24','4 × 12','8 × 6','16 × 3'],xlim=(-.4,3.4),
          xlabel='Depth × futures per action',ylabel='Mean utility gain over Wide')
    title(b,'What changes an action’s relative value?', '27 positions  /  all residual orders  /  24 other futures')
    b.set_ylim(-.56,2.56)
    b.set_yticks([2,1,0],['2 locks','8 locks','20 locks'])
    b.xaxis.set_major_formatter(PercentFormatter(1))
    b.set_xlim(0,1)
    b.set_xlabel('Share of within-position variance')
    start=np.zeros(3)
    for key,label,c in [('main','Bag order',teal),('interaction','Interaction','#e6b254'),('rest','Other future',dark)]:
        v=np.array([parts[f'{d}/all'][key]['ratio'] for d in (2,8,20)])
        b.barh([2,1,0],v,left=start,color=c,label=label,height=.57)
        for i,s in enumerate(v):
            if s>.05:
                b.text(start[i]+s/2,2-i,f'{s:.0%}',color=dark if key=='interaction' else 'white',
                       ha='center',va='center',fontsize=8 if s<.085 else 10,weight='bold')
        start+=v
    for ax,n in [(a,2),(b,3)]:
        ax.legend(loc='lower left',bbox_to_anchor=(0,1.035),ncol=n,frameon=False,
                  handlelength=1.3,columnspacing=1.3,borderaxespad=0)
    fig.text(.065,.028,'Historical diagnostics only. Whiskers show 95% opening bootstrap intervals. '
             'The 20-lock score uses narrow rollouts.',color=muted,fontsize=9)
    fig.savefig(folder/'diagnostics.png',facecolor='white')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    plot(p.parse_args().folder)
