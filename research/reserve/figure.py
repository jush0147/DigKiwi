"""One proof example and the independent conditional replication."""
import csv
import gzip
import json
from pathlib import Path
import sys
from zipfile import ZipFile
from matplotlib import pyplot as plt
from matplotlib.patches import Rectangle
import numpy as np
from lift import visible

R=Path(__file__).resolve().parent
out=Path(sys.argv[1])
navy,teal,red,gray='#173449','#00756b','#b34621','#4c6171'
plt.rcParams.update({'font.family':'DejaVu Sans','text.color':navy,'axes.labelcolor':gray,
                     'xtick.color':gray,'ytick.color':gray,'font.size':11})
fig=plt.figure(figsize=(11.6,4.05))
fig.text(.035,.89,'Two ordinary gaps require two non-O pieces',fontsize=19,weight='bold')
fig.text(.035,.806,'Opening 0    /    109 pieces locked    /    Visible garbage holes in order    6, 3, 9, 7, 8, 7',fontsize=11,color=gray)
with ZipFile(R/'lift/games.zip') as z:
    o=json.loads(gzip.decompress(z.read('000-wide.jsonl.gz')).splitlines()[109])['observation']
assert visible(o['rows'],o['garbage_rows'])[2]==(1,0,2,2)
a=fig.add_axes([.036,.067,.415,.66])
a.set_aspect('equal')
a.set_xlim(-.15,10.1)
a.set_ylim(-.12,5.85)
a.axis('off')
for j,m in enumerate(reversed(o['rows'][3:8])):
    for x in range(10):
        solid=(m>>x)&1
        col=(navy if j<2 else '#b3c5ce') if solid else '#f2f5f6'
        if j==1 and x in (0,8):
            col='#ffdec9'
        if j==1 and x==9:
            col=red
        if j>=2 and not solid:
            col=teal if j<4 else red
            a.text(x+.5,4.5-j,str(j-1),color='white',ha='center',va='center',fontsize=13,weight='bold')
        a.add_patch(Rectangle((x+.017,4-j+.017),.966,.966,facecolor=col,edgecolor='white',lw=.65))
        if j==1 and x in (0,8):
            a.text(x+.5,3.5,'×',color=red,ha='center',va='center',weight='bold',fontsize=20)
        if j==0:
            a.text(x+.5,5.34,str(x),ha='center',va='center',color=gray)
fig.text(.49,.64,'1   The third dig is blocked',color=red,fontsize=13,weight='bold')
fig.text(.49,.565,'Column 9 is occupied directly above its hole.\nThe entire bottom ordinary row must disappear.',va='top',linespacing=1.45)
fig.text(.49,.355,'2   Neither dig can fill the marked cells',color=teal,fontsize=13,weight='bold')
fig.text(.49,.284,'Each bottom slice is contiguous and anchored at 6 or 3.\nThe isolated gaps at 0 and 8 each need a separate\npreparation. An O cannot fill a one-cell gap.',va='top',linespacing=1.45)
fig.savefig(out/'gaps.png',dpi=150)
plt.close(fig)

with (R/'results/actions.csv').open() as f:
    prior=[r for r in csv.DictReader(f) if r['prism']=='1']
ids=[int(r['i']) for r in prior]
x=np.arange(len(prior))
a=np.array([float(r['digs']) for r in prior])
b=np.array(json.loads((R/'results/recheck.json').read_bytes())['digs']['by_opening'])
assert ids==json.loads((R/'results/repeat-key.json').read_bytes())['ids']
fig,ax=plt.subplots(figsize=(11.6,4.3))
fig.subplots_adjust(left=.085,right=.974,top=.725,bottom=.19)
fig.text(.04,.886,'The initial advantage did not repeat',fontsize=19,weight='bold')
fig.text(.04,.80,'Extra lines dug over 20 locks for the same 13 moves, each followed by Wide',fontsize=11,color=gray)
ax.axhline(0,color=navy,lw=1)
ax.vlines(x,np.minimum(a,b),np.maximum(a,b),color='#c6d3d7',lw=2,zorder=1)
ax.scatter(x,a,s=58,label=f'First 2 × 2 grid     {a.mean():+.3f}',color=teal,zorder=3)
ax.scatter(x,b,s=52,label=f'16 new pairs         {b.mean():+.3f}',color=red,marker='D',zorder=4)
ax.legend(frameon=False,loc='upper right')
ax.set_xticks(x,ids)
ax.set_yticks([-.5,0,.5,1,1.5])
ax.set_xlabel('Opening index',labelpad=7)
ax.set_ylabel('Line difference')
ax.set_ylim(-.9,2)
ax.tick_params(length=0,pad=6)
ax.grid(axis='y',color='#e3eaed',lw=.9)
ax.set_axisbelow(True)
ax.spines[:].set_visible(False)
fig.savefig(out/'replication.png',dpi=150)
