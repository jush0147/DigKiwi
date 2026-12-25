// Independent brute force. Own board, own SRS tables, own BFS. MODE full: may stop soft drop at any row.
// args: D maxstates mode(0 floor-only,1 any height) cap ; stdin: id pieces holes T  -> prints 1/0/-1 for "possible in T"
#include <bits/stdc++.h>
using namespace std; typedef unsigned __int128 K; typedef array<uint16_t,24> B;
struct C{int x,y;}; 
C shp[7][4][4]; int W_[7]={4,3,3,2,3,3,3};
const char*N="IJLOSTZ";
void init(){ int s0[7][8]={{0,2,1,2,2,2,3,2},{0,2,0,1,1,1,2,1},{2,2,0,1,1,1,2,1},{0,0,1,0,0,1,1,1},{1,2,2,2,0,1,1,1},{1,2,0,1,1,1,2,1},{0,2,1,2,1,1,2,1}};
 for(int p=0;p<7;p++)for(int i=0;i<4;i++){int x=s0[p][2*i],y=s0[p][2*i+1];for(int r=0;r<4;r++){shp[p][r][i]={x,y};int nx=y,ny=W_[p]-1-x;x=nx;y=ny;}}}
// standard SRS offset (x,y up): state offsets, kick = off[from]-off[to]
int offJ[4][5][2]={{{0,0},{0,0},{0,0},{0,0},{0,0}},{{0,0},{1,0},{1,-1},{0,2},{1,2}},{{0,0},{0,0},{0,0},{0,0},{0,0}},{{0,0},{-1,0},{-1,-1},{0,2},{-1,2}}};
// I: wiki table 0R,R2,2L,L0 (cw); ccw = negative of reverse
int Icw[4][5][2]={{{0,0},{-2,0},{1,0},{-2,-1},{1,2}},{{0,0},{-1,0},{2,0},{-1,2},{2,-1}},{{0,0},{2,0},{-1,0},{2,1},{-1,-2}},{{0,0},{1,0},{-2,0},{1,-2},{-2,1}}};
int mode;
bool ok(const B&b,int p,int r,int x,int y){for(auto&c:shp[p][r]){int X=x+c.x,Y=y+c.y;if(X<0||X>9||Y<0)return false;if(Y<24&&(b[Y]>>X&1))return false;}return true;}
template<class F>void moves(const B&b,int p,F f){
 static thread_local int seen[4][16][32],stamp=0;stamp++;vector<array<int,3>>q;set<array<int,4>>out;
 auto push=[&](int r,int x,int y){int&s=seen[r][x+4][y+4];if(s!=stamp){s=stamp;q.push_back({r,x,y});}};
 push(0,p==3?4:3,20);
 for(size_t i=0;i<q.size();i++){auto[r,x,y]=q[i];
  int f0=y;while(ok(b,p,r,x,f0-1))f0--;
  if(f0==y){array<int,4>c;for(int j=0;j<4;j++)c[j]=(y+shp[p][r][j].y)*10+x+shp[p][r][j].x;sort(c.begin(),c.end());if(out.insert(c).second)f(c);}
  else push(r,x,mode?y-1:f0);
  for(int d:{-1,1})if(ok(b,p,r,x+d,y))push(r,x+d,y);
  if(p==3)continue;
  for(int d:{1,3}){int r1=(r+d)%4;for(int k=0;k<5;k++){int kx,ky;
    if(p==0){if(d==1)kx=Icw[r][k][0],ky=Icw[r][k][1];else kx=-Icw[r1][k][0],ky=-Icw[r1][k][1];}
    else kx=offJ[r][k][0]-offJ[r1][k][0],ky=offJ[r][k][1]-offJ[r1][k][1];
    if(ok(b,p,r1,x+kx,y+ky)&&y+ky<26){push(r1,x+kx,y+ky);break;}}}
  {int r1=(r+2)%4;int kx[4]={0,1,0,-1},ky[4]={1,0,-1,0};if(ok(b,p,r1,x,y))push(r1,x,y);else if(ok(b,p,r1,x+kx[r],y+ky[r])&&y+ky[r]<26)push(r1,x+kx[r],y+ky[r]);}
 }}
int main(int c,char**v){init();int D=atoi(v[1]);size_t lim=atoll(v[2]);mode=atoi(v[3]);int cap=atoi(v[4]);string id,ps,hs;int T;double budget=atof(v[5]);clock_t c0=clock();
 while(cin>>id>>ps>>hs>>T){ if((clock()-c0)/(double)CLOCKS_PER_SEC>budget)break;
  auto P=[&](int i){return int(strchr(N,ps[i])-N);};
  // most digs possible from lock t with hold h: O never digs
  vector<array<int,7>>md(T+2);md[T].fill(0);for(int t=T-1;t>=0;t--)for(int h=0;h<7;h++)md[t][h]=max((h!=3)+md[t+1][P(t+1)],(P(t+1)!=3)+md[t+1][h]);
  vector<K>lay{K(P(0))<<120},nx;int res=0;size_t mx=0;
  for(int t=0;t<T&&!res;t++){nx.clear();size_t cut=1<<21;
   for(K k:lay){int d=int(k>>123),h=int(k>>120)&7;B b{};b[0]=1023&~(1<<(hs[d]-'0'));for(int i=0;i<12;i++)b[i+1]=uint16_t(k>>(10*i))&1023;
    for(int s=0;s<2;s++){int p=s?P(t+1):h,hh=s?h:P(t+1);if(s&&p==hh)break;
     if(d+(p!=3)+md[t+1][hh]<D)continue;
     moves(b,p,[&](const array<int,4>&q){if(res==1||q[3]/10>cap)return;B a=b;for(int z:q)a[z/10]|=1<<z%10;
      bool dig=a[0]==1023;int e=d+dig;if(e==D){res=1;return;}if(e+md[t+1][hh]<D)return;
      K n=0;int j=0;for(int i=1;i<24;i++)if(a[i]!=1023&&a[i]){n|=K(a[i])<<(10*j++);}else if(a[i]==0)break;
      nx.push_back(n|K(hh)<<120|K(e)<<123);});}
    if(res==1)break;
    if(nx.size()>cut){sort(nx.begin(),nx.end());nx.erase(unique(nx.begin(),nx.end()),nx.end());cut=max(cut,2*nx.size());if(nx.size()>lim){res=-1;break;}}}
   if(res)break;sort(nx.begin(),nx.end());nx.erase(unique(nx.begin(),nx.end()),nx.end());mx=max(mx,nx.size());swap(lay,nx);if(lay.empty())break;}
  printf("%s,%d,%d,%d,%zu,%.1f\n",id.c_str(),D,T,res,mx,(clock()-c0)/(double)CLOCKS_PER_SEC);fflush(stdout);}}
