"""Compact tabular evidence and a pace plot for the post-run report."""
import argparse
import csv
import math
from pathlib import Path
import statistics

import replay
import study
import verify


def describe(times):
    t = sorted(times)
    return dict(n=len(t), above_250_ms=sum(x>250000 for x in t),
                p50_us=t[math.ceil(len(t)*.5)-1], p95_us=t[math.ceil(len(t)*.95)-1],
                p99_us=t[math.ceil(len(t)*.99)-1], max_us=t[-1])


def write_best(path, moves):
    with path.open('w',newline='') as file:
        out = csv.writer(file,delimiter='\t',lineterminator='\n')
        out.writerow('locked dug_before visible hold current next5 piece row col rot keys dug_after '
                     'upper_161 wall_us'.split())
        for t,m in enumerate(moves):
            o, d = m['observation'], m['decision']
            after = 100-moves[t+1]['observation']['remaining'] if t+1<len(moves) else 100
            out.writerow([t,100-o['remaining'],o['garbage_rows'],o['hold'] or '-',o['current'],
                          ''.join(o['next']),d['piece'],d['row'],d['column'],d['rotation'],
                          ' '.join(d['inputs']),after,m['upper_161'],m['wall_us']])


def pace(path, summary, curves):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np

    with Path('research/flux/evidence/159.tsv').open() as f:
        flux = [0]+[int(r['cleared_after']) for r in csv.DictReader(f,delimiter='\t')]
    winner = curves[summary['best']['seed']]
    last = max(161,len(winner)-1)
    n = summary['screening']['n']
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'text.color':'#152D39',
                         'axes.labelcolor':'#435764','ytick.color':'#435764','xtick.color':'#435764',
                         'axes.spines.top':False,'axes.spines.right':False,
                         'axes.spines.bottom':False,'axes.spines.left':False})
    fig = plt.figure(figsize=(11,5.4), facecolor='white')
    fig.text(.064,.905,'100-line pace across the run',fontsize=19,weight='bold')
    fig.text(.064,.848,'Garbage cleared minus a constant pace of 100 lines in 161 pieces. '
             'Positive values indicate a lead.',fontsize=11,color='#536673')
    ax=fig.add_axes([.065,.18,.89,.54])
    ax.grid(axis='y',color='#e3e8e9',lw=.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0,pad=6)
    ax.set_xlim(0,last+2)
    ax.set_xlabel('Pieces locked',labelpad=10)
    ax.set_xticks([0,20,40,56,80,104,112,130,150,161])
    ax.axvline(112,color='#8097a0',lw=1,linestyle='dashed')
    ax.axhline(0,color='#526470',lw=1)
    # Show the middle 80% at each lock, including the winning curve.
    x=np.arange(last+1)
    values=np.array([[v[min(t,len(v)-1)] for t in x] for v in list(curves.values())[:n]])
    low,high=np.quantile(values,[.1,.9],axis=0)-x*100/161
    ax.fill_between(x,low,high,color='#d9e4ea',label=f'10–90% of {n:,} screen survivors')
    for curve,color,label in [(flux,'#ae5919','Historical Flux · 159'),
                              (winner,'#006c63',f'Best Sprint · {len(winner)-1}')]:
        t=np.arange(len(curve))
        y=np.array(curve)-t*100/161
        ax.plot(t,y,c=color,lw=2,label=label)
        ax.scatter(t[-1],y[-1],c=color,s=46,edgecolors='white',zorder=4)
    ax.legend(loc='lower left',bbox_to_anchor=(-.01,1.06),frameon=False,ncol=3,
              fontsize=10,handlelength=2)
    fig.text(.065,.026,'Last screen at 112 locks. Flux used another seed and historical rules. '
             'These selected runs do not measure win rates.',size=9,color='#536673')
    fig.savefig(path,dpi=160)
    plt.close(fig)


def analysis(archive, summary, rows, out):
    out.mkdir(parents=True,exist_ok=True)
    best = summary['best']
    curves, latency, early, late = {}, [], [], []
    gaps = {}
    for r in rows:
        blob = archive.read(r['seed']+'.jsonl.gz')
        moves = replay.decode(blob)[:-1]
        curves[r['seed']] = [100-m['observation']['remaining'] for m in moves]+[100]
        if r['gate'] == study.PASS:
            latency.extend(m['wall_us'] for m in moves)
            early.extend(m['wall_us'] for m in moves[:104])
            late.extend(m['wall_us'] for m in moves[104:])
        if best['seed']==r['seed']:
            (out/'best.jsonl.gz').write_bytes(blob)
            write_best(out/'best.tsv',moves)
            for target in verify.THRESHOLDS:
                # First impossible spawn along this trajectory, not a proof
                # about other choices from the same opening.
                for rec in moves:
                    o=rec['observation']
                    supply = replay.physics.upper(max(0,target-o['locked']), o['hold'],
                                                  [o['current']]+o['next'], rec['mask'])
                    if supply < o['remaining']:
                        gaps[target] = dict(locked=o['locked'], remaining=o['remaining'], upper=supply)
                        break
    screen = [r for r in rows if r['gate']==study.PASS]
    finalists = [g for b in range(summary['batches']) for g in archive.obj(f'{b:04}.json')['games']]
    estimates = [g['prefix']['estimates'][-1] for g in finalists]
    dug = [g['prefix']['cleared'] for g in finalists]
    finish = [g['pieces'] for g in finalists]
    association = {}
    for label,x in [('estimate_112',estimates),('dug_112',dug)]:
        if len(set(x))>1 and len(set(finish))>1:
            association[label] = statistics.correlation(x,finish)
    result = dict(through_103=describe(early), from_104=describe(late), all_screened=describe(latency),
                  first_supply_failure=gaps, correlations_with_final_pieces=association,
                  main_at_161={str(t):sum(r['d161']>=t for r in screen) for t in (94,96,98,99,100)},
                  keys_per_lock=sum(r['keys'] for r in screen)/len(latency))
    study.save(out/'diagnostics.json',result)
    pace(out/'pace.png',summary,curves)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('evidence',type=Path)
    parser.add_argument('out',type=Path)
    args = parser.parse_args()
    data=verify.Archive(args.evidence)
    analysis(data,*verify.check(data),args.out)
