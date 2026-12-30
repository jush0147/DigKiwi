// roof.cpp: order.cpp with the real game allowed eleven rows above the garbage instead of six (struct Tall, moves of #141 in moves.hpp). Modes and arguments as order.cpp, plus the shapes file; mode "tall" for the fewest, "rush" for the hurry of #379. See roof.sh.
// order.cpp MODE CAP BOARDS N MOST D LEGAL     Fewest locks for the next D holes with the pieces and holes that really came (offline, not a live result). BOARDS from take.py, LEGAL = legal.txt.
//   bound   the lower bounds only: by shape (SEVERAL.md), and with the order of pieces and one Hold (ORDER.md)          check   against a freer game with that order: any place that is free, no support, no way in, pieces may be thrown away (aided: with the bound to cut it)
//   real    the exact minimum with the engine's own moves, six rows above the garbage at most, the bound cuts the search  plain   the same with nothing to cut it but "one lock digs one hole"
//   rush    six holes in all, with the first D as fast as they can go, or after the player's own first D. Prints for each board: game, locks for the first D, for six, for six in a hurry, the player's first D, six after those, the player's six
// More than CAP locks are not looked for; a search is given up after MOST states. EACH=1 writes every board to stderr: D, game, bound by shape, with order, minimum, really taken.
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cstdint>
#include <vector>
#include <array>
#include <set>
#include <map>
#include <unordered_map>
#include <thread>
#include <algorithm>
#include <string>
#include "../legal.h"
using namespace std; const int FULL=1023,H=16,INF=99; int pc(int x){return __builtin_popcount(x);} typedef array<int,H> A; const char*NAME="IOTSZJL"; const int ODD[7]={4,0,2,2,2,2,2};
struct Form{int h,kind; array<int,4> r;}; vector<Form> F; vector<Form> G[10];
void forms(){ vector<vector<pair<int,int>>> base={{{0,0},{0,1},{0,2},{0,3}},{{0,0},{0,1},{1,0},{1,1}},{{0,0},{0,1},{0,2},{1,1}},{{0,0},{0,1},{1,1},{1,2}},{{0,1},{0,2},{1,0},{1,1}},{{0,0},{0,1},{0,2},{1,0}},{{0,0},{0,1},{0,2},{1,2}}};
  for(int k=0;k<7;k++){ set<vector<pair<int,int>>> seen; auto s=base[k]; for(int q=0;q<4;q++){ for(auto&[y,x]:s){int t=y;y=-x;x=t;} int a=99,b=99; for(auto&[y,x]:s)a=min(a,y),b=min(b,x); for(auto&[y,x]:s)y-=a,x-=b; sort(s.begin(),s.end()); if(!seen.insert(s).second)continue; int w=0,h=0; for(auto&[y,x]:s)w=max(w,x),h=max(h,y);
    for(int o=0;o+w<10;o++){Form f{h+1,k,{0,0,0,0}}; for(auto&[y,x]:s)f.r[y]|=1<<(x+o); F.push_back(f); if(pc(f.r[0])==1)G[__builtin_ctz(f.r[0])].push_back({h,k,{f.r[1],f.r[2],f.r[3],0}});} } } }
struct Case{A r; vector<int> q,h,took; int game; A then[5]; int hold[5];};
struct Bill{int locks,odd;}; bool ALONE=false; /* one group for all, as the bank of #352 */ // preparations by the groups, and the odd runs, of the rows gone
Bill bill(const A&r,uint32_t gone){ if(!gone)return{0,0}; int Z=32-__builtin_clz(gone); int R[96],Y[96],id[96],n=0,from[17],odd=0; for(int y=0;y<Z;y++){from[y]=n; int m=FULL&~r[y]; while(m){int q=m&-m,e=(m+q)&~m; if(gone>>y&1)odd+=pc(e-q)&1; R[n]=e-q; Y[n]=y; id[n]=n; n++; m&=~(e-1);} } from[Z]=n;
  auto root=[&](int a){while(id[a]!=a)a=id[a]=id[id[a]]; return a;}; for(int a=0;a<n;a++)for(int b=from[Y[a]+1];b<n;b++)if(ALONE||(R[a]&R[b])){int x=root(a),y=root(b); if(x!=y)id[max(x,y)]=min(x,y);}
  int s=0; for(int g=0;g<n;g++)if(id[g]==g){int k=0,most=0,per=0,at=-1; for(int a=g;a<n;a++)if((gone>>Y[a]&1)&&root(a)==g){k+=pc(R[a]); if(Y[a]!=at)per=0,at=Y[a]; most=max(most,++per);} s+=max((k+3)/4,most);} return{s,odd}; }
