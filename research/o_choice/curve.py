"""Plot paired elapsed lock counts at equal garbage progress."""
import json,sys
a=json.load(open(sys.argv[1]))['all']
d=[u-v for u,v in zip(a['C']['times'],a['W']['times'])]
print('''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 410" role="img" aria-labelledby="title">
<title id="title">Compared with Wide, completing the local route saves 2.74 pieces by hole six and costs 3.16 by hole seven.</title>
<rect width="920" height="410" rx="12" fill="#101b2c"/>
<g font-family="system-ui, sans-serif" fill="#eaf2fe">''')
def text(x,y,s,size=15,c='#aabed5',weight=500,anchor='start'):
    print(f'<text x="{x}" y="{y}" font-size="{size}" fill="{c}" font-weight="{weight}" text-anchor="{anchor}">{s}</text>')
text(26,39,'A lead at hole six becomes a deficit at hole seven',24,'#eaf2fe',700)
text(26,68,'Mean pieces to reach each hole, forced local route minus Wide   /   224 paired continuations')
def y(delta):
    return 222-33*delta
for k in [3,2,1,0,-1,-2,-3]:
    color='#6685a2' if k==0 else '#263751'
    print(f'<path d="M65 {y(k)}H891" stroke="{color}" stroke-width="1.5"/>')
    text(50,y(k)+5,f'{k:+d}' if k else '0',14,anchor='end')
for j,z in enumerate(d):
    x=100+68.7*j
    c='#69dcc2' if z<0 else '#ffab79'
    print(f'<rect x="{x-20:.2f}" y="{min(y(z),222):.2f}" width="40" height="{33*abs(z):.2f}" fill="{c}" rx="3"/>')
    text(x,352,j+1,15,anchor='middle')
    text(x,y(z)+(21 if z<0 else -9),f'{z:+.2f}',16 if j in (5,6) else 13,c,700 if j in (5,6) else 500,'middle')
text(65,386,'Garbage rows cleared since the decision')
text(888,386,'Seven selected starts   /   exploratory',14,anchor='end')
print('</g></svg>')
