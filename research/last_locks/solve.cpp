// solve RULES LIMIT < positions     One line a position: id locks garbage hold pieces(6) bag rows.. ; all garbage is in view. How likely is it at best that the last garbage row is gone within `locks`, by a
// player that sees Hold, Current and five pieces? Every order of the pieces after them is tried. Output: id, locks, rows, words, words that can be done at all, words the best player does, boards, seconds; "cut" in place of the best player's words when more than LIMIT boards were needed. Moves: shifts, soft drop cell by cell, turns with the game's kicks, 180 degrees too.
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <cstring>
#include <vector>
#include <array>
#include <unordered_map>
#include <map>
#include <string>
#include <iostream>
#include <sstream>
#include <chrono>
#include <algorithm>
#include <memory>
using namespace std; typedef array<uint16_t,16> Board; const char*NAME="IOTSZJL";
struct Piece{ int w; vector<array<int,2>> cells[4]; vector<array<int,2>> kick[8]; } P[7];
bool fits(const Board&b,int p,int r,int x,int y){ for(auto&c:P[p].cells[r]){ int X=x+c[0],Y=y+c[1]; if(X<0||X>9||Y<0)return false; if(Y<16&&(b[Y]>>X&1))return false; } return true; }
struct Key{ Board b; int64_t k; bool operator==(const Key&o)const{return k==o.k&&b==o.b;} };
struct Hash{ size_t operator()(const Key&x)const{ uint64_t h=x.k*0x9e3779b97f4a7c15ull; for(int i=0;i<16;i+=4){ uint64_t v; memcpy(&v,&x.b[i],8); h=(h^v)*0xff51afd7ed558ccdull; h^=h>>32; } return h; } };
struct After{ Board b; int dug; };
typedef shared_ptr<vector<After>> List; unordered_map<Key,List,Hash> known;
// Every place a piece can reach and lock in. One word a height and turn, bit x + 3 for the piece at column x: where it fits, and where it has been.
List locks(const Board&b,int garbage,int p){ Key k{b,garbage*8+p}; auto it=known.find(k); if(it!=known.end())return it->second; auto list=make_shared<vector<After>>(); vector<After>&out=*list; int top=0; for(int y=0;y<16;y++)if(b[y])top=y+1;
  const int H=top+5,L=6; static uint32_t fit[4][40],reach[4][40],did[4][40]; memset(reach,0,sizeof reach); memset(did,0,sizeof did); memset(fit,0,sizeof fit);
  for(int r=0;r<4;r++)for(int y=-3;y<=H+3;y++){ uint32_t m=~0u; for(auto&c:P[p].cells[r]){ int Y=y+c[1]; uint32_t open=Y<0?0:Y<16?1023&~b[Y]:1023; m&=(open<<3)>>c[0]; } fit[r][y+L]=m; }
  auto shift=[](uint32_t m,int d){return d<0?m>>-d:m<<d;}; static const int half[4][2]={{0,1},{1,0},{0,-1},{-1,0}}; reach[0][top+1+L]=fit[0][top+1+L]&1u<<6;
  for(bool more=true;more;){ more=false; for(int y=H+L;y>=3;y--)for(int r=0;r<4;r++)while(uint32_t n=reach[r][y]&~did[r][y]){ more=true; for(uint32_t m;(m=n|((n<<1|n>>1)&fit[r][y]))!=n;)n=m; reach[r][y]|=n; n&=~did[r][y]; did[r][y]|=n; reach[r][y-1]|=n&fit[r][y-1];
    for(int d:{1,3}){ const int t=(r+d)%4; uint32_t left=n; for(auto&c:P[p].kick[d==1?t:4+t]){ const uint32_t go=shift(left,c[0])&fit[t][y+c[1]]; if(y+c[1]<=H+L)reach[t][y+c[1]]|=go; left&=~shift(go,-c[0]); if(!left)break; } }
    const int t=(r+2)%4; const uint32_t go=n&fit[t][y]; reach[t][y]|=go; if(p!=1&&n!=go&&y+half[r][1]<=H+L)reach[t][y+half[r][1]]|=shift(n&~go,half[r][0])&fit[t][y+half[r][1]]; } }
  vector<uint64_t> done; for(int r=0;r<4;r++)for(int y=3;y<=H+L;y++)for(uint32_t m=reach[r][y]&~fit[r][y-1];m;m&=m-1){ const int x=__builtin_ctz(m)-3; int low=99; for(auto&c:P[p].cells[r])low=min(low,y-L+c[1]); uint64_t cells=low; bool high=false; Board z=b;
    for(auto&c:P[p].cells[r]){ const int Y=y-L+c[1]; if(Y>=16){high=true;break;} z[Y]|=1<<(x+c[0]); cells|=1ull<<(8+(Y-low)*10+x+c[0]); } if(high||find(done.begin(),done.end(),cells)!=done.end())continue; done.push_back(cells);
    Board o{}; int j=0,dug=0; for(int yy=0;yy<16;yy++)if(z[yy]==1023)dug+=yy<garbage; else o[j++]=z[yy]; out.push_back({o,dug}); }
  stable_sort(out.begin(),out.end(),[](const After&a,const After&b){return a.dug>b.dug;}); if(known.size()>400000)known.clear(); return known.emplace(k,list).first->second; }
