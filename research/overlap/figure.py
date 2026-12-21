"""Optional figure using Matplotlib 3.10, Noto Sans CJK."""
from pathlib import Path
import json, os
os.environ.setdefault('MPLCONFIGDIR',str(Path('target/mpl').resolve()))
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties

def font(b=False):
    name='Bold' if b else 'Regular'
    return FontProperties(fname='/usr/share/fonts/opentype/noto/NotoSansCJK-'+name+'.ttc')
navy='#172F44'
teal='#00776D'
blue='#4850A4'
grey='#567080'
x=list(range(1,28))
data=json.load(open('trial.json'))['paired']
mpl.rcParams.update({'axes.spines.top':False,'axes.spines.left':False,'axes.spines.right':False,
                     'axes.edgecolor':'#c9d4d8','xtick.color':grey,'ytick.color':grey,
                     'text.color':navy,'axes.unicode_minus':False})
fig,ax=plt.subplots(figsize=(12,6.1),dpi=160)
fig.subplots_adjust(top=.76,bottom=.19,right=.92,left=.09)
def title(x,y,t,size=12,b=False,c=navy):
    fig.text(x,y,t,fontsize=size,color=c,fontproperties=font(b))
title(.07,.90,'第九洞平均多用 1.30 顆，到第十洞反而省下 1.19 顆',22,True)
title(.07,.83,'每局累計用量的配對平均差（顆）     /     負值代表重疊兩洞省下方塊',13,False,grey)
for y in [1,-1,-2,-3]:
    ax.axhline(y,color='#e4e9ed',linewidth=.9)
ax.axhline(0,color='#78909C',linewidth=1)
for cut in (9,18):
    ax.axvline(cut,color='#acbbc4',linestyle=':',linewidth=1.4)
for key,color,style,label in [('22-00',teal,'-','兩次交接都比較兩洞與零洞'),
                               ('2F-0F',blue,'--','只在第一次比較，第二次都用全部可見洞')]:
    m,lo,hi=zip(*[data[key]['t'+str(j)]['mean95'] for j in x])
    ax.fill_between(x,lo,hi,color=color,alpha=.10,linewidth=0)
    ax.plot(x,m,style,color=color,lw=2.6,label=label,marker='o',markersize=3.8)
    for j,off in ([(9,12),(11,-22),(18,12),(20,-22),(27,-22)] if key=='22-00' else [(18,-22),(27,-22)]):
        ax.annotate(f'{m[j-1]:+.2f}',(j,m[j-1]),textcoords='offset points',
                    xytext=(0,off),ha='center',weight='bold',fontsize=11,color=color)
ax.set(xticks=[1,3,6,9,11,14,16,18,20,23,25,27],xlim=(.6,27.6),ylim=(-3.15,1.92),yticks=[-3,-2,-1,0,1])
ax.tick_params(labelsize=11,length=0,pad=7)
ax.legend(frameon=False,loc='upper right',prop=font(),handlelength=3,labelspacing=.6)
title(.89,.086,'已挖行數',11,False,grey)
title(.07,.045,'4,096 個配對開局    ·    陰影為各點近似 95% 信賴區間    ·    五手搜尋，寬度 56    ·    Astra 2',10,False,grey)
fig.savefig('progress.png')
