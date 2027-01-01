// last_rows RULES STEP GOAL     An independent check of #432: how many of the 210 orders of the next three pieces finish within 8 and within 9 locks, by first lock?
// Written from scratch: pieces and kicks come from support/guideline.json (RULES), the 180 degree kicks from ruleset.rs. STEP=1: soft drop goes one cell at a time, STEP=0: it goes
// to the floor. A player sees Hold, Current and five pieces; the three after them show up one by one, after the first, second and third lock.
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <cstring>
#include <vector>
#include <array>
#include <unordered_map>
#include <map>
#include <string>
#include <algorithm>
using namespace std; typedef array<uint16_t,16> Board; const char*NAME="IOTSZJL"; int STEP;
struct Piece{ int w; vector<array<int,2>> cells[4]; vector<array<int,2>> kick[8]; } P[7];
bool fits(const Board&b,int p,int r,int x,int y){ for(auto&c:P[p].cells[r]){ int X=x+c[0],Y=y+c[1]; if(X<0||X>9||Y<0)return false; if(Y<16&&(b[Y]>>X&1))return false; } return true; }
struct Key{ Board b; int k; bool operator==(const Key&o)const{return k==o.k&&b==o.b;} };
struct Hash{ size_t operator()(const Key&x)const{ uint64_t h=x.k*0x9e3779b97f4a7c15ull; for(int i=0;i<16;i+=4){ uint64_t v; memcpy(&v,&x.b[i],8); h=(h^v)*0xff51afd7ed558ccdull; h^=h>>32; } return h; } };
struct After{ Board b; int dug; array<int,4> at; };                        // `dug`: garbage rows cleared; at: piece, turn, leftmost column, lowest row
unordered_map<Key,vector<After>,Hash> known;
const vector<After>& locks(const Board&b,int garbage,int p){ Key k{b,garbage*8+p}; auto it=known.find(k); if(it!=known.end())return it->second; vector<After> out; int top=0; for(int y=0;y<16;y++)if(b[y])top=y+1;
  const int H=top+5; vector<char> seen(4*16*(H+6)); auto id=[&](int r,int x,int y){return (r*16+x+3)*(H+6)+y+3;}; vector<array<int,3>> q; auto push=[&](int r,int x,int y){ if(y>H||!fits(b,p,r,x,y))return; char&s=seen[id(r,x,y)]; if(!s){s=1;q.push_back({r,x,y});} };
  push(0,3,top+1); map<vector<int>,int> done;
  for(size_t i=0;i<q.size();i++){ auto [r,x,y]=q[i]; push(r,x-1,y); push(r,x+1,y); int f=y; while(fits(b,p,r,x,f-1))f--; push(r,x,STEP&&f<y?y-1:f);
    for(int d:{1,3,2}){ int n=(r+d)%4; static const int half[4][2]={{0,1},{1,0},{0,-1},{-1,0}}; if(d==2){ if(fits(b,p,n,x,y))push(n,x,y); else if(p!=1&&fits(b,p,n,x+half[r][0],y+half[r][1]))push(n,x+half[r][0],y+half[r][1]); continue; }
      for(auto&c:P[p].kick[d==1?n:4+n])if(fits(b,p,n,x+c[0],y+c[1])){push(n,x+c[0],y+c[1]);break;} }
    vector<int> cells; int lx=99,ly=99; for(auto&c:P[p].cells[r]){cells.push_back((f+c[1])*10+x+c[0]);lx=min(lx,x+c[0]);ly=min(ly,f+c[1]);} sort(cells.begin(),cells.end()); if(cells.back()>=160||!done.emplace(cells,1).second)continue;
    Board z=b; for(int c:cells)z[c/10]|=1<<c%10; Board o{}; int j=0,dug=0; for(int yy=0;yy<16;yy++)if(z[yy]==1023)dug+=yy<garbage; else o[j++]=z[yy]; out.push_back({o,dug,{p,r,lx,ly-garbage}}); }
  return known.emplace(k,move(out)).first->second; }
