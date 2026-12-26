"""Exploratory time course on the same matched third moves."""
import json,sys,gzip
from pathlib import Path
from paired_stats import digs,interval,table
import numpy as np

def curve(src,dst):
    by=[]
    for i in range(len(json.loads((src/'draw.json').read_bytes())['seeds'])):
        e=json.loads(gzip.decompress((src/f'{i:02}.json.gz').read_bytes()))
        if e['t'] is None:continue
        rows=[]
        extra=json.loads(gzip.decompress((dst/f'{i:02}.json.gz').read_bytes()))
        for (ix,pair),(j,follow) in zip(e['worlds'][1:],extra,strict=True):
            assert ix==j
            h=''.join(pair[0]['trace'][2][0]['next'][3:])
            k=e['menu']['match'][h]
            before=pair[k]
            after=follow[k] or before
            rows.append([digs(after,t)-digs(before,t) for t in range(3,25)])
        by.append(np.mean(rows,axis=0))
    report=[]
    for j,values in enumerate(np.asarray(by).T):
        info=interval(values)
        report.append(dict(lock=3+j,mean=info['mean'],lower=info['ci95'][0],upper=info['ci95'][1]))
    table(dst/'curve.csv',report)
    def x(i):return 88+36*(i-3)
    def y(z):return 250-136*z
    def pts(rs,key):return ' '.join(f"{x(r['lock'])},{y(r[key]):.2f}" for r in rs)
    svg=['''<svg xmlns="http://www.w3.org/2000/svg" width="920" height="530" viewBox="0 0 920 530" role="img" aria-labelledby="title desc">
<title id="title">The short-term lead disappears after the seventh dig</title>
<desc id="desc">Replaying a winning suffix instead of handing control back to Wide after move three gains 0.63 digs by ten and loses 1.21 by twenty-four.</desc>
<rect width="920" height="530" rx="16" fill="#f6f8fa"/>
<g font-family="Arial,sans-serif" fill="#172d40">
<text x="36" y="43" font-size="24" font-weight="bold">Where the lead disappears</text>
<text x="36" y="72" font-size="16">Extra garbage rows dug by following a certificate after the same matched third move</text>
<g font-size="14">''']
    for v in (1,.5,0,-.5,-1,-1.5):
        col='#607788' if v==0 else '#d5e0e7'
        svg.append(f'<path d="M88 {y(v)}H844" stroke="{col}"/><text x="72" y="{y(v)+5}" text-anchor="end">{v:+.1f}</text>')
    for i in (3,6,8,10,12,14,16,18,20,22,24):
        svg.append(f'<text x="{x(i)}" y="479" text-anchor="middle">{i}</text>')
    svg.extend([f'<polygon points="{pts(report,"upper")} {pts(report[::-1],"lower")}" fill="#3087bc" opacity=".18"/>',
                f'<polyline points="{pts(report,"mean")}" stroke="#0a5182" stroke-width="3" fill="none"/>'])
    for i in (10,16,24):
        v=report[i-3]['mean']
        px=x(i)
        py=y(v)
        offset=14 if i!=24 else -16
        anchor='start' if i!=24 else 'end'
        svg.append(f'<circle cx="{px}" cy="{py}" r="5" fill="#0a5182"/><text x="{px+offset}" y="{py-16}" font-size="18" font-weight="bold" text-anchor="{anchor}">{v:+.2f}</text>')
    svg.append('''<text x="466" y="510" text-anchor="middle" font-size="14">Locks since the selected position  ·  47 games × 12 paired probes  ·  Pointwise 95% game bootstrap</text>
</g></g></svg>''')
    (dst/'curve.svg').write_text('\n'.join(svg)+'\n')

if __name__=='__main__':curve(*map(Path,sys.argv[1:]))
