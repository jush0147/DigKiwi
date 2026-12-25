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
int main(){init();string l;while(getline(cin,l)){stringstream ss(l);string id,ps,hs;int T,w;ss>>id>>ps>>hs>>T>>w;if(w!=1){cout<<id<<" no witness "<<w<<"\n";continue;}
 int h=strchr(N,ps[0])-N,d=0,top=0,n=0;B a{};bool good=true;string m;a[0]=1023&~(1<<(hs[0]-'0'));int holesN=0;
 while(ss>>m){int p=strchr(N,m[0])-N;array<int,4>c;sscanf(m.c_str()+2,"%d,%d,%d,%d",&c[0],&c[1],&c[2],&c[3]);int cur=strchr(N,ps[n+1])-N;
  if(p==h)h=cur;else if(p!=cur)good=false;
  bool f[2]={0,0};for(mode=0;mode<2;mode++)moves(a,p,[&](const array<int,4>&q){f[mode]|=q==c;});if(!f[0]||!f[1])good=false;
  for(int z:c){a[z/10]|=1<<z%10;top=max(top,z/10);}n++;bool dig=a[0]==1023;d+=dig;B b{};int j=1;for(int i=1;i<24;i++)if(a[i]!=1023)b[j++]=a[i];if(dig){for(int i=0;i<23;i++)b[i]=b[i+1];}
  a=b;if(dig){for(int i=22;i>=0;i--)a[i+1]=b[i+1-0];B q{};q[0]=0;for(int i=0;i<23;i++)q[i+1]=b[i];a=q;}
  a[0]=1023&~(1<<(hs[d]-'0'));}
 printf("%s pieces %d (claimed %d) holes dug %d legal %d highest row used %d\n",id.c_str(),n,T,d,good,top);}}