int GOAL,seq[9]; long nodes=0; unordered_map<Key,char,Hash> memo;
// Locks that dig nothing and have to come first. While the cell above the next hole is filled, no piece gets a cell into the hole, for the cells beside it are garbage. So every
// ordinary row in the unbroken run above it that covers the hole has to be filled up before, four cells a lock.
int must(const Board&b,int g){ if(!g)return 0; const int hole=1023&~b[g-1]; int open=0; for(int y=g;y<16&&(b[y]&hole);y++)open+=10-__builtin_popcount(b[y]); return (open+3)/4; }
template<class F> void each(const Board&b,int g,int hold,int t,F f){ for(int s=0;s<2;s++){ int p=s?hold:seq[t],keep=s?seq[t]:hold; if(s&&hold==seq[t])break; for(auto&a:locks(b,g,p))if(g-a.dug+must(a.b,g-a.dug)<=GOAL-t-1)f(a,keep); } }
bool can(const Board&b,int g,int hold,int t){ if(!g)return true; if(g>GOAL-t)return false; Key k{b,(((((g*8+hold)*10+t)*8+seq[6])*8+seq[7])*8+seq[8])}; auto it=memo.find(k); if(it!=memo.end())return it->second; nodes++; if(memo.size()>40000000)memo.clear(); bool ok=false; each(b,g,hold,t,[&](const After&a,int keep){ if(!ok&&can(a.b,g-a.dug,keep,t+1))ok=true; }); return memo[k]=ok; }
unordered_map<Key,int,Hash> sums;                                            // the best number of orders that finish, before the third and the second unseen piece show up
int best(const Board&b,int g,int hold,int t,int bag){ if(t==3)return can(b,g,hold,3); Key k{b,(((g*8+hold)*10+t)*8+seq[6])*8+(t>1?seq[7]:7)}; auto it=sums.find(k); if(it!=sums.end())return it->second; int top=0;
  const int all=t==1?30:5; each(b,g,hold,t,[&](const After&a,int keep){ if(top==all)return; int sum=0; for(int p=0;p<7;p++)if(bag>>p&1){ seq[6+t]=p; sum+=best(a.b,g-a.dug,keep,t+1,bag&~(1<<p)); } top=max(top,sum); }); return sums[k]=top; }
int main(int n,char**v){ FILE*f=fopen(v[1],"r"); STEP=atoi(v[2]); GOAL=atoi(v[3]); for(int p=0;p<7;p++){ char c; int sx,sy; if(fscanf(f," %c %d %d %d",&c,&P[p].w,&sx,&sy)!=4||c!=NAME[p])return 1; for(int i=0;i<4;i++){ int x,y; if(fscanf(f,"%d %d",&y,&x)!=2)return 1; for(int r=0;r<4;r++){ P[p].cells[r].push_back({x,y}); int z=y; y=P[p].w-x-1; x=z; } }
    for(int k=0;k<8;k++){ int m; if(fscanf(f,"%d",&m)!=1)return 1; while(m--){ int x,y; if(fscanf(f,"%d %d",&y,&x)!=2)return 1; P[p].kick[k].push_back({x,y}); } } }
  // The table gives row and column, rows counted upwards; cells[r] is cells[r - 1] turned clockwise.
  Board b{}; const int rows[9]={959,991,959,895,1007,1021,1021,65,1}; for(int i=0;i<9;i++)b[i]=rows[i]; auto id=[&](char c){return int(strchr(NAME,c)-NAME);}; const char*q="LITOSZ"; for(int i=0;i<6;i++)seq[i]=id(q[i]); int hold=id('J'); map<array<int,4>,pair<int,int>> firsts;
  each(b,6,hold,0,[&](const After&a,int keep){ int sum=0; for(int p=0;p<7;p++){ seq[6]=p; sum+=best(a.b,6-a.dug,keep,1,127&~(1<<p)); } if(sum)firsts[a.at]={sum,a.dug}; if(GOAL>8){ printf("    %c turn %d column %d row %+d: %d (%ld boards so far)\n",NAME[a.at[0]],a.at[1],a.at[2],a.at[3],sum,nodes); fflush(stdout); } });
  printf("soft drop %s, within %d locks, of 210 orders:\n",STEP?"cell by cell":"to the floor",GOAL); for(auto&[k,x]:firsts)printf("  %c turn %d column %d row %+d %s: %d\n",NAME[k[0]],k[1],k[2],k[3],x.second?"digs    ":"prepares",x.first); printf("%ld boards searched, %zu landings tables\n",nodes,known.size()); }