uint64_t mix(uint64_t h,uint64_t v){h^=v+0x9e3779b97f4a7c15ull+(h<<6)+(h>>2); return h*0xff51afd7ed558ccdull;}
struct Plan{ // earliest locks T[r] at which j digs are done and r is in Hold
  typedef array<signed char,7> E; const int*q; const int*h; int L,D,N; int V[64],nx[64][7]; unordered_map<uint64_t,char> no; bool order=true,alone=false;
  void tape(const int*s,int n){ q=s; L=n; int v=0; for(int i=0;i<n;i++)V[i]=v+=ODD[s[i]]; for(int k=0;k<7;k++){int z=INF; for(int i=n-1;i>=0;i--){nx[i][k]=z; if(s[i]==k)z=i;}} }
  bool dig(const E&T,int j,Bill b,int vd,int kind,E&U){ int A[7],lo=INF; for(int r=0;r<7;r++)lo=min<int>(lo,T[r]); for(int r=0;r<7;r++){ int s=min<int>(T[r],lo<L?nx[lo][r]:INF); if(s<INF){ s=max(s,j+b.locks); while(s<L&&V[s]-ODD[r]-vd<b.odd)s++; if(s>=L)s=INF; } A[r]=s; }
    int best=INF; for(int r=0;r<7;r++){int t=INF; if(A[kind]<L)t=nx[A[kind]][r]; if(A[r]<L)t=min(t,nx[A[r]][kind]); U[r]=t; best=min(best,t);} return best<=N-(D-j-1); }
  bool go(const A&r,uint32_t gone,int j,const E&T,int vd){ if(j==D)return true; uint64_t key=j*31+gone*64ull+(uint64_t)vd<<20; key=mix(key,gone*32+j); for(int y=0;y<H;y++)if(r[y])key=mix(key,r[y]*32+y); for(int k=0;k<7;k++)key=mix(key,T[k]+200*k); if(no.count(key))return false; int x=h[j]; uint32_t g=gone;
    for(int y=0;y<H-3;y++){ if(g>>y&1)continue; if(j+bill(r,g).locks+(D-j)>N)break; if(!(r[y]>>x&1))for(auto&f:G[x]){ if(r[y]&f.r[0])continue; if(up(r,g,j,f,1,y,T,vd))return true; } g|=1u<<y; } no[key]=1; return false; }
  bool up(const A&r,uint32_t gone,int j,const Form&f,int layer,int y,const E&T,int vd){ A t=r; t[y]|=f.r[layer-1]; if(layer==f.h){ E U; Bill b=bill(t,gone); if(order){ if(!dig(T,j,b,vd,f.kind,U))return false; } else { if(b.locks+D>N)return false; U=T; } return go(t,gone,j+1,U,vd+(order?ODD[f.kind]:0)); }
    uint32_t g=gone; for(int z=y+1;z<H-2;z++){ if(g>>z&1)continue; if(!(r[z]&f.r[layer])&&up(t,g,j,f,layer+1,z,T,vd))return true; g|=1u<<z; if(j+bill(r,g).locks+(D-j)>N)break; } return false; }
  bool within(const A&r,const int*s,int n,const int*holes,int d,int most){ tape(s,n); h=holes; D=d; N=most; no.clear(); E T; T.fill(INF); T[s[0]]=0; return go(r,0,0,T,0); } };
