// finish.cpp MOST LEGAL FILES..     For every board of play.py and each of its first three digs: the fewest locks that dig the next five holes from there, true pieces and holes known. Writes FILE.f: game, lock, then for each dig
// the locks so far and that number (-1 not solved within MOST states, or a board above six rows). Boards that several players reach are solved once.
#define main order_main
#include "../ties/order.cpp"
#undef main
#include <fstream>
#include <sstream>
#include <atomic>
#include <iostream>
int main(int n,char**v){ if(n<4)return 1; forms(); Legal g; if(!g.load(v[2]))return 1; struct Line{string game,lock; int took[3],at[3];}; vector<vector<Line>> all; vector<Case> T; map<string,int> id;
  for(int a=3;a<n;a++){ ifstream f(v[a]); string s; vector<Line> L; while(getline(f,s)){ istringstream i(s); Line x; string t; i>>x.game>>x.lock>>t; if(t=="-"){x.took[0]=-1; L.push_back(x); continue;} x.took[0]=stoi(t); i>>x.took[1]>>x.took[2];
      for(int d=0;d<3;d++){ string r,q,h; i>>r>>q>>h; string key=r+" "+q.substr(0,22)+" "+h; auto[p,fresh]=id.insert({key,(int)T.size()}); x.at[d]=p->second; if(!fresh)continue; Case c; c.r.fill(0); int y=0; for(const char*p=r.c_str();*p;){int m=strtol(p,(char**)&p,10); if(y<H)c.r[y++]=m; if(*p=='/')p++;} for(char k:q.substr(0,22))c.q.push_back(strchr(NAME,k)-NAME); for(char k:h)c.h.push_back(k-'0'); T.push_back(c); }
      L.push_back(x);} all.push_back(L); }
  vector<int> o(T.size()); vector<thread> th; atomic<size_t> at{0}; for(int t=0;t<4;t++)th.emplace_back([&]{ Plan p; Real w; w.g=&g; w.most=atol(v[1]); for(size_t i;(i=at++)<T.size();){ auto&c=T[i]; bool high=false; for(int y=6;y<H;y++)high|=c.r[y]; if(high){o[i]=-1;continue;} int m=w.find(c,5,16,least(p,c,5,16)); o[i]=m<0||m>16?-1:m; }}); for(auto&x:th)x.join();
  long un=0; for(int m:o)un+=m<0; for(int a=3;a<n;a++){ ofstream f(string(v[a])+".f"); for(auto&x:all[a-3]){ f<<x.game<<' '<<x.lock; if(x.took[0]<0)f<<" -1 -1 -1 -1 -1 -1"; else for(int d=0;d<3;d++)f<<' '<<x.took[d]<<' '<<o[x.at[d]]; f<<'\n'; } } printf("%zu different boards, %ld not solved\n",T.size(),un); }
