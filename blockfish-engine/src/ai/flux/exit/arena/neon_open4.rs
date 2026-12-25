//! Open League (<4 KB, tiny MLP v2): 176->9->1, 19-level 3-in-2 ASCII QAT, hole 5x3 patches + digs.
use super::View;
const S:[f32;7]=[0.0616793,0.1760889,0.0112707,0.0177978,0.0936867,1.0000000,0.0000000];
const W:&[u8]=b"<}L`A2A0HdLs@hHd@{<}P^Lt<}HdHc<jLaHv@zL`Hc@gL`HcDvHdHwI,HbHsH:L`GpDbHbP%HMHbL%H9L_G_L7L_H(LJL^H<LJL_L9HMPZH;H`DfH>HMHbH;Ht@hH<@zHcHME/HbHbA1DfHbEBHbHNA1HbLKA1DeHODwHbH:@zDdHMHbHbL8L8DeHuDSDeHOHODeL%H<HbH<H<@hHNH;DeHOH<DfHND>DeH;DSDeHOD=HbHOA4HbHbD{HbPIM,DeLKM+<kD?Hv@hL&I.DfL9Dy@hL9A4DeHbE2L`L9E1HcHuE0<mL9IC@hGrP_DeH'T]@jL_QO<mH;Q=<lL%U'@jH(Q*HbL&ICHbO~Hu@jL:HeH`HZL74k%v)JL_E-HJ4zmwL`@e@iPIDe0qH8<le+PMiP##L5DeXJL_HdH_HvL]DyM:HdDR&.eMK3I>DfHNI-L^DeHbDdHb@g@hM=({H^Po<V<kEAHbDdL_L`HbDdL8HbH;`NXONhHMHcH;P]HaHaL_HbDeI,HcHN&RTVL_I,HcHcHuL_HvO~HeI?T2HeDvT4TY@{TGTX@zT4TWA2HbHbHbL8HcIALLHd@yL`HcDvLLHbDeLLPZ@gP]L^@TPIL^DPPIP[DeP6L_HuT2LaM)HbHbHbL9XVDeLLP^DPL9HcHbLLHcDQPIHb@{PIL^DxPIHbDwPIL^I,LLL_HuXVL_I+DTHcDePIP^DeLLLaDeLLL`DdLLL`DxLLHbDwPIL_LrPJL^HbPJL^I+PJL_HaPIHbHtPJL_HNXX@_8xCyXXLKPXPaE/P4LeQ/P8T^U7XCH]${P4TZ]`Lp8l<hA$L_L'HKLaE0HdL`HdHdP]LtH`Ha@zH`HaDvMVaR5wHbHbHb=KaSABHt0kepL]HZ]}HOHa@VP_XVP[LsDdLoHbHbHbL_LdL_HaHcHfDd<jHbL^@fD?DO@hX-<d8e]x4^P`H>@TL_HbDeHcHNI[PZHbQRP]HuR2XULLQPL_HuP>8nKpY;,zDQIU<lD<M,@fG^DhH_Gp=$L`Hb<kHaL_CuDcI+LI<kLreMLaDeDdD_L_y/auIU#iH:8~=Pgl<e~";
#[inline]fn u(b:u8)->u32{(b-35-(b>92)as u8)as u32}
#[inline]fn q(b:u8)->f32{u(b)as f32-45.}
#[inline]fn mp(p:usize)->usize{match p{3=>4,4=>3,5=>6,6=>5,x=>x}}
pub fn neon_open4(v:&View)->f32{
let mut hc=[10;4];for i in 0..4{if let Some(c)=v.hole(i){hc[i]=c}}
let f=hc[0]<10&&hc[0]>=5;let rr=v.rows();let mut r=[0u16;6];
for y in 0..6{r[y]=if f{rr[y].reverse_bits()>>6}else{rr[y]}}
let rp0=hc[0]>=10||(rr[0]>>hc[0]&1!=0);
let mut rd=[false;7];if !rp0{for p in 0..7{rd[p]=v.digs(p)}}
if f{for c in &mut hc{if *c<10{*c=9-*c}}}
let hd=if f{mp(v.hold)}else{v.hold};
let(mut bg,mut dg)=(0u8,[false;7]);
for p in 0..7{let m=if f{mp(p)}else{p};if v.may_come(p){bg|=1<<m}dg[m]=rd[p]}
let(mut on,mut n)=([0usize;128],0);
let mut add=|k:usize|{on[n]=k;n+=1};
for y in 0..6{let mut b=r[y];while b!=0{add(y*10+b.trailing_zeros()as usize);b&=b-1}}
for(hi,bs)in[(0,60),(1,75)]{if hc[hi]<10{let c=hc[hi];for y in 0..3{let pt=(((r[y]as u32)<<2)|0x7003)>>c&31;for dx in 0..5{if pt>>dx&1!=0{add(bs+y*5+dx)}}}}}
add(90+hc[0].min(5));for i in 1..4{add(96+(i-1)*11+hc[i])}add(129+hd);
let(mut bn,mut bd)=(0u32,0u32);
for p in 0..7{let ib=bg>>p&1!=0;if ib{add(136+p);bn+=1}if dg[p]{add(143+p)}if dg[p]&&ib{add(150+p);bd+=1}}
if dg[hd]{add(157)}
if hc[0]<10&&hc[1]<10{let d=hc[0].abs_diff(hc[1]);if d==1{add(158)}if d==2{add(159)}}
let co=|x:u16|x.count_ones();
let mut ab=[0u16;7];for y in(0..6).rev(){ab[y]=ab[y+1]|r[y]}
let(mut cr,mut ct,mut cb,mut bk,mut cw,mut rt,mut pn)=(0,0,0u16,0,0,0,0);
for y in 0..6{let c=!r[y]&1023&ab[y+1];if c!=0{cr+=1;ct+=co(c)}
let b=r[y]&cb;if b!=0{bk+=co(b);cw+=10-co(r[y])}cb|=c;
let w=(r[y]<<1)|2049;rt+=co((w^(w>>1))&2047);
if y<3{pn+=co(!r[y]&1023&((r[y]<<1)|1)&((r[y]>>1)|512))}}
let mut h=[0;10];for c in 0..10{for y in(0..6).rev(){if r[y]>>c&1!=0{h[c]=y+1;break}}}
let w3=(0..10).filter(|&c|(if c>0{h[c-1]}else{6}).min(if c<9{h[c+1]}else{6}).saturating_sub(h[c])>=3).count();
let wk=|i:usize|if hc[i]>=10{0.}else{(0..6).filter(|&y|r[y]>>hc[i]&1!=0).map(|y|10-co(r[y])).sum::<u32>()as f32};
let d0=if hc[0]<10{(0..6).filter(|&y|r[y]>>hc[0]&1!=0).map(|y|co(!r[y]&1023&ab[y+1])).sum::<u32>()as f32}else{0.};
let ex=[v.cells()as f32/30.,ct as f32/10.,bk as f32/10.,cr as f32/6.,cw as f32/30.,rt as f32/30.,pn as f32/6.,wk(0)/20.,wk(1)/20.,wk(2)/20.,rp0 as u8 as f32,(hc[1]>=10||(r[0]>>hc[1]&1!=0))as u8 as f32,*h.iter().max().unwrap()as f32/6.,w3 as f32/3.,d0/5.,bd as f32/bn.max(1)as f32];
let mut a=[0f32;9];for j in 0..9{a[j]=q(W[1056+j])*S[2]}
let mut dec=|o:usize,s:f32|{for t in 0..3{let c=u(W[o+2*t])*91+u(W[o+2*t+1]);a[3*t]+=((c/361)as i32-9)as f32*s;a[3*t+1]+=(((c/19)%19)as i32-9)as f32*s;a[3*t+2]+=((c%19)as i32-9)as f32*s}};
for &i in &on[..n]{dec(i*6,S[0])}
for(k,&xv)in ex.iter().enumerate(){if xv!=0.{dec(960+k*6,xv*S[1])}}
let mut out=q(W[1074])*S[4];for j in 0..9{if a[j]>0.{out+=a[j]*q(W[1065+j])*S[3]}}out
}