int least(Plan&p,const Case&c,int d,int cap){ for(int n=d;n<=cap;n++)if(p.within(c.r,c.q.data(),c.q.size(),c.h.data(),d,n))return n; return cap+1; }
int TOP=99; bool KEEP=false; // KEEP: no piece may be thrown away; TOP: rows above the garbage
struct Truth{ Plan p; const Case*c; int D,N; long seen,most; int aid; unordered_map<uint64_t,char> no;
  // t locks done, hand in Hold
  bool can(const vector<int>&r,int j,int t,int hand){ if(j==D)return true; int left=N-t; if(left<D-j)return false; if(++seen>most)return false; uint64_t k=mix(j*97+t,hand); for(int m:r)k=mix(k,m+7); if(no.count(k))return false;
    if((int)r.size()<=H-5){ A a{}; for(size_t y=0;y<r.size();y++)a[y]=r[y]; bool ok=true; if(aid){ int s[64]; s[0]=hand; int n=1; for(int i=t+1;i<(int)c->q.size();i++)s[n++]=c->q[i]; ok=p.within(a,s,n,c->h.data()+j,D-j,left); } else { // area alone: rows below the floors of Lift
        int last[10],cur=0; fill(last,last+10,-1); for(int i=j;i<D&&ok;i++){int x=c->h[i],y=max(cur,last[x]+1); while(y<H&&(a[y]>>x&1))y++; cur=y; last[x]=y; int n=0; for(int z=0;z<y;z++)n+=10-pc(a[z]); ok=n<=4*(left-(D-j))+3*(i-j);} } if(!ok){no[k]=1;return false;} }
    int x=c->h[j],in=c->q[t+1]; auto put=[&](int i,const Form&f){ vector<int> o; for(int a=0;a<f.h;a++)if(i+a<(int)r.size()&&(r[i+a]&f.r[a]))return vector<int>{-1}; int n=max((int)r.size(),i+f.h); for(int y=0;y<n;y++){int m=(y<(int)r.size()?r[y]:0)|(y>=i&&y-i<f.h?f.r[y-i]:0); if(m!=FULL)o.push_back(m);} while(o.size()&&!o.back())o.pop_back(); return o; };
    for(int w=0;w<(hand==in?1:2);w++){ int kind=w?hand:in,keep=w?in:hand; for(auto&f:G[x])if(f.kind==kind){auto o=put(0,f); if(o.size()&&o[0]<0)continue; if(can(o,j+1,t+1,keep))return true;} if(left>D-j){ if(!KEEP&&can(r,j,t+1,keep))return true; for(int i=0;i<=(KEEP?TOP:(int)r.size());i++)for(auto&f:F)if(f.kind==kind&&i+f.h<=TOP){auto o=put(i,f); if(o.size()&&o[0]<0)continue; if(can(o,j,t+1,keep))return true;} } }
    if(seen<=most)no[k]=1; return false; }
  int find(const Case&q,int d,int cap,int from){ c=&q; D=d; vector<int> r; for(int y=0;y<H;y++)r.push_back(q.r[y]); while(r.size()&&!r.back())r.pop_back(); for(N=from;N<=cap;N++){no.clear(); seen=0; if(can(r,0,0,q.q[0]))return N; if(seen>most)return -1;} return cap+1; } };
// The fewest locks the engine's own moves need: true order, one Hold, six rows above the garbage at most.
struct Real{ Plan p; const Legal*g; const Case*c; int D,N,rush=0,by=0; long seen,most; unordered_map<uint64_t,char> no; vector<array<int,4>> path; bool plain=false; uint64_t endcap; int endhand;
  static A rows(uint64_t a){ A r; r.fill(0); for(int y=0;y<6;y++)r[y]=a>>(10*y)&1023; return r; }
  bool hope(uint64_t cap,int j,int t,int hand){ return (j>=rush||hope(cap,j,t,hand,rush,by))&&hope(cap,j,t,hand,D,N); }
  bool hope(uint64_t cap,int j,int t,int hand,int D,int N){ if(N-t<D-j)return false; if(j==D)return true; A r=rows(cap); int last[10],cur=0; fill(last,last+10,-1); for(int i=j;i<D;i++){int x=c->h[i],y=max(cur,last[x]+1); while(y<H&&(r[y]>>x&1))y++; cur=y; last[x]=y; int n=0; for(int z=0;z<y;z++)n+=10-pc(r[z]); if(n>4*(N-t-(D-j))+3*(i-j))return false;}
    int s[64],n=1; s[0]=hand; for(int i=t+1;i<(int)c->q.size();i++)s[n++]=c->q[i]; return p.within(r,s,n,c->h.data()+j,D-j,N-t); }
  bool can(uint64_t cap,int j,int t,int hand){ if(j==D){endcap=cap;endhand=hand;return true;} if(plain&&N-t<D-j)return false; if(++seen>most)return false; uint64_t k=mix(mix(cap,hand*1000+t),j); if(no.count(k))return false; if(!plain&&!hope(cap,j,t,hand)){no[k]=1;return false;} int in=c->q[t+1]; bool ok=false; struct S{uint64_t cap;int keep,r,x,kind;}; vector<S> dig,put;
    for(int w=0;w<(hand==in?1:2);w++){int kind=w?hand:in,keep=w?in:hand; g->each(kind,cap,1ull<<c->h[j],[&](uint64_t a,bool d,int r,int x){(d?dig:put).push_back({a,keep,r,x,kind});});}
    for(int w=0;w<2&&!ok;w++)for(auto&s:w?put:dig)if(can(s.cap,j+!w,t+1,s.keep)){path.push_back({s.kind,s.r,s.x,!w}); ok=true; break;} if(!ok&&seen<=most)no[k]=1; return ok; }
  int find(const Case&q,int d,int cap,int from){ c=&q; D=d; uint64_t a=0; for(int y=0;y<H;y++){ if(y>=6&&q.r[y])return -2; if(y<6)a|=(uint64_t)q.r[y]<<(10*y);} for(N=from;N<=cap;N++){no.clear(); seen=0; path.clear(); if(can(a,0,0,q.q[0]))return N; if(seen>most)return -1;} return cap+1; } };