int GOAL,OPEN,seq[8]; long nodes,LIMIT; bool over; typedef uint64_t Words; unordered_map<Key,Words,Hash> memo;
// While the cell above the next hole is filled, no piece gets a cell into the hole, for the cells beside it are garbage. So every ordinary row in the unbroken run above it that covers the hole has to be filled up first, four cells a lock.
int must(const Board&b,int g){ if(!g)return 0; const int hole=1023&~b[g-1]; int open=0; for(int y=g;y<16&&(b[y]&hole);y++)open+=10-__builtin_popcount(b[y]); return (open+3)/4; }
template<class F> void each(const Board&b,int g,int hold,int t,F f){ for(int s=0;s<2;s++){ int p=s?hold:seq[t],keep=s?seq[t]:hold; if(s&&hold==seq[t])break; List list=locks(b,g,p); for(auto&a:*list)if(g-a.dug+must(a.b,g-a.dug)<=GOAL-t-1)if(f(a,keep))return; } }
Words range(int lo,int hi){ return ((hi-lo<64?1ull<<(hi-lo):0)-1)<<lo; }
// The unseen pieces are numbered orders, `words`; those from lo to hi begin with the pieces already taken. Calls f(piece, first, end, bag after it) for every piece that may come next.
template<class F> void next(int t,int lo,int bag,F f){ for(int p=0;p<7;p++)if(bag>>p&1){ int z=bag&~(1<<p); if(!z)z=127; int size=1; for(int i=t+1,y=z;i<GOAL;i++){size*=__builtin_popcount(y);} f(p,lo,lo+size,z); lo+=size; } }
// The words that can be done from here by a player who sees everything.
Words can(const Board&b,int g,int hold,int t,int lo,int hi,int bag){ const Words all=range(lo,hi); if(!g)return all; if(over||g>GOAL-t)return 0; Key k{b,((int64_t(lo)*8+hold)*16+g)*16+t}; auto it=memo.find(k); if(it!=memo.end())return it->second; if(++nodes>LIMIT){over=true;return 0;} Words m=0;
  if(t<6){ each(b,g,hold,t,[&](const After&a,int keep){ m|=can(a.b,g-a.dug,keep,t+1,lo,hi,bag); return m==all; }); }
  else next(t,lo,bag,[&](int p,int l,int h,int z){ seq[t]=p; Words one=0; each(b,g,hold,t,[&](const After&a,int keep){ one|=can(a.b,g-a.dug,keep,t+1,l,h,z); return one==range(l,h); }); m|=one; });
  if(!over)memo[k]=m; return m; }
// How many of them the best player does that sees a new piece only after each lock. From lock OPEN on it has seen all. `bag`: what may come after the pieces in view; the orders of `can` are counted from the start.
int best(const Board&b,int g,int hold,int t,int lo,int hi,int bag,int ALL,int BAG){ const int top=__builtin_popcountll(can(b,g,hold,t,0,ALL,BAG)&range(lo,hi)); if(t==OPEN||!top)return top; int most=0;
  each(b,g,hold,t,[&](const After&a,int keep){ int sum=0; next(6+t,lo,bag,[&](int,int l,int h,int z){ sum+=best(a.b,g-a.dug,keep,t+1,l,h,z,ALL,BAG); }); most=max(most,sum); return over||most==top; }); return most; }
int main(int n,char**v){ FILE*f=fopen(v[1],"r"); LIMIT=atol(v[2]); for(int p=0;p<7;p++){ char c; int sx,sy; if(fscanf(f," %c %d %d %d",&c,&P[p].w,&sx,&sy)!=4||c!=NAME[p])return 1; for(int i=0;i<4;i++){ int x,y; if(fscanf(f,"%d %d",&y,&x)!=2)return 1; for(int r=0;r<4;r++){ P[p].cells[r].push_back({x,y}); int z=y; y=P[p].w-x-1; x=z; } }
    for(int k=0;k<8;k++){ int m; if(fscanf(f,"%d",&m)!=1)return 1; while(m--){ int x,y; if(fscanf(f,"%d %d",&y,&x)!=2)return 1; P[p].kick[k].push_back({x,y}); } } }
  // The table gives row and column, rows counted upwards; cells[r] is cells[r - 1] turned clockwise.
  string line; while(getline(cin,line)){ istringstream s(line); string id,hold,pieces,bag; int g; s>>id>>GOAL>>g>>hold>>pieces>>bag; Board b{}; for(int i=0,x;i<16&&s>>x;i++)b[i]=x; auto at=[&](char c){return int(strchr(NAME,c)-NAME);}; for(int i=0;i<6;i++)seq[i]=at(pieces[i]); int B=0; for(char c:bag)B|=1<<at(c);
    auto t0=chrono::steady_clock::now(); known.clear(); memo.clear(); nodes=0; over=false; OPEN=max(0,GOAL-6); int all=1; if(OPEN){all=0;next(6,0,B,[&](int,int,int h,int){all=h;});} const int h=at(hold[0]);
    const int some=__builtin_popcountll(can(b,g,h,0,0,all,B)), top=best(b,g,h,0,0,all,B,all,B); double sec=chrono::duration<double>(chrono::steady_clock::now()-t0).count(); printf("%s %d %d %d %d %s %ld %.2f\n",id.c_str(),GOAL,g,all,some,over?"cut":to_string(top).c_str(),nodes,sec); fflush(stdout); } }
