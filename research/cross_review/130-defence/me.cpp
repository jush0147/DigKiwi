#include <bits/stdc++.h>
using namespace std; const int L=10,M=1023; typedef array<double,L> A; typedef vector<A> V; // [h*1024+s][l], h<=4
int mir[1024];vector<int> act[5][1024][7];double q(int x){return x==0||x==9?1./18:1./9;} double pr(int l,int x){return x==l?0:q(x)/(1-q(l));}
const char*pc[7][4]={{"####"},{"##","##"},{"###",".#."},{"##.",".##"},{".##","##."},{"###","#.."},{"###","..#"}};
void aft(const V&v,V&e){for(int l=0;l<L;l++)for(int s=0;s<M;s++){double z=0;for(int x=0;x<L;x++)if(x!=l)z+=pr(l,x)*(l<5?v[l*1024+s][x]:v[(9-l)*1024+mir[s]][9-x]);for(int h=0;h<5;h++)e[h*1024+s][l]=z;}}
double start(const V&v){double z=0;for(int h=0;h<5;h++)for(int l=0;l<L;l++)if(l!=h)z+=2*q(h)*pr(h,l)*v[h*1024][l];return z;}
int main(int c,char**a){bool wall=atoi(a[1]);int T=atoi(a[2]);const int R=100,X=T+3;for(int i=0;i<1024;i++)for(int b=0;b<10;b++)if(i>>b&1)mir[i]|=1<<(9-b);
 for(int p=0;p<7;p++){vector<pair<int,int>>C;for(int y=0;y<2&&pc[p][y];y++)for(int x=0;pc[p][y][x];x++)if(pc[p][y][x]=='#')C.push_back({x,y});
  set<int>low,dig[10];for(int o=0;o<4;o++){for(auto&t:C)t={-t.second,t.first};int mx=9,my=9;for(auto&t:C)mx=min(mx,t.first),my=min(my,t.second);
   for(int x=-4;x<14;x++)for(int d=0;d<2;d++){int row=0,g=0,gh=0;bool ok=1;for(auto&t:C){int X=t.first-mx+x,Y=t.second-my-d;bool in=X>=0&&X<10;if(!in){if(wall||Y<=0)ok=0;continue;}if(Y==0)row|=1<<X;if(Y==-1)g++,gh=X;}
    if(!ok)continue;if(!d)low.insert(row);else if(g==1)dig[gh].insert(row);}}
  for(int h=0;h<5;h++)for(int s=0;s<M;s++){set<int>S{s};for(int m:low)if(!(m&s))S.insert((s|m)==M?0:s|m);for(int m:dig[h])if(!(m&s))S.insert(((s|m)==M?0:s|m)|4096);act[h][s][p].assign(S.begin(),S.end());}}
 int N=5*1024;V z(N,A{}),e(N),t(N),v;vector<V>f(R+1,z);vector<vector<array<array<short,L>,7>>>P(R+1);
 for(int r=1;r<=R;r++){aft(f[r-1],e);v=f[r-1];for(auto&x:v)for(auto&y:x)y+=2;P[r].resize(N);
  for(bool last=0;;){double D=0;for(int h=0;h<5;h++)for(int s=0;s<M;s++){A S{};for(int p=0;p<7;p++){A b;b.fill(1e9);for(int m:act[h][s][p]){const A&w=(m>>12?e:v)[h*1024+(m&1023)];if(last){for(int l=0;l<L;l++)if(w[l]<b[l]-1e-9)b[l]=w[l],P[r][h*1024+s][p][l]=m;}else for(int l=0;l<L;l++)b[l]=min(b[l],w[l]);}for(int l=0;l<L;l++)S[l]+=b[l];}
    A&o=t[h*1024+s];for(int l=0;l<L;l++){double n=1+S[l]/7;D=max(D,l==h?0:fabs(n-v[h*1024+s][l]));o[l]=n;}}
   swap(v,t);if(last)break;if(D<1e-11)last=1;}f[r]=v;}
 printf("wall %d opt100 %.4f\n",wall,start(f[R]));fflush(stdout);
 double B=0;vector<double>out(X+1);for(int mode=0;mode<2;mode++){int TT=mode?X:T;vector<V>w(R+1,z);for(auto&x:w[0])x.fill(1);
  for(int b=1;b<=TT;b++){for(int r=min(R,b);r>=max(1,R-(TT-b));r--){aft(w[r-1],e);V&v=w[r];
    for(int h=0;h<5;h++)for(int s=0;s<M;s++){A S{};int B=h*1024;for(int p=0;p<7;p++){if(!mode){A m{};for(int k:act[h][s][p]){const A&y=(k>>12?e:v)[B+(k&1023)];for(int l=0;l<L;l++)m[l]=max(m[l],y[l]);}for(int l=0;l<L;l++)S[l]+=m[l];}
      else for(int l=0;l<L;l++)if(l!=h){int k=P[r][B+s][p][l];S[l]+=(k>>12?e:v)[B+(k&1023)][l];}}
     for(int l=0;l<L;l++)t[B+s][l]=S[l]/7;}swap(v,t);}
   double g=start(w[R]);if(mode)out[b]=g;else if(b==T)B=g;}}
 int k=T;while(k+1<X&&out[k+1]<B)k++;printf("T %d ratio %.4f pieces %.4f\n",T,B/out[T],k-T+log(B/out[k])/log(out[k+1]/out[k]));}
