"""Paired dig differences at two horizons, retaining every eligible opening."""
from collections import Counter
import csv
from pathlib import Path
import sys
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def plot(folder):
    with (folder/'interventions.csv').open() as f:
        rows=list(csv.DictReader(f))
    assert len(rows)==60
    fig,axes=plt.subplots(1,2,figsize=(11.2,5.2))
    fig.subplots_adjust(left=.08,right=.975,bottom=.23,top=.73,wspace=.18)
    ink='#193049'
    fig.text(.06,.91,'What survives the first disagreement?',color=ink,weight='bold',size=19)
    fig.text(.06,.845,'60 new openings   /   Changes in garbage lines cleared relative to V2 Wide',color='#435970',size=11)
    for ax,arm,title in zip(axes,('single','scout'),('One Scout move, then Wide','Keep playing Scout')):
        pairs=Counter(tuple(int(r[arm+t])-int(r['wide'+t]) for t in ['20','42']) for r in rows)
        ax.set_axisbelow(True)
        ax.grid(color='#e7ebf0',lw=.8)
        ax.axvline(0,color='#b6c2ce',zorder=1)
        ax.axhline(0,color='#b6c2ce',zorder=1)
        for (x,y),n in pairs.items():
            c='#01726b' if y>0 else '#be511f' if y<0 else '#6c7990'
            ax.scatter(x,y,s=185+18*min(n,12),color=c,zorder=2)
            ax.text(x,y,str(n),color='white',ha='center',va='center',weight='bold',size=9,zorder=3)
        ax.set(xlim=(-3.6,3.6),ylim=(-3.65,5.65),xticks=range(-3,4),yticks=range(-3,6))
        ax.set_title(title,color=ink,weight='bold',pad=12,fontsize=12)
        ax.set_xlabel('Difference after 20 locks',color=ink,labelpad=6)
        ax.spines[:].set_visible(False)
        ax.tick_params(colors='#4b6179',length=0,pad=5)
    axes[0].set_ylabel('Difference after 42 locks',color=ink,labelpad=7)
    fig.text(.06,.055,'Numbers count openings. Green ended ahead, orange behind, gray level. Both horizons include the first move.',
             color='#435970',size=10)
    fig.savefig(folder/'retention.png',dpi=150)
    plt.close(fig)


if __name__=='__main__':
    plot(Path(sys.argv[1]))