#include "moves.hpp"
// The same with eleven rows above the garbage; the moves of #141 (rules.hpp).
struct Tall{ Plan p; const Case*c; int D,N,rush=0,by=0; long seen,most; unordered_map<uint64_t,char> no; static constexpr const char*T="IJLOSTZ"; int to[7]; Tall(){for(int k=0;k<7;k++)to[k]=strchr(T,NAME[k])-T;}
  static A rows(U a){ A r; r.fill(0); for(int y=0;y<11;y++)r[y]=int(a>>(10*y)&1023); return r; }
  bool hope(U cap,int j,int t,int hand){ return (j>=rush||hope(cap,j,t,hand,rush,by))&&hope(cap,j,t,hand,D,N); }
  bool hope(U cap,int j,int t,int hand,int D,int N){ if(N-t<D-j)return false; if(j==D)return true; A r=rows(cap); int last[10],cur=0; fill(last,last+10,-1); for(int i=j;i<D;i++){int x=c->h[i],y=max(cur,last[x]+1); while(y<H&&(r[y]>>x&1))y++; cur=y; last[x]=y; int n=0; for(int z=0;z<min(y,H);z++)n+=10-pc(r[z]); if(n>4*(N-t-(D-j))+3*(i-j))return false;}
    int s[64],n=1; s[0]=hand; for(int i=t+1;i<(int)c->q.size();i++)s[n++]=c->q[i]; return p.within(r,s,n,c->h.data()+j,D-j,N-t); }
  bool can(U cap,int j,int t,int hand){ if(j==D)return true; if(++seen>most)return false; uint64_t k=mix(mix(mix(uint64_t(cap),uint64_t(cap>>64)),hand*1000+t),j); if(no.count(k))return false; if(!hope(cap,j,t,hand)){no[k]=1;return false;} int in=c->q[t+1]; struct S{U cap;int keep;}; vector<S> dig,put; const U s=cap<<10|(U)(1023&~(1<<c->h[j]));
    for(int w=0;w<(hand==in?1:2);w++){int kind=w?hand:in,keep=w?in:hand; locks(s,to[kind],[&](U cells,int b){ int high=0; for(U x=cells;x;x>>=10)high++; if(b+high>ROWS)return; (b?put:dig).push_back({drop_full(s|cells<<(10*b))>>10,keep}); });}
    for(int w=0;w<2;w++)for(auto&x:w?put:dig)if(can(x.cap,j+!w,t+1,x.keep))return true; if(seen<=most)no[k]=1; return false; }
  int find(const Case&q,int d,int cap,int from){ c=&q; D=d; U a=0; for(int y=0;y<11;y++)a|=(U)q.r[y]<<(10*y); for(N=from;N<=cap;N++){no.clear(); seen=0; if(can(a,0,0,q.q[0]))return N; if(seen>most)return -1;} return cap+1; } };
