"""Three views of the same paired samples. No smoothing or extrapolation."""
import argparse
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
import numpy as np


def render(folder):
    with (folder/'paired.csv').open() as f:
        rows=list(csv.DictReader(f))
    d=json.loads((folder/'summary.json').read_bytes())
    strata=json.loads((Path(__file__).parent/'development/phases.json').read_bytes())
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'axes.spines.top':False,
                         'axes.spines.right':False,'axes.spines.left':False,
                         'axes.edgecolor':'#cad1da','axes.labelcolor':'#3b4b60',
                         'xtick.color':'#42536a','ytick.color':'#42536a','ytick.major.size':0})
    fig=plt.figure(figsize=(12.8,7.1),facecolor='white')
    ink='#162842'
    colors=['#bd4d12','#006d77','#5965ae']
    fig.text(.065,.92,'DigKiwi    /    120 paired openings',fontsize=21,weight='bold',color=ink)
    fig.text(.065,.865,'Three fixed policies played every opening to completion. No screening or early stops.',
             color='#435970',fontsize=12)
    left=fig.add_axes([.07,.195,.40,.525])
    right=fig.add_axes([.57,.195,.39,.525])
    for ax,title in zip((left,right),('Finish distribution','Sprint lead over V2 Wide')):
        ax.set_title(title,loc='left',pad=20,fontsize=14,color=ink,weight='bold')
        ax.grid(axis='y',color='#e2e8ef')
        ax.set_axisbelow(True)
    styles=zip(['sprint','wide_v2','flux'],['Sprint','V2 Wide','Flux'],colors)
    for arm,label,c in styles:
        points=sorted(int(r['penalty']) for r in rows if r['arm']==arm)
        assert max(points)<241
        left.step([158]+points,np.arange(len(points)+1)/len(points),
                  where='post',label=label,lw=2.2,color=c)
    left.set_ylim(-.025,1.025)
    left.set_xlim(157,5+5*(max(int(r['pieces']) for r in rows)//5))
    left.set_xlabel('Pieces used or fewer',labelpad=10)
    left.set_xticks([159,*range(170,int(left.get_xlim()[1])+1,10)])
    left.axvline(159,color='#6d7b8b',ls=':',lw=1.5)
    left.yaxis.set_major_formatter(PercentFormatter(1,decimals=0))
    left.legend(loc='upper left',bbox_to_anchor=(.045,.98),frameon=False,handlelength=1.5)
    a=d['sprint_minus_wide_v2']
    ticks=[0,8,24,56,80,104,112,140,159]
    ys=[0]+[a[f'D{t}']['mean'] for t in ticks[1:]]
    low,high=zip(*([[0,0]]+[a[f'D{t}']['ci95'] for t in ticks[1:]]))
    right.axhline(0,color='#8f9baa',lw=1)
    for label,key,c,marker in [('Late rejects  (72)','last3','#8060a2','s'),
                                ('Earlier rejects  (156)','before88','#477f98','^')]:
        x=[0,24,56,112,140,159]
        y=[0]+[strata[key]['lead'][f'd{i}'] for i in x[1:]]
        right.plot(x,y,label=label,ls='--',lw=1.6,marker=marker,ms=4,color=c)
    right.plot(ticks,ys,marker='o',ms=5,lw=2.4,color=colors[0],label='Fresh  (120)')
    right.fill_between(ticks,low,high,color=colors[0],alpha=.13,lw=0)
    right.set_xlim(-3,162)
    right.set_xticks([0,24,56,80,104,140,159])
    right.set_ylim(min(-1.25,min(low)-.4),max(4.65,max(high)+2))
    right.set_ylabel('Mean difference in garbage lines cleared',labelpad=10)
    right.set_xlabel('Pieces locked',labelpad=10)
    right.legend(loc='upper left',ncol=2,frameon=False,handlelength=1.7,columnspacing=1,fontsize=10)
    fig.text(.065,.06,'Dashed lines show historical Sprint audit strata. The shaded band shows pointwise 95% paired bootstrap intervals on fresh openings.',
             fontsize=10,color='#465970')
    fig.savefig(folder/'distribution.png',dpi=144)
    plt.close(fig)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    render(**vars(p.parse_args()))
