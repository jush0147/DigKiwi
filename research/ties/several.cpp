// several.cpp D CAP BOARDS N MOST AID     Preparations (locks that do not dig) needed to dig the next D (1 to 8) holes: lower bounds against the truth in a freer game.
// Freer game: any kinds, any order, anywhere, no support, no way in; rows go as they fill. A dig puts exactly one cell, the lowest of the piece, in the top garbage hole, the rest in the lowest ordinary rows. Every real
// route is one of these, so a bound above this truth is wrong. BOARDS: rows from the bottom a/b/c (filled = 1), then the holes from the top; the first N boards that show D holes, more than CAP preparations not looked for.
// A search is given up after MOST states. AID 0: the truth is found with nothing but the area bound of #55 to cut it short, so it checks the rest. AID 2: with the last bound, for more holes than AID 0 can reach.
// Prints for each bound how often it is exact, its mean, and how often it is above the truth.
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
#include <chrono>
#include <functional>
using namespace std; const int FULL=1023, MR=12; int pc(int x){return __builtin_popcount(x);}
struct Form{int h; array<int,4> r;}; vector<Form> F; vector<Form> G[10]; // G[c]: digs in column c, what is above the hole
void forms(){ set<vector<pair<int,int>>> cur={{{0,0}}};
  for(int n=1;n<4;n++){ set<vector<pair<int,int>>> nx; for(auto&s:cur) for(auto[y,x]:s) for(auto[dy,dx]:{pair{0,1},{1,0},{0,-1},{-1,0}}){ pair<int,int> c{y+dy,x+dx}; if(find(s.begin(),s.end(),c)!=s.end())continue; auto t=s;t.push_back(c); int my=99,mx=99; for(auto&q:t)my=min(my,q.first),mx=min(mx,q.second); for(auto&q:t)q.first-=my,q.second-=mx; sort(t.begin(),t.end()); nx.insert(t);} cur=nx; }
  for(auto&s:cur){ int w=0,h=0; for(auto[y,x]:s)w=max(w,x),h=max(h,y); for(int o=0;o+w<10;o++){Form f{h+1,{0,0,0,0}}; for(auto[y,x]:s)f.r[y]|=1<<(x+o); F.push_back(f); if(pc(f.r[0])==1){ int c=__builtin_ctz(f.r[0]); G[c].push_back({h,{f.r[1],f.r[2],f.r[3],0}}); } } } }
typedef vector<int> Rows; struct Case{Rows r; vector<int> h; vector<int> z;}; // z[j]: rows below it have to be gone before dig j
vector<int> lift(const Rows&r,const vector<int>&h){ int last[10]; fill(last,last+10,-1); int cur=0; vector<int> z; for(int c:h){int y=max(cur,last[c]+1); while(y<(int)r.size()&&(r[y]>>c&1))y++; z.push_back(y); cur=y; last[c]=y;} return z; }
int row(const Rows&r,int y){return y<(int)r.size()?r[y]:0;}
// Which rows have to be gone before dig j. Lift: all rows below z[j]. And: the piece needs two more cells beside (z[j], h[j]). If the empty run there is one or two wide it has to go on upwards from it, so every row above
// z[j] up to the first one with a cell of that run open has to be gone too. A higher floor only asks for more.
vector<vector<char>> must(const Case&c,bool reach){ int n=c.h.size(); vector<vector<char>> U(n,vector<char>(MR+20)); for(int j=0;j<n;j++){ if(j)U[j]=U[j-1]; for(int y=0;y<c.z[j];y++)U[j][y]=1; if(!reach)continue;
    int m=FULL&~row(c.r,c.z[j]),q=1<<c.h[j]; for(int k=0;k<10;k++)q|=(q<<1|q>>1)&m; if(pc(q)<3)for(int y=c.z[j]+1;(row(c.r,y)&q)==q;y++)U[j][y]=1; } return U; }
