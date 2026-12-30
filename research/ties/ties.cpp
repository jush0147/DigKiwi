// ties.cpp MODE CAP ..     Lower bounds on the pieces it takes to clear the rows that block the next hole, against the truth in a freer game. An independent check of the partition bound of #375, and a stronger one.
//   all CAP K             every board of K (1, 2) rows          random CAP K N SEED      N boards of K rows          file CAP PATH      one board a line, rows as a/b/c from the bottom; prints each to stderr
// Rows are masks (filled = 1) from the bottom, at least one column filled in all of them (the next hole's). Every empty cell has to be filled before the next hole can be dug.
// Truth: the fewest tetrominoes, of any kind, in any order, anywhere (no support and no way in asked for), rows going as they fill, that clear all the rows; what sticks out above is ignored.
// Every real route is one of these, so a bound above the truth is wrong; one below it is only loose. Prints area, partition (#375), partition with runs (#375), tied, tied with runs.
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <vector>
#include <array>
#include <set>
#include <unordered_map>
#include <random>
#include <thread>
#include <mutex>
#include <algorithm>
using namespace std; typedef array<uint16_t,8> St; const int FULL=1023;
struct Form{int h; array<uint16_t,4> r;}; vector<Form> F;
void forms(){ // grown cell by cell, not from a table of the seven kinds
  set<vector<pair<int,int>>> cur={{{0,0}}};
  for(int n=1;n<4;n++){ set<vector<pair<int,int>>> nx; for(auto&s:cur) for(auto[y,x]:s) for(auto[dy,dx]:{pair{0,1},{1,0},{0,-1},{-1,0}}){ pair<int,int> c{y+dy,x+dx}; if(find(s.begin(),s.end(),c)!=s.end())continue; auto t=s;t.push_back(c); int my=99,mx=99; for(auto&q:t)my=min(my,q.first),mx=min(mx,q.second); for(auto&q:t)q.first-=my,q.second-=mx; sort(t.begin(),t.end()); nx.insert(t);} cur=nx; }
  for(auto&s:cur){ int w=0,h=0; for(auto[y,x]:s)w=max(w,x),h=max(h,y); for(int o=0;o+w<10;o++){Form f{h+1,{0,0,0,0}}; for(auto[y,x]:s)f.r[y]|=1<<(x+o); F.push_back(f);} }
  fprintf(stderr,"%zu fixed shapes, %zu places\n",cur.size(),F.size());
}
int pc(int x){return __builtin_popcount(x);}
struct Solver{ unordered_map<uint64_t,int> no[2]; 
  static uint64_t key(const St&s,int k){uint64_t a=k; for(int i=0;i<k;i++)a=a*1024+s[i]; return a;} // k<=6
  bool can(const St&s,int k,int left){ if(!k)return true; int N=0; for(int i=0;i<k;i++)N+=10-pc(s[i]); if(N>4*left)return false; uint64_t q=key(s,k); auto it=no[0].find(q); if(it!=no[0].end()&&it->second>=left)return false;
    int need=N-4*(left-1); for(int i=0;i<k;i++)for(auto&f:F){ int g=0; bool ok=true; for(int j=0;j<f.h&&i+j<k;j++){ if(s[i+j]&f.r[j]){ok=false;break;} g+=pc(f.r[j]); } if(!ok||g<need||!g)continue; St t{}; int m=0; for(int r=0;r<k;r++){int v=s[r]|((r>=i&&r-i<f.h)?f.r[r-i]:0); if(v!=FULL)t[m++]=v;} if(can(t,m,left-1))return true; }
    int&v=no[0][q]; v=max(v,left); return false; }
  int truth(const St&s,int k,int cap){ if(no[0].size()>3000000)no[0].clear(); int N=0; for(int i=0;i<k;i++)N+=10-pc(s[i]); for(int d=(N+3)/4;d<=cap;d++)if(can(s,k,d))return d; return cap+1; } };
struct B{int area,strip,runs,link,both;};
// The stronger one: the empty runs of the rows are the nodes, two runs of different rows are tied if they share a column, and a piece fills cells of one tied group only.
void link(const St&s,int k,B&b){ int row[40],run[40],id[40],n=0; for(int i=0;i<k;i++)for(int c=0;c<10;){ if(s[i]>>c&1){c++;continue;} int z=0; while(c<10&&!(s[i]>>c&1))z|=1<<c++; row[n]=i;run[n]=z;id[n]=n;n++; }
  for(bool go=true;go;){go=false; for(int i=0;i<n;i++)for(int j=0;j<n;j++)if(row[i]!=row[j]&&(run[i]&run[j])&&id[j]>id[i]){id[j]=id[i];go=true;}}
  b.link=b.both=0; for(int g=0;g<n;g++){ int m=0,most=0,per[8]={}; for(int i=0;i<n;i++)if(id[i]==g)m+=pc(run[i]),most=max(most,++per[row[i]]); if(m)b.link+=(m+3)/4,b.both+=max((m+3)/4,most);} }
