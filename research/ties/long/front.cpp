// front.cpp MODE SHAPES HOLES FILE MOST [TOP]     The first HOLES holes from the start of a game, true pieces and holes known (not a live result). FILE: "id pieces holes found", with the locks of a play already found.
//   fewest   real moves, eleven rows: asks for one lock less until that is impossible. Prints id,holes,found,bound by shape,bound with the order,fewest (0: MOST states were not enough),best,states,seconds
//   rise     the same minimum from the bound upwards; the number found is not used
//   bounds   by shape, with the order as one group, with the order and the ties          throw, keep   the game without support or way in, up to row TOP; pieces may be thrown away, or not
#define main order_main
#include "../order.cpp"
#undef main
#include "moves.hpp"
#include <atomic>
#include <chrono>
#include <mutex>
// The exact search of order.cpp with eleven rows above the garbage.
struct Tall{ Plan p; const Case*c; int D,N; long seen,most; unordered_map<uint64_t,char> no; static constexpr const char*T="IJLOSTZ"; int to[7]; bool guided=false; // guided: the moves that leave the least to fill above the next holes are tried first (the answer is the same, a play is found sooner)
  int fill_up(U cap,int j){ A r=rows(cap); int last[10],cur=0,s=0; fill(last,last+10,-1); for(int i=j;i<D&&i<j+4;i++){int x=c->h[i],y=max(cur,last[x]+1); while(y<H&&(r[y]>>x&1))y++; cur=y; last[x]=y; int n=0; for(int z=0;z<min(y,H);z++)n+=10-pc(r[z]); s+=n;} for(int z=0;z<11;z++)s+=pc(r[z])*z/4; return s; } Tall(){for(int k=0;k<7;k++)to[k]=strchr(T,NAME[k])-T;}
  static A rows(U a){ A r; r.fill(0); for(int y=0;y<11;y++)r[y]=int(a>>(10*y)&1023); return r; }
  bool hope(U cap,int j,int t,int hand){ if(N-t<D-j)return false; if(j==D)return true; A r=rows(cap); int last[10],cur=0; fill(last,last+10,-1); for(int i=j;i<D;i++){int x=c->h[i],y=max(cur,last[x]+1); while(y<H&&(r[y]>>x&1))y++; cur=y; last[x]=y; int n=0; for(int z=0;z<min(y,H);z++)n+=10-pc(r[z]); if(n>4*(N-t-(D-j))+3*(i-j))return false;}
    int s[64],n=1; s[0]=hand; for(int i=t+1;i<(int)c->q.size();i++)s[n++]=c->q[i]; return p.within(r,s,n,c->h.data()+j,D-j,N-t); }
  bool can(U cap,int j,int t,int hand){ if(j==D)return true; if(++seen>most)return false; uint64_t k=mix(mix(mix(uint64_t(cap),uint64_t(cap>>64)),hand*1000+t),j); if(no.count(k))return false; if(!hope(cap,j,t,hand)){no[k]=1;return false;} int in=c->q[t+1]; struct S{U cap;int keep;}; vector<S> dig,put; const U s=cap<<10|(U)(1023&~(1<<c->h[j]));
    for(int w=0;w<(hand==in?1:2);w++){int kind=w?hand:in,keep=w?in:hand; locks(s,to[kind],[&](U cells,int b){ int high=0; for(U x=cells;x;x>>=10)high++; if(b+high>ROWS)return; (b?put:dig).push_back({drop_full(s|cells<<(10*b))>>10,keep}); });}
    if(guided)for(int w=0;w<2;w++){auto&l=w?put:dig; vector<pair<int,int>> o; for(size_t i=0;i<l.size();i++)o.push_back({fill_up(l[i].cap,j+!w),int(i)}); sort(o.begin(),o.end()); vector<S> z; for(auto&x:o)z.push_back(l[x.second]); l.swap(z);}
    for(int w=0;w<2;w++)for(auto&x:w?put:dig)if(can(x.cap,j+!w,t+1,x.keep))return true; if(seen<=most)no[k]=1; return false; }
  int find(const Case&q,int d,int cap,int from){ c=&q; D=d; U a=0; for(int y=0;y<11;y++)a|=(U)q.r[y]<<(10*y); for(N=from;N<=cap;N++){no.clear(); seen=0; if(can(a,0,0,q.q[0]))return N; if(seen>most)return -1;} return cap+1; } };
