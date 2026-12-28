// Emit the diagram from the four key sequences and the archived board.
import {readFileSync} from 'node:fs'
import {cells,spawn,move} from '../../deploy/physics.mjs'
const {original:o,cases}=JSON.parse(readFileSync(new URL('evidence/actual.json',import.meta.url),'utf8'))
const out=[`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1040 512" width="1040" height="512" role="img" aria-labelledby="title desc">
<title id="title">The only perfect seven-dig move cannot reach nine</title>
<desc id="desc">The two L landings at 92 locks on board 62. Wide gives up 6 of 120 short wins and has 308 of 720 nine-dig wins. The other move has none.</desc>
<rect width="1040" height="512" rx="18" fill="#112336"/>
<g font-family="Arial, sans-serif" fill="#f2f6fb">`]
const text=(x,y,s,t,color='#f2f6fb',w=400)=>out.push(`<text x="${x}" y="${y}" font-size="${s}" font-weight="${w}" fill="${color}">${t}</text>`)
const rect=(x,y,w,h,c,r=2)=>out.push(`<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="${c}"/>`)
const light='#bdd0df',colors=['#ffc068','#75e7d1']
text(32,44,29,'The only perfect seven-dig move cannot reach nine',undefined,700)
text(32,77,18,'Game 62   ·   92 pieces locked   ·   Current L   ·   Hold S   ·   Next Z I J T T',light)
for(let j=0;j<2;j++){
  const key=j?'6/1/3/1':'6/3/5/1'
  const x=32+j*243
  const a=cases.filter(c=>c.key===key)
  const labels=['CCW   ·   Column 5','CW   ·   Column 3']
  text(x,126,18,labels[j],colors[j],700)
  const input=Object.values(a[0].routes)[0][0]
  const piece=input.reduce((p,k)=>move(o,p,k),spawn(o.rows,o.current))
  const block=cells(piece)
  for(let y=0;y<13;y++)for(let c=0;c<10;c++){
    const ink=block.some(([t,b])=>t===y&&b===c)?'#ff9249':(o.rows[y]>>c&1)?(y>=9?'#70bde1':'#698298'):'#21394c'
    rect(x+21*c,150+21*(12-y),19.5,19.5,ink)
  }
  for(const [i,k]of [6,7,8,9].entries()){
    const n=Object.keys(a.find(c=>c.k===k)?.routes||{}).length
    const y=162+73*i+j*24,total=[30,120,360,720][i]
    if(!j)text(524,y+23,18,k+' digs',light)
    rect(597,y,247,15,'#263e52',3)
    if(n)rect(597,y,247*n/total,15,colors[j],3)
    text(862,y+14,18,n+' / '+total,colors[j],700)
  }
}
text(524,126,18,'Wins within two extra locks',light,700)
text(32,453,17,'Seven-dig optimum',colors[0],700)
text(275,453,17,'Wide as played',colors[1],700)
text(32,488,16,'Scores optimize each deadline separately. At nine digs, relaxed gravity allows up to 310 for Wide’s first move.',light)
out.push('</g></svg>')
console.log(out.join('\n'))