B bound(const St&s,int k){ int N=0,m=0; for(int i=0;i<k;i++)N+=10-pc(s[i]),m|=FULL^s[i]; B b{(N+3)/4,0,0,0,0};
  for(int c=0;c<10;){ if(!(m>>c&1)){c++;continue;} int z=0; while(c<10&&(m>>c&1))z|=1<<c++; int n=0,most=0; for(int i=0;i<k;i++){int e=z&~s[i]; n+=pc(e); most=max(most,pc(e&~(e<<1)));} b.strip+=(n+3)/4; b.runs+=max((n+3)/4,most);} link(s,k,b); return b; }
int main(int c,char**v){ forms(); string mode=v[1]; int cap=atoi(v[2]); vector<pair<St,int>> todo; vector<long> W;
  if(mode=="all"){ int k=atoi(v[3]); if(k==1)for(int a=1;a<FULL;a++)todo.push_back({St{(uint16_t)a},1}); else for(int a=0;a<FULL;a++)for(int b=0;b<FULL;b++)if(a&b)todo.push_back({St{(uint16_t)a,(uint16_t)b},2}); }
  if(mode=="random"){ int k=atoi(v[3]); long n=atol(v[4]); mt19937_64 g(atoll(v[5])); while((long)todo.size()<n){ int wall=1<<g()%10; for(int j=0;j<2;j++)if(g()%2)wall|=1<<g()%10; double p=.45+.5*(g()%1000)/1000; St s{}; int N=0; bool ok=true; for(int i=0;i<k;i++){int m=wall; for(int x=0;x<10;x++)if(g()%1000<p*1000)m|=1<<x; s[i]=m; ok&=m!=FULL; N+=10-pc(m);} if(ok&&N<=4*cap)todo.push_back({s,k}); } }
  if(mode=="file"){ FILE*f=fopen(v[3],"r"); char l[256]; while(fgets(l,256,f)){ St s{}; int k=0; for(char*p=l;*p&&*p!='\n'&&*p!=' ';){s[k++]=strtol(p,&p,10); if(*p=='/')p++;} todo.push_back({s,k}); } }
  int T=4; vector<thread> th; vector<array<int,6>> out(todo.size()); for(int t=0;t<T;t++)th.emplace_back([&,t]{Solver S; for(size_t i=t;i<todo.size();i+=T){auto b=bound(todo[i].first,todo[i].second); out[i]={b.area,b.strip,b.runs,b.link,b.both,S.truth(todo[i].first,todo[i].second,cap)};}}); for(auto&x:th)x.join();
  long wrong[5]={},eq[5]={},n=0,far=0; long gap[8]={}; for(size_t i=0;i<todo.size();i++){auto&o=out[i]; if(o[5]>cap){far++; for(int j=0;j<5;j++);} else {n++; for(int j=0;j<5;j++){ if(o[j]>o[5]){ if(wrong[j]++<3)printf("COUNTEREXAMPLE kind %d: %d %d %d %d.. bound %d truth %d\n",j,todo[i].first[0],todo[i].first[1],todo[i].first[2],todo[i].first[3],o[j],o[5]); } eq[j]+=o[j]==o[5]; } gap[min(7,o[5]-o[4])]++; } if(mode=="file")fprintf(stderr,"%zu %d %d %d %d %d %d\n",i,o[0],o[1],o[2],o[3],o[4],o[5]); }
  printf("%s %s: %zu boards, %ld done within %d, %ld need more. Too high: area %ld, partition %ld, with runs %ld, tied %ld, tied with runs %ld. Exact: area %.1f%%, partition %.1f%%, with runs %.1f%%, tied %.1f%%, tied with runs %.1f%%. The last short by 0,1,2,3: %.2f%% %.2f%% %.2f%% %.2f%%\n",v[1],c>3&&mode!="file"?v[3]:"",todo.size(),n,cap,far,wrong[0],wrong[1],wrong[2],wrong[3],wrong[4],100.*eq[0]/n,100.*eq[1]/n,100.*eq[2]/n,100.*eq[3]/n,100.*eq[4]/n,100.*gap[0]/n,100.*gap[1]/n,100.*gap[2]/n,100.*gap[3]/n); }