#ifndef PARTS // strict/strict.cpp takes the parts above
int main(int n,char**v){ if(n<6)return 1; forms(); load_shapes(v[2]); string mode=v[1]; int D=atoi(v[3]); long most=atol(v[5]); if(n>6)TOP=atoi(v[6]); KEEP=mode=="keep"; struct Q{char id[20]; int found; Case c;}; vector<Q> T; FILE*f=fopen(v[4],"r"); char a[20],s[200],h[200]; int found; while(fscanf(f,"%19s%199s%199s%d",a,s,h,&found)==4){ Q q; strcpy(q.id,a); q.found=found; q.c.r.fill(0); for(int i=0;s[i]&&i<44;i++)q.c.q.push_back(strchr(NAME,s[i])-NAME); for(int i=0;i<D;i++)q.c.h.push_back(h[i]-'0'); T.push_back(q); }
  auto all=[&](auto job){ atomic<size_t> at{0}; vector<thread> th; for(int t=0;t<4;t++)th.emplace_back([&]{ for(size_t i;(i=at++)<T.size();)job(T[i],i); }); for(auto&x:th)x.join(); }; mutex m;
  if(mode=="bounds"){ vector<array<int,3>> o(T.size()); for(int k=0;k<3;k++){ ALONE=k==1; all([&](Q&q,size_t i){Plan p; p.order=k>0; o[i][k]=least(p,q.c,D,60);}); } double z[3]={}; int more=0; for(auto&x:o){for(int k=0;k<3;k++)z[k]+=x[k]; more+=x[2]>x[1];} printf("%d holes, %zu games: shape %.2f, order as one group %.2f, order and ties %.2f, higher on %d\n",D,T.size(),z[0]/T.size(),z[1]/T.size(),z[2]/T.size(),more); return 0; }
  all([&](Q&q,size_t){ auto t0=chrono::steady_clock::now(); Plan p; p.order=false; int b0=least(p,q.c,D,60); p.order=true; int b=least(p,q.c,D,60),best=q.found,r=0; long states=0; auto show=[&]{ double sec=chrono::duration<double>(chrono::steady_clock::now()-t0).count(); lock_guard<mutex> l(m); printf("%s,%d,%d,%d,%d,%d,%d,%ld,%.2f\n",q.id,D,q.found,b0,b,r,best,states,sec); fflush(stdout); };
    if(mode=="rise"){ Tall w; w.most=most; w.c=&q.c; w.D=D; for(w.N=b;;w.N++){ w.no.clear(); w.seen=0; bool ok=w.can(0,0,0,q.c.q[0]); states+=w.seen; if(ok){r=best=w.N;break;} if(w.seen>most)break; } }
    else if(mode=="fewest"){ Tall w; w.most=most; w.c=&q.c; w.D=D; for(bool sure=false;!sure;){ if(best<=b){r=best;break;} w.N=best-1; w.no.clear(); w.seen=0; bool ok=w.can(0,0,0,q.c.q[0]); states+=w.seen; if(ok)best--; else if(w.seen>most)break; else {sure=true; r=best;} } }
    else { Truth w; w.aid=1; w.most=most; w.c=&q.c; w.D=D; for(w.N=b;;w.N++){ w.no.clear(); w.seen=0; bool ok=w.can(vector<int>{},0,0,q.c.q[0]); states+=w.seen; if(ok){r=best=w.N;break;} if(w.seen>most)break; } } show(); }); }
#endif
