// solve RULES LIMIT < positions     One line a position: id locks garbage hold pieces(6) bag done rows.. ; all garbage is in view and `done` are the words (orders of the unseen pieces) that some player did, or -. How likely is it at best that the last garbage row is gone within `locks`, by a
// player that sees Hold, Current and five pieces? Every order of the pieces after them is tried. Output: id, locks, rows, words, words that can be done at all, words the best player does, boards, seconds,
// whether another word can be done; "cut" in place of the best player's words when more than LIMIT boards were needed. Moves: shifts, soft drop cell by cell, turns with the game's kicks, 180 degrees too.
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
List locks(const Board&b,int garbage,int p){ Key k{b,garbage*8+p}; auto it=known.find(k); if(it!=known.end())return it->second; vector<After> out; int top=0; for(int y=0;y<16;y++)if(b[y])top=y+1;
  const int H=top+5; vector<char> seen(4*16*(H+6)); auto id=[&](int r,int x,int y){return (r*16+x+3)*(H+6)+y+3;}; vector<array<int,3>> q; auto push=[&](int r,int x,int y){ if(y>H||!fits(b,p,r,x,y))return; char&s=seen[id(r,x,y)]; if(!s){s=1;q.push_back({r,x,y});} };
  push(0,3,top+1); map<vector<int>,int> done;
  for(size_t i=0;i<q.size();i++){ auto [r,x,y]=q[i]; push(r,x-1,y); push(r,x+1,y); push(r,x,y-1); int f=y; while(fits(b,p,r,x,f-1))f--;
    for(int d:{1,3,2}){ int n=(r+d)%4; static const int half[4][2]={{0,1},{1,0},{0,-1},{-1,0}}; if(d==2){ if(fits(b,p,n,x,y))push(n,x,y); else if(p!=1&&fits(b,p,n,x+half[r][0],y+half[r][1]))push(n,x+half[r][0],y+half[r][1]); continue; }
      for(auto&c:P[p].kick[d==1?n:4+n])if(fits(b,p,n,x+c[0],y+c[1])){push(n,x+c[0],y+c[1]);break;} }
    vector<int> cells; for(auto&c:P[p].cells[r])cells.push_back((f+c[1])*10+x+c[0]); sort(cells.begin(),cells.end()); if(cells.back()>=160||!done.emplace(cells,1).second)continue;
    Board z=b; for(int c:cells)z[c/10]|=1<<c%10; Board o{}; int j=0,dug=0; for(int yy=0;yy<16;yy++)if(z[yy]==1023)dug+=yy<garbage; else o[j++]=z[yy]; out.push_back({o,dug}); }
  stable_sort(out.begin(),out.end(),[](const After&a,const After&b){return a.dug>b.dug;}); if(known.size()>400000)known.clear(); return known.emplace(k,make_shared<vector<After>>(move(out))).first->second; }
int GOAL,OPEN,seq[8]; long nodes,LIMIT; bool over; unordered_map<Key,char,Hash> memo; unordered_map<Key,int,Hash> sums; vector<char> able;
// While the cell above the next hole is filled, no piece gets a cell into the hole, for the cells beside it are garbage. So every ordinary row in the unbroken run above it that covers the hole has to be filled up first, four cells a lock.
int must(const Board&b,int g){ if(!g)return 0; const int hole=1023&~b[g-1]; int open=0; for(int y=g;y<16&&(b[y]&hole);y++)open+=10-__builtin_popcount(b[y]); return (open+3)/4; }
template<class F> void each(const Board&b,int g,int hold,int t,F f){ for(int s=0;s<2;s++){ int p=s?hold:seq[t],keep=s?seq[t]:hold; if(s&&hold==seq[t])break; List list=locks(b,g,p); for(auto&a:*list)if(g-a.dug+must(a.b,g-a.dug)<=GOAL-t-1)if(f(a,keep))return; } }
int64_t rest(int t){ int64_t k=0; for(int i=t;i<GOAL;i++)k=k*8+seq[i]+1; return k; }
bool can(const Board&b,int g,int hold,int t){ if(!g)return true; if(over||g>GOAL-t)return false; Key k{b,((rest(t)*8+hold)*16+g)*16+t}; auto it=memo.find(k); if(it!=memo.end())return it->second; if(++nodes>LIMIT){over=true;return false;} bool ok=false;
  each(b,g,hold,t,[&](const After&a,int keep){ return ok=can(a.b,g-a.dug,keep,t+1); }); if(memo.size()>12000000)memo.clear(); if(!over)memo[k]=ok; return ok; }
