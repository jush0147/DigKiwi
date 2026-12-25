//! Open League (<4 KB, tiny distilled MLP): 128->12->1, L/R symmetry, 91-level ASCII int8.
use super::View;
const S:[f32;6]=[0.0363354,0.0167015,0.0164052,0.0959942,1.0000000,0.0000000];
const W:&[u8]=b"RRMMJORRJQOPSVVOKLRNJSWSPILJMOUUKOOPPQIITRURHQNOQSPLOWRPNQOMQPXNNXQOKQRLQPHQVYTPPQQLNRQPNWPPPQOMQNSRUUTOLSTNQPPRNSMPNPOKNXOQRQQKQINNPLQPOMQQMONQOMPTLORORKNNOUPTPLRMNJMPMNLSOHSORKQROSPQQHPMOKPRMPRQOJPNPLPRMQQPPIPMQNORSPONQLOPPPPRNRTQPPPLPLQPQXQPSQPMONNMS=RJXJVSRVKQOTNNJPRRPUHQSPWLHNQQOWSQRQBNQRSUOVRPROPNQRRPQVMORPROPSOOPUPNPNPNPQMPPRROSNQMPSPPRVOOPSRQUNQKOLRNQNPSMTQRPKPOQXNQMTLSOOSORNOPTQLROMQMOPJQYQNRNMNNPNYQPRNPPLNNOROOPOPQNKQOOQRPSOSOOLROQQQNQQQPPKONORQPRRORQOOOOPOOPPQOQLSPOPQORORPQSSOLTNTPULSPOPKTMMSNRKXMMMITPNSUSKUMNMKQSRQOSJSMMLIOOKPNSPWOOMKRPLOOSQTOMNJNPLOOTQTPRPLMNQPOPOTOOOKQQPRRRPSRSPLRRTMQOPRQNLKQSPPMNJUONNHKRHNRPLUOMKNLOJQTPJZMPIOQNTTONOVNMIKSORSMOOXPMKIONPUNMTYONLLQQNRRMQVPNNKMRORSOPTQNNJQSSLRRQOOORLTXPS`NKUGS:YN8YXWPOZTUJZMRYSFOOURPLXNWTSFRPOVQZXLT>SQVNTVS]VPPPPPPPPPPPPRRSQVQOSPQ>VMEYRWQQTRQETNNXPBNPTSRMUNWQPDMPOQQZUMQCRJNSSTRYVNQHSUQQNQQWSPPNRVQMMRQSTOPOUQTKPRRRTNRQVTSKQPRSVRQTVRSMRPRPXPPPPPPPPPPPPMRRSVOPQRQEVOIVSNQOWPQEUOLXQGQPTRQLTPUSQCPNSQRSUPQDPOQTRRQWUNOKSSRQPSQUTPONSSNMQPQRUOQPRRSKQQRRULSTTVTLMSQPTTRTTTOPMRSSUKNPORNLRRORPMRPRNPPRQQKUMQRRNSRQQRPTNLMRJROVRQNUONORMOPTQQNVPNNSMSOTQQQTPQMRSQQQSRRUPQQSSQNPTQRUOQPTRPLSRRQVNOVRSOMPRPOTSTVOUQNLPQRSOPQRPMOTQSPUTHHSIQGBqQPWRFWKVHM_8O_UNRQXLSRSJTLXOhNRLTOUHSIWPMYSTQUXJSPXJCLVOTQL]QQWKVPURQNIVQJXZLKPLPLNTOQPOOWNWLOVMOTMNRPRMQRONQMTNYNPOQQTNRLPMRTORNTQOQPQQJLQNTPNROPPQRPPOPOJRONPPPRQPQRQLNOPGVVW[ARrRZQBBVKXMFZbPYPIKQVk]@GiQpQBQLP]MJT]LbVA[]aRZFTqn:_=xa]_YLW~.@TAKLLLAFk_VNJ'KROPY.;]UJP2RSOGSD<VRMPFHUV:SDYQbTMRMQM6SUKISTORRMQDQRFRMFOWfQPOIPOVJLMROSQjRLU`NRSR6HQpJLBWdZK~3ec6e:f~o3f-~";
#[inline]fn q(b:u8)->f32{((b-35-(b>92)as u8)as i32-45)as f32}
#[inline]fn mp(p:usize)->usize{match p{3=>4,4=>3,5=>6,6=>5,x=>x}}
pub fn neon_open4(v:&View)->f32{
let mut hc=[10;4];for i in 0..4{if let Some(c)=v.hole(i){hc[i]=c;}}
let f=hc[0]<10&&hc[0]>=5;let rr=v.rows();let mut r=[0u16;6];
for y in 0..6{r[y]=if f{rr[y].reverse_bits()>>6}else{rr[y]};}
if f{for c in &mut hc{if *c<10{*c=9-*c;}}}
let hd=if f{mp(v.hold)}else{v.hold};
let mut bg=0u8;for p in 0..7{if v.may_come(p){bg|=1<<if f{mp(p)}else{p};}}
let(mut on,mut n)=([0usize;80],0);
for y in 0..6{let mut b=r[y];while b!=0{on[n]=y*10+b.trailing_zeros()as usize;n+=1;b&=b-1;}}
on[n]=60+hc[0].min(5);n+=1;for i in 1..4{on[n]=66+(i-1)*11+hc[i];n+=1;}
on[n]=99+hd;n+=1;for p in 0..7{if bg>>p&1!=0{on[n]=106+p;n+=1;}}
let mut ab=[0u16;7];for y in(0..6).rev(){ab[y]=ab[y+1]|r[y];}
let(mut cr,mut ct,mut cb,mut bk,mut cw,mut rt)=(0u32,0u32,0u16,0u32,0u32,0u32);
for y in 0..6{let c=!r[y]&1023&ab[y+1];if c!=0{cr+=1;ct+=c.count_ones();}
let b=r[y]&cb;if b!=0{bk+=b.count_ones();cw+=10-r[y].count_ones();}cb|=c;
let w=(r[y]<<1)|2049;rt+=((w^(w>>1))&2047).count_ones();}
let pn:u32=(0..3).map(|y|(!r[y]&1023&((r[y]<<1)|1)&((r[y]>>1)|512)).count_ones()).sum();
let mut h=[0usize;10];for c in 0..10{for y in(0..6).rev(){if r[y]>>c&1!=0{h[c]=y+1;break;}}}
let w3=(0..10).filter(|&c|(if c>0{h[c-1]}else{6}).min(if c<9{h[c+1]}else{6}).saturating_sub(h[c])>=3).count();
let wk=|i:usize|if hc[i]>=10{0.}else{(0..6).filter(|&y|r[y]>>hc[i]&1!=0).map(|y|10-r[y].count_ones()).sum::<u32>()as f32};
let d0=if hc[0]<10{(0..6).filter(|&y|r[y]>>hc[0]&1!=0).map(|y|(!r[y]&1023&ab[y+1]).count_ones()).sum::<u32>()as f32}else{0.};
let p0=(hc[0]>=10||(r[0]>>hc[0]&1!=0))as u8 as f32;let p1=(hc[1]>=10||(r[0]>>hc[1]&1!=0))as u8 as f32;
let ex=[v.cells()as f32/30.,ct as f32/10.,bk as f32/10.,cr as f32/6.,cw as f32/30.,rt as f32/30.,pn as f32/6.,wk(0)/20.,wk(1)/20.,wk(2)/20.,p0,p1,*h.iter().max().unwrap()as f32/6.,w3 as f32/3.,d0/5.];
let mut ac=[0i32;12];for &i in &on[..n]{let o=i*12;for j in 0..12{let b=W[o+j];ac[j]+=(b-35-(b>92)as u8)as i32-45;}}
let mut a=[0f32;12];for j in 0..12{a[j]=ac[j]as f32*S[0]+q(W[1536+j])*S[1];}
for(k,&xv)in ex.iter().enumerate(){if xv!=0.{let o=(113+k)*12;let xs=xv*S[0];for j in 0..12{a[j]+=q(W[o+j])*xs;}}}
let mut out=q(W[1560])*S[3];for j in 0..12{if a[j]>0.{out+=a[j]*q(W[1548+j])*S[2];}}out
}
