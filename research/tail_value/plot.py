"""Render a count curve and the shift diagnostic from the paired CSV."""
import csv
from pathlib import Path
import sys
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
import numpy as np
from tail_stats import parts, series

mpl.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.spines.left": False, "axes.spines.bottom": False,
                     "axes.labelcolor": "#405167", "text.color": "#12293D",
                     "xtick.color": "#405167", "ytick.color": "#405167",
                     "svg.hashsalt":"paired-digkiwi", "svg.fonttype":"none"})


def render(folder):
    with (folder / "paired.csv").open() as f:
        rows = list(csv.DictReader(f))
    wide, kite = [np.array([int(r["digs"]) for r in series(rows, a)]) for a in ("wide","kite")]
    assert len(wide) == len(kite) == 480
    t = np.arange(86, max(95, int(max(wide.max(),kite.max())))+1)
    n = lambda x: (x[:,None] >= t).sum(0)
    u, v = n(wide), n(kite)
    delta = (u-v)/4.8
    cut = t-(parts(wide)["center"]-parts(kite)["center"])
    lo = np.floor(cut)
    shift = ((1-(cut-lo))*(kite[:,None] >= lo).sum(0) +
             (cut-lo)*(kite[:,None] >= lo+1).sum(0) - v)/4.8
    rng = np.random.default_rng(6401)
    gap = (wide[:,None] >= t).astype(int)-(kite[:,None] >= t).astype(int)
    boot = np.vstack([gap[rng.integers(480, size=(250,480))].mean(1) for _ in range(40)])
    low, high = np.quantile(boot*100, [.025,.975], axis=0)
    fig, (a,b) = plt.subplots(1,2,figsize=(12.3,4.4))
    fig.subplots_adjust(left=.052, right=.985, top=.77, bottom=.22, wspace=.19)
    fig.text(.022,.91,"Search width and progress at 161 pieces",fontsize=17, weight="bold")
    fig.text(.022,.83,"480 fresh starts per policy  /  Same openings  /  Offline CPU simulation",
             fontsize=11, color="#445E76")
    for ax in (a,b):
        ax.set_axisbelow(True)
        ax.grid(axis="y",color="#DAE2E8")
        ax.axvspan(89.65,90.35, color="#EEF2F6",zorder=-1)
        ax.tick_params(length=0, pad=6)
        ax.set_xticks(t)
        ax.set_xlabel("Minimum garbage rows cleared",labelpad=9)
    a.set_yscale("symlog",linthresh=1)
    a.set_yticks([0,1,3,10,30,100,300])
    a.set_ylim(-.03,385)
    a.yaxis.set_major_formatter(FuncFormatter(lambda x,pos:f"{int(x)}"))
    a.plot(t,u,marker="o",c="#097866",lw=2.3,label=f"Wide   (≥90: {u[4]})")
    a.plot(t,v,marker="s",ms=5,c="#8A4999",lw=1.9,ls="--",label=f"Kite   (≥90: {v[4]})")
    a.legend(frameon=False, loc="upper right")
    b.axhline(0,lw=1,c="#587184")
    b.errorbar(t,delta,yerr=[delta-low,high-delta],fmt="o",ms=5,c="#105280",ecolor="#5484A4",
               capsize=3,label="Wide − Kite, 95% interval")
    b.plot(t,shift,lw=2,ls="--",c="#C0641E",label="Expected from center shift")
    b.legend(frameon=False, loc="best", fontsize=9)
    fig.text(.023,.021,"Left   •   Number of starts, log scale above one.         Right   •   Difference in percentage points. Intervals are pointwise paired bootstraps.",
             color="#445E76",fontsize=9)
    output = folder / "survival.svg"
    fig.savefig(output, metadata={"Date": None})
    output.write_text("\n".join(line.rstrip() for line in output.read_text().splitlines())+"\n")


if __name__ == "__main__":
    render(Path(sys.argv[1]))
