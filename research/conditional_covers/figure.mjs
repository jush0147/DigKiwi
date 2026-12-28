import {readFileSync} from 'node:fs'
import {spawn,move,cells} from '../../deploy/physics.mjs'

const d=JSON.parse(readFileSync(new URL('evidence/game12.json',import.meta.url),'utf8'))
const o=d.board
const out=[`<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="552" viewBox="0 0 1080 552" role="img" aria-labelledby="t desc">
<title id="t">Why the third choice matters</title>
<desc id="desc">Three example T placements on game 12. A alone wins test one, B alone wins test two. A and B separately win tests three and four. Only C wins both.</desc>
<rect width="1080" height="552" rx="16" fill="#102234"/>
<g font-family="Arial,sans-serif" fill="#f4f8fb">`]
const ink='#bbcedf',yes='#80e5ca',no='#8fa6ba'
const text=(x,y,s,t,c='#f4f8fb',w=400)=>out.push(`<text x="${x}" y="${y}" font-size="${s}" font-weight="${w}" fill="${c}">${t}</text>`)
const rect=(x,y,w,h,c,r=2)=>out.push(`<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="${c}"/>`)
text(30,42,28,'Two choices cover each future separately. A third covers both.',undefined,700)
text(30,76,18,'Game 12   ·   Alternative opening   ·   Current T   ·   Hold L   ·   Next T Z S J L   ·   Before line clears',ink)
const tests=d.examples.flatMap(e=>e.demands.map(([w,k],j)=>[w.slice(0,k-3),k,BigInt('0x'+e.individual[j])]))
for(const [i,e] of d.examples.entries()){
  const [key,paths]=Object.entries(e.routes)[0],x=30+189*i
  const input=paths[0][0]
  const shape=cells(input.reduce((p,k)=>move(o,p,k),spawn(o.rows,o.current)))
  text(x,121,18,['A   ·   Dig','B   ·   Flat','C   ·   High'][i],undefined,700)
  for(let y=0;y<16;y++)for(let c=0;c<10;c++){
    const color=shape.some(([r,j])=>r===y&&j===c)?'#df9bf7':o.rows[y]>>c&1?(y<9?'#667e94':'#70bde1'):'#20394e'
    rect(x+c*17,138+(15-y)*17,15.8,15.8,color)
  }
  text(872+65*i,146,19,'ABC'[i],undefined,700)
  const bit=1n<<BigInt(d.keys.indexOf(key))
  const values=tests.map(t=>!!(t[2]&bit))
  values.push(values[2]&&values[3])
  values.forEach((hit,j)=>text(864+65*i,193+j*48,17,hit?'Yes':'—',hit?yes:no,700))
}
text(623,146,18,'Reveals',ink)
text(768,146,18,'Digs',ink)
for(const [j,[w,k]]of tests.entries()){
  const y=193+j*48
  text(623,y,19,w,undefined,700)
  text(782,y,18,k,ink)
}
rect(621,360,425,1,'#506880')
text(623,385,17,'Last two together',yes,700)
text(30,458,18,'Only the initial L is visible when the first T lands. The next reveal, I or O, can guide the second move.',ink)
text(30,494,18,'Each column shows one representative. All 15 viable first moves were checked.',ink)
text(30,527,16,'A target of k garbage rows allows k + 2 locks. The first three reveals finish the current bag.',ink)
out.push('</g></svg>')
console.log(out.join('\n'))