int area(const Case&c,bool reach){ auto U=must(c,reach); int p=0; for(int j=0;j<(int)c.h.size();j++){int n=0; for(int y=0;y<MR+20;y++)if(U[j][y])n+=10-pc(row(c.r,y)); p=max(p,(max(0,n-3*j)+3)/4);} return p; }
// Groups of empty runs, of all rows up to the highest that has to be gone, tied when two rows share a column. A piece, also one that digs, has its cells in one group, at most one run of a row; only the cells of rows that
// have to be gone count. Dig j reaches a group only through an empty (y, h[j]), y >= z[j], with three cells.
int tied(const Case&c,bool reach){ auto U=must(c,reach); int best=0; for(int i=0;i<(int)c.h.size();i++){ int Z=0; for(int y=0;y<MR+20;y++)if(U[i][y])Z=y+1; if(!Z)continue; vector<int> R,Y; for(int y=0;y<Z;y++){int m=FULL&~row(c.r,y); for(int x=0;x<10;){if(!(m>>x&1)){x++;continue;} int q=0; while(x<10&&(m>>x&1))q|=1<<x++; R.push_back(q);Y.push_back(y);}}
    int n=R.size(); vector<int> id(n); for(int a=0;a<n;a++)id[a]=a; for(bool go=true;go;){go=false; for(int a=0;a<n;a++)for(int b=0;b<n;b++)if(Y[a]!=Y[b]&&(R[a]&R[b])&&id[b]>id[a])id[b]=id[a],go=true;}
    vector<int> name; for(int a=0;a<n;a++)if(id[a]==a)name.push_back(a); int g=name.size(); vector<int> cells(g),most(g); vector<vector<int>> can(g,vector<int>(i)); for(int k=0;k<g;k++){map<int,int> per; for(int a=0;a<n;a++)if(id[a]==name[k]){if(U[i][Y[a]])cells[k]+=pc(R[a]),most[k]=max(most[k],++per[Y[a]]); for(int j=0;j<i;j++)if(Y[a]>=c.z[j]&&(R[a]>>c.h[j]&1))can[k][j]=1;}}
    auto need=[&](int k,int d){return max((max(0,cells[k]-3*d)+3)/4,max(0,most[k]-d));};
    vector<int> d(g); int least=99; function<void(int)> go=[&](int j){ if(j==i){int s=0; for(int k=0;k<g;k++)s+=need(k,d[k]); least=min(least,s); return;} bool any=false; for(int k=0;k<g;k++)if(can[k][j]&&need(k,d[k])>0){any=true; d[k]++; go(j+1); d[k]--;} if(!any)go(j+1); }; go(0); best=max(best,least); } return best; }