int main(int n,char**v){ forms(); if(n>8)load_shapes(v[8]); Legal legal; if(n<8||!legal.load(v[7]))return 1; string mode=v[1]; int cap=atoi(v[2]); long N=atol(v[4]),most=atol(v[5]); int DM=atoi(v[6]); vector<Case> T; FILE*f=fopen(v[3],"r"); char a[200],s[100],h[50],u[100],e[5][200],k[5][9]; int game,lock; auto parse=[](A&r,char*p){r.fill(0); int y=0; while(*p){r[y++]=strtol(p,&p,10); if(*p=='/')p++;}}; while(fscanf(f,"%s %s %s %s %d %d %s %s %s %s %s %s %s %s %s %s",a,s,h,u,&game,&lock,e[0],k[0],e[1],k[1],e[2],k[2],e[3],k[3],e[4],k[4])==16){ Case c; c.game=game; for(int i=0;i<5;i++){parse(c.then[i],e[i]); c.hold[i]=k[i][0]=='-'?-1:strchr(NAME,k[i][0])-NAME;} parse(c.r,a); for(char*p=s;*p;p++)c.q.push_back(strchr(NAME,*p)-NAME); for(int i=0;i<8;i++)c.h.push_back(h[i]-'0'); for(char*p=u;*p;){c.took.push_back(strtol(p,&p,10)); if(*p==',')p++;} T.push_back(c); if((long)T.size()>=N)break; }
  if(mode=="rush"){ // the first DMAX holes as fast as they can go, then six in all; against the player's own first DMAX and against six without that wish
    int D=DM,E=6; vector<array<int,5>> o(T.size()); vector<thread> th; for(int t=0;t<4;t++)th.emplace_back([&,t]{ Plan p; Tall w; w.most=most; for(size_t i=t;i<T.size();i+=4){ auto&c=T[i]; auto&x=o[i]; x.fill(-1); auto fine=[&](int v){return v>cap?-1:v;}; w.rush=0; x[0]=fine(w.find(c,D,cap,least(p,c,D,cap))); x[1]=fine(w.find(c,E,cap,least(p,c,E,cap))); if(x[0]<0||x[1]<0)continue; w.rush=D; w.by=x[0]; x[2]=fine(w.find(c,E,cap,x[1])); w.rush=0; if(c.hold[D-1]<0)continue; x[3]=c.took[D-1];
        Case n; n.r=c.then[D-1]; n.q.push_back(c.hold[D-1]); for(size_t k=1+x[3];k<c.q.size();k++)n.q.push_back(c.q[k]); for(int k=D;k<8;k++)n.h.push_back(c.h[k]); int v=fine(w.find(n,E-D,cap,least(p,n,E-D,cap))); x[4]=v<0?v:v+x[3]; }}); for(auto&x:th)x.join();
    for(size_t i=0;i<T.size();i++){auto&x=o[i]; printf("%d %d %d %d %d %d %d\n",T[i].game,x[0],x[1],x[2],x[3],x[4],T[i].took[E-1]);} return 0; }
  for(int D=mode!="bound"?DM:1;D<=DM;D++){ vector<array<int,4>> o(T.size()); vector<thread> th; for(int t=0;t<4;t++)th.emplace_back([&,t]{Plan p; Truth z; Real w; Tall u; u.most=most; w.g=&legal; w.most=most; w.plain=mode=="plain"; z.most=most; z.aid=mode=="aided"; for(size_t i=t;i<T.size();i+=4){ p.order=false; o[i][0]=least(p,T[i],D,cap); p.order=true; o[i][1]=least(p,T[i],D,cap); o[i][2]=mode=="check"?z.find(T[i],D,cap,D):mode=="aided"?z.find(T[i],D,cap,o[i][1]):mode=="tall"?u.find(T[i],D,cap,o[i][1]):mode=="real"||mode=="plain"?w.find(T[i],D,cap,mode=="plain"?D:o[i][1]):0; o[i][3]=T[i].took[D-1]; }}); for(auto&x:th)x.join();
    double g=0,b=0,w=0,z=0; long lost=0,m=0,eq=0,over=0,un=0,far=0,eg=0,m2=0; for(auto&x:o){ g+=x[0]-D; b+=x[1]-D; w+=x[3]-D; m++; if(mode=="real"&&x[2]<=cap&&x[2]>x[3])lost++; if(mode!="bound"){ if(x[2]<0)un++; else if(x[2]>cap)far++; else{m2++; z+=x[2]-D; eq+=x[1]==x[2]; eg+=x[0]==x[2]; if(x[1]>x[2]){over++; } } } }
    printf("%d holes, %ld boards: preparations by shape alone %.3f, with the order of pieces %.3f, really taken %.3f",D,m,g/m,b/m,w/m); if(mode!="bound")printf(" | %s: %ld solved, %ld given up, %ld beyond; mean %.3f; the bound is exact on %.1f%%, above on %ld, shape alone exact on %.1f%%",mode=="real"||mode=="plain"||mode=="tall"?"real moves":"freer game with the order",m2,un,far,z/m2,100.*eq/m2,over,100.*eg/m2); if(lost)printf(" | %ld times the player was faster than that",lost); if(getenv("EACH"))for(size_t i=0;i<o.size();i++){auto&x=o[i]; fprintf(stderr,"%d %d %d %d %d %d\n",D,T[i].game,x[0],x[1],x[2],x[3]);} puts(""); fflush(stdout); } }
