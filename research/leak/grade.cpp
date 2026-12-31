// grade.cpp SHAPES HOLES STATES MOST     The exact price of moves (best.cpp). STATES, one position a line: tag, base game, holes, pieces seen (the first six and later ones), locks, holes dug, hand, held, cap (row/row, bottom first), then the moves asked for: cap:keep:dig:held.
//   Prints: tag, base, mean locks with the best legal play, then for every move the mean locks when all after it is best. FUSED=1 adds the price of the move of a player that weighs every order but takes all as known after its move (F=), and of the one that takes the move most often the fastest (W=).
//   A position that needs more than MOST states: "-".
#define BEST_PARTS
#include "../ties/strict/best.cpp"
#include <sstream>
struct Row{string tag,base,h,q; int t,j,hand,held; U cap; vector<array<int,3>> m; vector<U> c;};
static U cap_of(const string&s){ U a=0; int y=0; size_t i=0; while(i<s.size()){ size_t e=s.find('/',i); if(e==string::npos)e=s.size(); a|=(U)atoi(s.substr(i,e-i).c_str())<<(10*y++); i=e+1; } return a; }
struct Judge:Best{
  int code(char x){return strchr(NAME,x)-NAME;}
  double price(U cap,int j,int t,int hand,bool held,int know){ return open(cap,j,t,hand,held,know,1e9,know+2); }
  // the move with the lowest mean when all is told after it, as in fused() of best.cpp
  size_t told_best(const vector<Move>&M,int j,int t,int know){ vector<int> top(M.size(),know+2); vector<Low> l; auto ask=[&](size_t i){return known(M[i].cap,j+M[i].dig,t+1,M[i].keep,know,know+1,top[i]);}; for(size_t i=0;i<M.size();i++)l.push_back(ask(i)); for(;;){ size_t b=0; for(size_t i=1;i<M.size();i++)if(l[i].v<l[b].v-1e-9||(l[i].v<l[b].v+1e-9&&l[i].hit&&!l[b].hit))b=i; if(!l[b].hit)return b; top[b]++; l[b]=ask(b); } }
  // share of the orders in which a move is as fast as any
  void votes(const vector<Move>&M,int j,int t,int know,int top,double w,vector<double>&o){ // earliest n at which some move is done
    for(int n=t+1;n<=know;n++){ bool any=false; vector<char> ok(M.size()); for(size_t i=0;i<M.size();i++)any|=ok[i]=by(M[i].cap,j+M[i].dig,t+1,M[i].keep,n); if(any){for(size_t i=0;i<M.size();i++)o[i]+=ok[i]*w; return;} }
    int z[7],m=left(know+1,z); for(int i=0;i<m;i++){q[know+1]=z[i]; votes(M,j,t,know+1,top,w/m,o);} }
};
int main(int n,char**v){ if(n<5)return 1; forms(); load_shapes(v[1]); int D=atoi(v[2]); long most=atol(v[4]); const bool fused=getenv("FUSED"); vector<vector<Row>> G; unordered_map<string,int> at; ifstream f(v[3]); string l;
  while(getline(f,l)){ istringstream s(l); Row r; string c,x; s>>r.tag>>r.base>>r.h>>r.q>>r.t>>r.j>>c>>r.held>>x; r.hand=strchr(NAME,c[0])-NAME; r.cap=cap_of(x); while(s>>x){ size_t a=x.find(':'); int k,d,h; sscanf(x.c_str()+a+1,"%d:%d:%d",&k,&d,&h); r.c.push_back(cap_of(x.substr(0,a))); r.m.push_back({k,d,h}); } auto e=at.emplace(r.base,G.size()); if(e.second)G.emplace_back(); G[e.first->second].push_back(r); }
  atomic<size_t> next{0}; mutex m; vector<thread> th; for(int z=0;z<(getenv("THREADS")?atoi(getenv("THREADS")):4);z++)th.emplace_back([&]{ for(size_t g;(g=next++)<G.size();){ Judge b; b.p.limit=20000000; b.D=D; b.most=LONG_MAX; auto&R=G[g]; b.k.r.fill(0); for(char x:R[0].h)b.k.h.push_back(x-'0'); b.k.h.resize(D); b.c=&b.k; for(auto&r:R){ int know=r.q.size()-1; for(int i=0;i<=know;i++)b.q[i]=b.code(r.q[i]); b.limit=b.total+most; string o=r.tag+" "+r.base; char w[60]; auto t0=chrono::steady_clock::now();
        try{ double x=b.value(r.cap,r.j,r.t,r.hand,r.held,know,1e9); snprintf(w,60," %.6f",x); o+=w; for(size_t i=0;i<r.m.size();i++){ double y=b.price(r.c[i],r.j+r.m[i][1],r.t+1,r.m[i][0],r.m[i][2],know); snprintf(w,60," %.6f",y); o+=w; }
          bool sure=false; for(int e=r.t+D-r.j;e<=know;e++)sure|=b.by(r.cap,r.j,r.t,r.hand,e); // then the seen pieces are enough, and both find the best move
          if(fused&&sure){ snprintf(w,60," F=%.6f W=%.6f",x,x); o+=w; }
          else if(fused){ auto M=b.moves(r.cap,r.j,r.t,r.hand,r.held); stable_sort(M.begin(),M.end(),[](const Best::Move&a,const Best::Move&b){return a.dig>b.dig;}); size_t bi=b.told_best(M,r.j,r.t,know); vector<double> s(M.size()); b.votes(M,r.j,r.t,know,0,1,s); size_t wi=0; for(size_t i=0;i<M.size();i++)if(s[i]>s[wi]+1e-9)wi=i; for(int k=0;k<2;k++){auto&q=M[k?wi:bi]; snprintf(w,60," %s=%.6f",k?"W":"F",b.price(q.cap,r.j+q.dig,r.t+1,q.keep,q.held,know)); o+=w;} }
        }catch(runtime_error&){o=r.tag+" "+r.base+" -";} snprintf(w,60," %.1fs",chrono::duration<double>(chrono::steady_clock::now()-t0).count()); lock_guard<mutex> q(m); puts((o+w).c_str()); fflush(stdout); if(b.cv.size()>30000000){b.cv.clear();b.yes.clear();} } } }); for(auto&x:th)x.join(); }
