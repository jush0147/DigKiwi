"""Exploratory time margin for a failed first game plus a whole second route."""
import csv
import json
from pathlib import Path
import sys
from zipfile import ZipFile
import numpy as np

from sessions import read, play, Clock
from draw import SIZES


def budgets(folder):
    with (folder/"paired.csv").open() as f:
        rows=list(csv.DictReader(f))
    out=[]
    with ZipFile(folder/"games.zip") as z:
        for arm,n in SIZES.items():
            games=[read(z,r) for r in rows if r["arm"]==arm]
            assert len(games)==n
            for scale in (2.25,5.4):
                c=Clock(seconds=600,speed=scale)
                first,second=[],[]
                for g in games:
                    x=play([g],"finish161",False,c,first_only=True)[0]
                    y=play([g],"progress90",False,c,first_only=True)[0]
                    first.append(x["before"]-x["after"] if x["reason"] in
                                 {"bound","gate","limit","topout"} else np.inf)
                    second.append(y["before"]-y["after"] if y["reason"] in
                                  {"limit","finish"} else np.inf)
                for m in sorted({n,90}):
                    total=np.asarray(first[:m])[:,None]+np.asarray(second[:m])[None,:]
                    # Each cell represents a different ordered pair. Never
                    # count an impossible second game or play one seed twice.
                    np.fill_diagonal(total,np.inf)
                    for sec in range(170,206):
                        count=int(np.count_nonzero(total<=1000*sec))
                        out.append(dict(n=m,arm=arm,scale=scale,seconds=sec,fit=count,
                                        pairs=m*(m-1),fraction=count/(m*(m-1))))
    with (folder/"time_margin.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=out[0],lineterminator="\n")
        w.writeheader()
        w.writerows(out)
    ref=json.loads((folder/"permutations.json").read_bytes())
    for r in out:
        if r["scale"]==2.25 and r["seconds"]==180:
            a=r["arm"]
            assert ref[str(r["n"])]["full_second"][a+"-"+a]["base"]==r["fraction"]
    return out


def plot(folder,rows):
    import matplotlib as mpl
    mpl.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter
    mpl.rcParams.update({"svg.hashsalt":"pivotal-study","svg.fonttype":"none",
        "axes.spines.top":False,"axes.spines.bottom":False,"axes.spines.right":False,
        "axes.spines.left":False,"font.size":10,"axes.titlelocation":"left",
        "text.color":"#142940","ytick.color":"#344D64","xtick.color":"#344D64"})
    fig,axes=plt.subplots(1,2,figsize=(11.3,4.45))
    fig.subplots_adjust(left=.076,right=.975,top=.715,bottom=.2,wspace=.22)
    fig.text(.023,.91,"When does a complete second attempt fit?",fontsize=16,weight="bold")
    fig.text(.025,.839,"180 fresh starts per strategy   /   First game with Gate, second through 161   /   10 s setup per start",color="#475F76")
    for ax,scale,title in zip(axes,[2.25,5.4],["Reference projection","Slow CPU sensitivity"]):
        ax.set_title(title,pad=8,weight="bold",fontsize=11)
        ax.axvline(180,color="#63738C",ls=":",lw=1.4)
        ax.set_axisbelow(True)
        ax.grid(axis="y",color="#D9E1EB")
        ax.set_ylim(-.025,1.025)
        ax.set_xlim(170,205)
        ax.set_xticks([170,175,180,185,190,195,200,205])
        ax.tick_params(length=0,pad=6)
        ax.yaxis.set_major_formatter(PercentFormatter(xmax=1))
        for name,color,ls in [("Kite","#90539A",":"),("Wide","#126753","--"),("Pivot","#1D58AD","-")]:
            series=[r for r in rows if r["scale"]==scale and r["n"]==180 and r["arm"]==name.lower()]
            x,y=zip(*[(r["seconds"],r["fraction"]) for r in series])
            ax.plot(x,y,color=color,ls=ls,lw=2.3,label=name)
            ax.scatter([180],[y[10]],color=color,s=22,zorder=4)
        ax.legend(frameon=False,loc="upper left",fontsize=9)
        ax.set_xlabel("Total budget (seconds)",labelpad=8)
    fig.text(.023,.023,"Vertical axis shows the share of distinct ordered pairs with enough time. These curves measure opportunities, not wins.",
             fontsize=9,color="#475F76")
    out=folder/"time_margin.svg"
    fig.savefig(out,metadata={"Date":None})
    out.write_text("\n".join(s.rstrip() for s in out.read_text().splitlines())+"\n")


if __name__=="__main__":
    assert __debug__
    folder=Path(sys.argv[1])
    plot(folder,budgets(folder))