// The digs laid exactly, the preparations by the formula. A plan: for each dig the row it stands on, its shape, and the rows its other cells lie in; every row skipped is gone by then and stays gone. For the rows gone before
// dig j, less what the earlier digs left in them, the groups give the preparations. A plan costs the most of these over its digs; the bound is the cheapest plan.
struct Plan{ const Case*c; int D,p; long seen; unordered_map<uint64_t,int> no; typedef array<int,16> A; static const int H=16;
  static int groups(const A&r,uint32_t gone){ if(!gone)return 0; int Z=32-__builtin_clz(gone); int R[80],Y[80],id[80],n=0,from[17]; for(int y=0;y<Z;y++){from[y]=n; int m=FULL&~r[y]; while(m){int q=m&-m,e=(m+q)&~m; R[n]=e-q; Y[n]=y; id[n]=n; n++; m&=~(e-1);} } from[Z]=n;
    auto root=[&](int a){while(id[a]!=a)a=id[a]=id[id[a]]; return a;}; for(int a=0;a<n;a++)for(int b=from[Y[a]+1];b<n;b++)if(R[a]&R[b]){int x=root(a),y=root(b); if(x!=y)id[max(x,y)]=min(x,y);}
    int s=0; for(int g=0;g<n;g++)if(id[g]==g){int k=0,most=0,per=0,at=-1; for(int a=g;a<n;a++)if((gone>>Y[a]&1)&&root(a)==g){k+=pc(R[a]); if(Y[a]!=at)per=0,at=Y[a]; most=max(most,++per);} s+=max((k+3)/4,most);} return s; }
  bool go(const A&r,uint32_t gone,int j){ if(j==D)return true; seen++; uint64_t key=j*31+gone*64ull; for(int y=0;y<H;y++)if(r[y])key=mix2(key,r[y]*32+y); auto it=no.find(key); if(it!=no.end())return false; int x=c->h[j]; uint32_t g0=gone;
    for(int y=0;y<H-3;y++){ if(g0>>y&1)continue; if(groups(r,g0)>p)break;
      if(!(r[y]>>x&1))for(auto&f:G[x]){ if(r[y]&f.r[0])continue; if(up(r,g0,j,f,1,y))return true; }
      g0|=1u<<y; }
    no[key]=1; return false; }
  bool up(const A&r,uint32_t gone,int j,const Form&f,int layer,int y){ A t=r; t[y]|=f.r[layer-1]; if(layer==f.h){ return groups(t,gone)<=p&&go(t,gone,j+1); }
    uint32_t g=gone; for(int z=y+1;z<H-2;z++){ if(g>>z&1)continue; if(!(r[z]&f.r[layer])&&up(t,g,j,f,layer+1,z))return true; g|=1u<<z; if(groups(r,g)>p)break; } return false; }
  static uint64_t mix2(uint64_t h,uint64_t v){h^=v+0x9e3779b97f4a7c15ull+(h<<6)+(h>>2); return h*0xff51afd7ed558ccdull;}
  bool within(const Case&q,int most){ if((int)q.r.size()>H-6)return true; c=&q; D=q.h.size(); A r{}; for(int y=0;y<(int)q.r.size();y++)r[y]=q.r[y]; p=most; no.clear(); return go(r,0,0); }
  int least(const Case&q,int cap){ c=&q; D=q.h.size(); A r{}; for(int y=0;y<(int)q.r.size();y++)r[y]=q.r[y]; seen=0; for(p=0;p<=cap;p++){no.clear(); if(go(r,0,0))return p;} return cap+1; } };
struct Solver{ const Case*c; unordered_map<uint64_t,int> no; long seen,most=0; int D; int aid=0; Plan plan;
  static uint64_t mix(uint64_t h,uint64_t v){h^=v+0x9e3779b97f4a7c15ull+(h<<6)+(h>>2); return h*0xff51afd7ed558ccdull;}
  // The freer game itself, whole board, nothing ignored. A state is a new board with fewer holes, so the bound by area holds for it afresh.
  bool can(const Rows&r,int j,int p){ if(j==D)return true; if(++seen>most)return false; Case q{r,vector<int>(c->h.begin()+j,c->h.end()),{}}; q.z=lift(q.r,q.h); if(aid?!plan.within(q,p):area(q,true)>p)return false;
    uint64_t k=j*77+5; for(int m:r)k=mix(k,m); auto it=no.find(k); if(it!=no.end()&&it->second>=p)return false; int x=c->h[j];
    auto put=[&](int i,const Form&f){ Rows t; bool ok=true; for(int a=0;a<f.h;a++)if(row(r,i+a)&f.r[a])return Rows{-1}; int n=max((int)r.size(),i+f.h); for(int y=0;y<n;y++){int m=row(r,y)|(y>=i&&y-i<f.h?f.r[y-i]:0); if(m!=FULL)t.push_back(m);} while(t.size()&&!t.back())t.pop_back(); return t; };
    for(auto&g:G[x]){auto t=put(0,g); if(t.size()&&t[0]<0)continue; if(can(t,j+1,p))return true;}
    if(p)for(int i=0;i<=(int)r.size();i++)for(auto&f:F){auto t=put(i,f); if(t.size()&&t[0]<0)continue; if(can(t,j,p-1))return true;}
    int&v=no[k]; v=max(v,p); return false; }
  int truth(const Case&q,int cap){ c=&q; D=q.h.size(); for(int p=0;p<=cap;p++){ no.clear(); seen=0; if(can(q.r,0,p))return p; if(seen>most)return -1; } return cap+1; }
  // The bank of #352, sources free: a preparation is four cells and four odd slices to spend anywhere; digs are laid exactly.
  bool pay(vector<int> r,int j,int A,int V){ if(j==D)return true; int x=c->h[j]; int n=r.size(); for(int s=0;s<(1<<min(n,8));s++){ int a=A,v=V; vector<int> t; for(int i=0;i<n;i++)if(i<8&&(s>>i&1)){a-=10-pc(r[i]); int m=FULL&~r[i]; while(m){int q=m&-m,e=(m+q)&~m; v-=__builtin_ctz(e)-__builtin_ctz(q)&1; m&=~(e-1);} }else t.push_back(r[i]); if(a<0||v<0)continue; while(t.size()<4)t.push_back(0); if(t[0]>>x&1)continue;
      for(auto&g:G[x]){ bool ok=true; for(int i=0;i<g.h;i++)if(t[i]&g.r[i]){ok=false;break;} if(!ok)continue; auto u=t; for(int i=0;i<g.h;i++)u[i]|=g.r[i]; if(pay(u,j+1,a,v))return true; } } return false; }
  int banked(const Case&q,int cap){ c=&q; D=q.h.size(); for(int p=0;p<=cap;p++)if(pay(q.r,0,4*p,4*p))return p; return cap+1; } };
