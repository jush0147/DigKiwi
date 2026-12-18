"""Illustrate the observed progress tail and a two-start budget sensitivity."""
import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import PercentFormatter

from budget import exchange
from diagnose import load


def draw(output):
    p, c, _, moves, _ = load()
    plt.rcParams.update({"font.family":"DejaVu Sans","font.size":10,"svg.hashsalt":"paired",
                         "axes.spines.top":False,"axes.spines.right":False,
                         "axes.edgecolor":"#bdcbd5","text.color":"#173448",
                         "axes.labelcolor":"#173448","xtick.color":"#476075","ytick.color":"#476075"})
    fig, (ax,bx) = plt.subplots(1,2,figsize=(12,4.7))
    fig.subplots_adjust(left=.07,right=.97,top=.76,bottom=.22,wspace=.23)
    fig.text(.07,.92,"DigKiwi   /   5,000 paired openings",weight="bold",fontsize=16)
    fig.text(.07,.85,"Observed progress at lock 161",weight="bold",fontsize=13)
    fig.text(.57,.85,"Finish by 175 with one optional restart",weight="bold",fontsize=13)
    for panel in (ax,bx):
        panel.grid(axis="y",color="#e0e9ee")
        panel.set_axisbelow(True)
        panel.tick_params(length=0,pad=7)
    for i, name, marker, color in [(1,"Kite","s","#748195"),(2,"Wide","^","#bf5910"),
                                   (3,"Pivot","o","#006b76")]:
        xs = np.arange(88,96)
        ax.plot(xs, [(c[161][:,i]>=x).sum() for x in xs],label=name,marker=marker,
                lw=2,ms=6,color=color)
        if i==1:
            continue
        caps = np.arange(164,176)
        hit = p[:,i]<=175
        discard = (moves[:,i]>100) & (c[100][:,i]<55)
        rates = [exchange(hit, p[:,i]<=t, discard)["rate"] for t in caps]
        bx.axhline(hit.mean(),lw=1.5,ls="--",color=color)
        bx.plot(caps,rates,marker=marker,lw=2,ms=6,color=color,label=name)
    ax.set(yscale="log",xlabel="Minimum garbage lines dug",xticks=xs)
    ax.set_yticks([3,10,30,100,300,1000],["3","10","30","100","300","1,000"])
    ax.minorticks_off()
    ax.legend(frameon=False,ncols=3,loc="upper right",fontsize=9)
    bx.set(xlabel="Available locks on the second start",xticks=[164,166,168,170,172,173,174,175],
           ylim=(.024,.056))
    bx.yaxis.set_major_formatter(PercentFormatter(1,decimals=1))
    bx.legend(frameon=False,loc="upper left",fontsize=9)
    fig.text(.07,.04,"Counts on a log scale. Each policy had 5,000 starts.",fontsize=9)
    fig.text(.57,.04,"Swap below 55 digs at lock 100. Dashed lines keep the first game.",fontsize=9)
    fig.savefig(output,metadata={"Date":None})
    if output.suffix == ".svg":
        output.write_text("".join(line.rstrip()+"\n" for line in output.read_text().splitlines()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    draw(**vars(parser.parse_args()))
