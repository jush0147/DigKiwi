// own DP; one tracked row above the current garbage row. usage: my88 k wall T1 T2
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <vector>
#include <set>
#include <string>
#include <algorithm>
using namespace std; typedef vector<double> V;
// every orientation as rows bottom-up, strings
const char* SH[7][4][4]={
 {{"####"},{"#","#","#","#"}},{{"##","##"}},
 {{"###",".#."},{".#.","###"},{"#.","##","#."},{".#","##",".#"}},
 {{"##.",".##"},{".#","##","#."}},{{".##","##."},{"#.","##",".#"}},
 {{"###","#.."},{"..#","###"},{"##",".#",".#"},{"#.","#.","##"}},
 {{"###","..#"},{"#..","###"},{"##","#.","#."},{".#",".#","##"}}};
int k,wall,H;struct A{int to;bool dig;};vector<vector<A>> act;vector<int>h0,h1;vector<vector<pair<int,double>>>nx;V st0;
int main(int c,char**a){k=atoi(a[1]);wall=atoi(a[2]);int T1=atoi(a[3]),T2=atoi(a[4]);
 act.resize(10*1023*7);
 for(int p=0;p<7;p++){set<int>lo;vector<set<int>>dg(10);
  for(int o=0;o<4;o++){vector<string>R;for(int i=0;i<4&&SH[p][o][i];i++)R.push_back(SH[p][o][i]);if(R.empty())continue;int w=R[0].size();
   for(int x=-3;x<=10;x++){auto bits=[&](int y,bool&out){int m=0;for(int i=0;i<w;i++)if(R[y][i]=='#'){if(x+i<0||x+i>9)out=1;else m|=1<<(x+i);}return m;};
    bool any=0;for(size_t y=0;y<R.size();y++)bits(y,any); if(wall&&any)continue;
    bool out=0;int m=bits(0,out);if(!out)lo.insert(m);
    out=0;m=bits(0,out);if(!out&&__builtin_popcount(m)==1&&R.size()>1){bool o2=0;int m1=bits(1,o2);
      // original model: only tracked rows' cells are checked
      if(wall||1){ if(o2)continue; if(m1) dg[__builtin_ctz(m)].insert(m1);} }}}
  for(int h=0;h<10;h++)for(int s=0;s<1023;s++){set<pair<int,bool>>q;q.insert({s,0});auto f=[](int m){return m==1023?0:m;};
   for(int m:lo)if(!(m&s))q.insert({f(m|s),0});for(int m:dg[h])if(!(m&s))q.insert({f(m|s),1});
   for(auto&z:q)act[(h*1023+s)*7+p].push_back({z.first,z.second});}}
 auto q=[](int x){return(x==0||x==9)?1/18.:1/9.;};auto pr=[&](int f,int t){return f==t?0:q(t)/(1-q(f));};
 if(k==1){for(int i=0;i<10;i++){h0.push_back(i);h1.push_back(i);st0.push_back(q(i));}}
 else for(int i=0;i<10;i++)for(int j=0;j<10;j++)if(i!=j){h0.push_back(i);h1.push_back(j);st0.push_back(q(i)*pr(i,j));}
 H=h0.size();int N=H*1023;nx.resize(H);for(int i=0;i<H;i++)for(int j=0;j<H;j++){if(k==1){if(i!=j)nx[i].push_back({j,pr(i,j)});}else if(h0[j]==h1[i])nx[i].push_back({j,pr(h1[i],h1[j])});}
 auto after=[&](const V&v){V e(N,0.);for(int i=0;i<H;i++)for(auto&z:nx[i])for(int s=0;s<1023;s++)e[i*1023+s]+=z.second*v[z.first*1023+s];return e;};
 auto start=[&](const V&v){double z=0;for(int i=0;i<H;i++)z+=st0[i]*v[i*1023];return z;};
 vector<V>f(101,V(N,0.));vector<vector<short>>pol(101);
 for(int r=1;r<=100;r++){V e=after(f[r-1]),v=r>1?f[r-1]:e;for(double&x:v)x+=2;V t(N);
  for(int it=0;;it++){double d=0;bool rec=0;for(int i=0;i<H;i++)for(int s=0;s<1023;s++){double S=0;for(int p=0;p<7;p++){double b=1e9;for(auto&z:act[(h0[i]*1023+s)*7+p]){double u=z.dig?e[i*1023+z.to]:v[i*1023+z.to];if(u<b)b=u;}S+=b;}t[i*1023+s]=1+S/7;d=max(d,fabs(t[i*1023+s]-v[i*1023+s]));}
   swap(v,t);if(d<1e-11)break;}
  f[r]=v;pol[r].resize(N*7);for(int i=0;i<H;i++)for(int s=0;s<1023;s++)for(int p=0;p<7;p++){double b=1e9;auto&A_=act[(h0[i]*1023+s)*7+p];for(size_t j=0;j<A_.size();j++){auto&z=A_[j];double u=z.dig?e[i*1023+z.to]:v[i*1023+z.to];if(u<b-1e-9){b=u;pol[r][(i*1023+s)*7+p]=j;}}}}
 printf("k%d wall%d mean %.4f rate %.5f\n",k,wall,start(f[100]),f[100][0]-f[99][0]);fflush(stdout);
 if(!T1)return 0;
 // mode 0 best probability; 1 mean optimal for 100 rows; 2 one stationary policy (r=60)
 auto cdf=[&](int T,int mode){vector<V>w(101,V(N,0.));w[0].assign(N,1.);V out(T+1,0.),t(N);
  for(int b=1;b<=T;b++){for(int r=min(100,b);r>=max(1,100-(T-b));r--){V e=r==1?w[0]:after(w[r-1]);V&v=w[r];auto&P=pol[mode==2?60:r];
   for(int i=0;i<H;i++)for(int s=0;s<1023;s++){double S=0;for(int p=0;p<7;p++){auto&A_=act[(h0[i]*1023+s)*7+p];if(mode){auto&z=A_[P[(i*1023+s)*7+p]];S+=z.dig?e[i*1023+z.to]:v[i*1023+z.to];}else{double m=0;for(auto&z:A_)m=max(m,z.dig?e[i*1023+z.to]:v[i*1023+z.to]);S+=m;}}t[i*1023+s]=S/7;}
   swap(v,t);}out[b]=start(w[100]);}return out;};
 for(int T:{T1,T2}){if(!T)continue;double B=cdf(T,0)[T];for(int m:{1,2}){if(k==2&&m==2)continue;V C=cdf(T+2,m);double sh=log(B/C[T])/log(C[T+1]/C[T]);printf("T%d mode%d P %.4e best %.4e ratio %.4f pieces %.4f\n",T,m,C[T],B,B/C[T],sh);fflush(stdout);}}
}
