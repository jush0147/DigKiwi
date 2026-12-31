// legal.h     The engine's V2 landing rule (blockfish-engine/src/ai/flux.rs, Neon 9b3069d) copied for six rows above the garbage; tables and sample answers printed by print.patch.
#pragma once
#include <cstdio>
#include <cstdint>
#include <cstdlib>
struct Legal{ static constexpr uint64_t ROW=1023,COL=0x4010040100401ull; typedef unsigned __int128 W;
  struct Shift{uint64_t mask,columns; int offset,delta;}; struct Turn{int n,to; Shift d[5];}; struct Shape{uint64_t mask,range; int s[4]; uint64_t dig;}; struct Piece{int n,ind[4]; Shape f[4]; Turn t[4][3];} p[7];
  static uint64_t rl(uint64_t x,int k){return k?x<<k|x>>(64-k):x;} static uint64_t rr(uint64_t x,int k){return k?x>>k|x<<(64-k):x;}
  bool load(const char*name){ FILE*f=fopen(name,"r"); if(!f)return false; int got=0; for(auto&q:p){ got+=fscanf(f,"%d%d%d%d%d",&q.n,q.ind,q.ind+1,q.ind+2,q.ind+3)==5; for(int i=0;i<q.n;i++){auto&s=q.f[i]; got+=fscanf(f,"%lu%lu%d%d%d%d%lu",&s.mask,&s.range,s.s,s.s+1,s.s+2,s.s+3,&s.dig)==7;} for(auto&r:q.t)for(auto&t:r){ got+=fscanf(f,"%d%d",&t.n,&t.to)==2; for(int i=0;i<t.n;i++)got+=fscanf(f,"%lu%lu%d%d",&t.d[i].mask,&t.d[i].columns,&t.d[i].offset,&t.d[i].delta)==4; } } fclose(f); return got==410; }
  static uint64_t sift(uint64_t a){ uint64_t x=a&(a>>1); x&=x>>2; uint64_t full=x&(x>>4)&(a>>8)&(a>>9)&COL; while(full){int i=63-__builtin_clzll(full); uint64_t keep=(1ull<<i)-1; a=(a&keep)|((a>>10)&~keep); full&=keep;} return a; }
  void landings(int k,uint64_t a,uint64_t hole,uint64_t out[4])const{ const Piece&q=p[k]; uint64_t valid[4]={},rest[4]={},drops[4]={},tucks=0; W above[4]={};
    for(int r=0;r<q.n;r++){ auto&f=q.f[r]; auto*s=f.s; uint64_t hit=(a>>s[0])|(a>>s[1])|(a>>s[2])|(a>>s[3]),dig=0; if(f.dig)dig=(hole>>s[0])&f.range&~((a>>(s[1]-10))|(a>>(s[2]-10))|(a>>(s[3]-10))); uint64_t roof=hit|(hit>>10); roof|=roof>>20; roof|=roof>>20;
      valid[r]=(((f.range&~hit)<<10)&(COL*ROW))|dig; rest[r]=valid[r]&~(valid[r]<<10); drops[r]=rest[r]&~roof; tucks|=rest[r]&roof;
      W grid=0; for(int y=0;y<10;y++)grid|=(W)1<<(10*y); above[r]=(((W)(f.range&ROW)*grid)&~(W)((f.range&((1ull<<50)-1))|hit))<<10; }
    for(int r=0;r<4;r++)out[r]=drops[r]; if(!tucks)return; uint64_t front[4],seen[4]; for(int r=0;r<4;r++)front[r]=seen[r]=drops[q.ind[r]];
    for(;;){ uint64_t next[4]={}; for(int r=0;r<4;r++){ uint64_t src=front[r]; if(!src)continue; next[r]|=((src&~(COL*512))<<1)|((src&~COL)>>1);
        for(auto&t:q.t[r]){ uint64_t target=valid[q.ind[t.to]],left=src; for(int i=0;i<t.n;i++){ auto&d=t.d[i]; uint64_t hit=rl(left&d.mask,d.delta)&target; next[t.to]|=hit; W up=above[q.ind[t.to]]; W high=d.offset>=0?up>>d.offset:up<<-d.offset; left&=~(rr(hit,d.delta)|((uint64_t)high&d.columns)); if(!left)break; } } }
      uint64_t any=0; for(int r=0;r<4;r++){ int i=q.ind[r]; uint64_t moved=next[r]&valid[i],fall=moved&~rest[i]; while(fall){fall>>=10; moved|=fall; fall&=~rest[i];} uint64_t add=moved&rest[i]&~seen[r]; seen[r]|=add; front[r]=add; any|=add; out[i]|=add; } if(!any)break; } }
  template<class E> void each(int k,uint64_t cap,uint64_t hole,E emit)const{ uint64_t l[4]; landings(k,cap,hole,l); for(int r=0;r<p[k].n;r++)for(uint64_t b=l[r];b;b&=b-1){ int i=__builtin_ctzll(b); bool dig=i<10; uint64_t m=p[k].f[r].mask; emit(sift(dig?cap|(m>>10)<<i:cap|m<<(i-10)),dig,r,i-10); } } };