int main(int n,char**v){ if(n<7)return 1; forms(); int D=atoi(v[1]),cap=atoi(v[2]); long N=atol(v[4]); vector<Case> T; FILE*f=fopen(v[3],"r"); char a[200],b[50]; while(fscanf(f,"%s %s",a,b)==2){ if((int)strlen(b)<D)continue; Case c; for(char*p=a;*p;){c.r.push_back(strtol(p,&p,10)); if(*p=='/')p++;} while(c.r.size()&&!c.r.back())c.r.pop_back(); for(int i=0;i<D;i++)c.h.push_back(b[i]-'0'); c.z=lift(c.r,c.h); T.push_back(c); if((long)T.size()>=N)break; }
  vector<array<int,7>> o(T.size()); vector<thread> th; for(int t=0;t<4;t++)th.emplace_back([&,t]{Plan P; Solver S; S.aid=atoi(v[6]); S.most=atol(v[5]); for(size_t i=t;i<T.size();i+=4){auto&c=T[i]; int bk=S.banked(c,cap); o[i]={area(c,false),area(c,true),bk,tied(c,false),tied(c,true),S.truth(c,cap),P.least(c,cap)};}}); for(auto&x:th)x.join();
  const char*name[]={"area (#55)","area, reach","bank (#352)","tied","tied, reach (formula)","","digs laid, tied"}; long done=0,un=0,far=0; long wrong[7]={},eq[7]={},sum[7]={}; map<int,long> hist; for(size_t i=0;i<T.size();i++){auto&x=o[i]; if(x[5]<0){un++;continue;} if(x[5]>cap){far++;} else {done++; hist[x[5]]++; for(int k=0;k<7;k++)sum[k]+=x[k]; for(int k=0;k<7;k++)if(k!=5)eq[k]+=x[k]==x[5];} for(int k=0;k<7;k++)if(k!=5)if(x[k]>x[5]&&(x[5]<=cap)){ if(wrong[k]++<2){printf("ABOVE THE TRUTH by %s: %d against %d:",name[k],x[k],x[5]); for(int r:T[i].r)printf(" %d",r); printf(" holes"); for(int h:T[i].h)printf(" %d",h); puts("");} }}
  printf("%d holes: %zu boards, %ld solved, %ld need more than %d, %ld given up. truth mean %.3f\n",D,T.size(),done,far,cap,un,1.*sum[5]/done); for(int k=0;k<7;k++)if(k!=5)printf("   %-22s exact %.1f%%, mean %.3f, above %ld\n",name[k],100.*eq[k]/done,1.*sum[k]/done,wrong[k]); }