int word(int n){ int w=0; for(int i=0;i<n;i++)w=w*7+seq[6+i]; return w; }
// How many of the words that can be done are lost at least, if that is at most `spare`; else some number above it. Seen: the least loss, or the `spare` that was not enough.
int lost(const Board&b,int g,int hold,int t,int bag,int spare){ if(t==OPEN)return able[word(OPEN)]&&!can(b,g,hold,t); Key k{b,(((word(t)*8+hold)*16+g)*8+t)*2+1}; auto it=sums.find(k); if(it!=sums.end()&&(it->second>=0||~it->second>=spare))return it->second>=0?it->second:spare+1; int low=spare+1;
  each(b,g,hold,t,[&](const After&a,int keep){ int sum=0; for(int p=0;p<7&&sum<low;p++)if(bag>>p&1){ int z=bag&~(1<<p); seq[6+t]=p; sum+=lost(a.b,g-a.dug,keep,t+1,z?z:127,low-1-sum); } low=min(low,sum); return over||!low; }); if(!over)sums[k]=low<=spare?low:~spare; return low; }
int main(int n,char**v){ FILE*f=fopen(v[1],"r"); LIMIT=atol(v[2]); for(int p=0;p<7;p++){ char c; int sx,sy; if(fscanf(f," %c %d %d %d",&c,&P[p].w,&sx,&sy)!=4||c!=NAME[p])return 1; for(int i=0;i<4;i++){ int x,y; if(fscanf(f,"%d %d",&y,&x)!=2)return 1; for(int r=0;r<4;r++){ P[p].cells[r].push_back({x,y}); int z=y; y=P[p].w-x-1; x=z; } }
    for(int k=0;k<8;k++){ int m; if(fscanf(f,"%d",&m)!=1)return 1; while(m--){ int x,y; if(fscanf(f,"%d %d",&y,&x)!=2)return 1; P[p].kick[k].push_back({x,y}); } } }
  // The table gives row and column, rows counted upwards; cells[r] is cells[r - 1] turned clockwise.
  string line; while(getline(cin,line)){ istringstream s(line); string id,hold,pieces,bag,did; int g; s>>id>>GOAL>>g>>hold>>pieces>>bag>>did; Board b{}; for(int i=0,x;i<16&&s>>x;i++)b[i]=x; auto at=[&](char c){return int(strchr(NAME,c)-NAME);}; for(int i=0;i<6;i++)seq[i]=at(pieces[i]); int B=0; for(char c:bag)B|=1<<at(c);
    auto t0=chrono::steady_clock::now(); known.clear(); memo.clear(); sums.clear(); nodes=0; over=false; OPEN=max(0,GOAL-6); able.assign(OPEN>1?49:7,0); int all=0,some=0,have=0; const int h=at(hold[0]); did=","+did+",";
    auto run=[&](auto&&self,int t,int bag,string w)->void{ if(t==OPEN){ all++; const bool y=did.find(","+(w.empty()?"=":w)+",")!=string::npos; have+=y; if(y||can(b,g,h,0)){able[word(OPEN)]=1;some++;} return; } for(int p=0;p<7;p++)if(bag>>p&1){ int z=bag&~(1<<p); seq[6+t]=p; self(self,t+1,z?z:127,w+NAME[p]); } }; run(run,0,B,"");
    // The player that did `have` of them shows that no more than some - have need be lost; look for less.
    int top=have; if(!over&&some>have)top=some-min(some-have,lost(b,g,h,0,B,some-have-1)); double sec=chrono::duration<double>(chrono::steady_clock::now()-t0).count(); printf("%s %d %d %d %d %s %ld %.2f %d\n",id.c_str(),GOAL,g,all,some,over?"cut":to_string(top).c_str(),nodes,sec,have); fflush(stdout); } }
