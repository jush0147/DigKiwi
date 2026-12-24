// usage: dp k wall T1 T2 ; independent exact DP for the single-row model
#include <bits/stdc++.h>
using namespace std; typedef vector<double> V; typedef vector<uint16_t> P;
const int M=1023,F=1023,R=100; int k,N,H; vector<array<int,2>> tp; vector<vector<pair<int,double>>> nx; V st;
vector<vector<uint16_t>> act; // [(h*M+s)*7+p], bit15 dig
void build(bool wall){ // spawn-orientation cells, rotated to get all four
 vector<vector<pair<int,int>>> sh={{{0,0},{1,0},{2,0},{3,0}},{{0,0},{1,0},{0,1},{1,1}},{{0,0},{1,0},{2,0},{1,1}},{{0,0},{1,0},{1,1},{2,1}},{{1,0},{2,0},{0,1},{1,1}},{{0,0},{1,0},{2,0},{0,1}},{{0,0},{1,0},{2,0},{2,1}}};
 act.resize(10*M*7);
 for(int p=0;p<7;p++){auto c=sh[p]; set<int> low; vector<set<int>> dig(10);
  for(int o=0;o<4;o++){ int mx=99,my=99; for(auto&q:c){q={q.second,-q.first};mx=min(mx,q.first);my=min(my,q.second);} for(auto&q:c){q.first-=mx;q.second-=my;}
   for(int x=-3;x<13;x++)for(int base=0;base<2;base++){ // base=1: lowest cell sits in the garbage hole
    int r0=0,r1=0;bool ok=1;int n0=0,h=0;
    for(auto&q:c){int X=x+q.first,y=q.second-base; bool in=X>=0&&X<10; if((wall||y<=0)&&!in)ok=0; if(!in)continue; if(y==-1){n0++;h=X;} if(y==0)r1|=1<<X;}
    if(!ok)continue; if(base==0)low.insert(r1); else if(n0==1&&r1)dig[h].insert(r1);
   }}
  for(int h=0;h<10;h++)for(int s=0;s<M;s++){set<int>a{s};auto f=[&](int m){return (s|m)==F?0:s|m;};
   for(int m:low)if(!(s&m))a.insert(f(m)); for(int m:dig[h])if(!(s&m))a.insert(f(m)|32768);
   act[(h*M+s)*7+p].assign(a.begin(),a.end());}}
}
V aft(const V&v){V e(N);for(int i=0;i<H;i++)for(auto[j,q]:nx[i])for(int s=0;s<M;s++)e[i*M+s]+=q*v[j*M+s];return e;}
// one extra dig: v=min mean cost; u=secondary (tie) cost, mode 0 first code, -1 min u, +1 max u
void dig1(const V&v0,const V&u0,V&v,V&u,P&pol,int mode){V e=aft(v0),eu=aft(u0);v=v0;for(auto&x:v)x+=2;V t(N);
 for(;;){double d=0;for(int i=0;i<H;i++){int h=tp[i][0];for(int s=0;s<M;s++){double S=0;for(int p=0;p<7;p++){double b=1e9;for(int a:act[(h*M+s)*7+p]){int x=i*M+(a&1023);b=min(b,a>>15?e[x]:v[x]);}S+=b;}t[i*M+s]=1+S/7;d=max(d,fabs(t[i*M+s]-v[i*M+s]));}}swap(v,t);if(d<1e-12)break;}
 pol.assign(N*7,0);u=u0;
 for(int it=0;;it++){double d=0;for(int i=0;i<H;i++){int h=tp[i][0];for(int s=0;s<M;s++){double S=0;for(int p=0;p<7;p++){double b=1e9;auto&A=act[(h*M+s)*7+p];for(int a:A){int x=i*M+(a&1023);b=min(b,a>>15?e[x]:v[x]);}
   double bu=0;int ba=-1;for(int a:A){int x=i*M+(a&1023);if((a>>15?e[x]:v[x])>b+1e-9)continue;double w=a>>15?eu[x]:u[x];if(ba<0||(mode&&mode*(w-bu)>1e-10)){ba=a;bu=w;}}
   S+=bu;pol[(i*M+s)*7+p]=ba;}t[i*M+s]=S/7;d=max(d,fabs(t[i*M+s]-u[i*M+s]));}}swap(u,t);if(d<1e-10||it>3000)break;}
}
double start(const V&w){double z=0;for(int i=0;i<H;i++)z+=st[i]*w[i*M];return z;}
template<class G>double mean(G pick){V w(N),v,t(N);for(int r=1;r<=R;r++){const P&q=pick(r);V e=aft(w);v=w;for(auto&x:v)x+=2;for(;;){double d=0;for(int i=0;i<N;i++){double S=0;int b=i/M*M;for(int p=0;p<7;p++){int a=q[i*7+p];S+=a>>15?e[b+(a&1023)]:v[b+(a&1023)];}t[i]=1+S/7;d=max(d,fabs(t[i]-v[i]));}swap(v,t);if(d<1e-10)break;}w=v;}return start(w);}
template<class G>V cdf(int T,G pick,bool best){vector<V>w(R+1,V(N));w[0].assign(N,1);V out(T+1),t(N);
 for(int b=1;b<=T;b++){for(int r=R;r>=max(1,R-(T-b));r--){if(r>b)continue;V e=r==1?w[0]:aft(w[r-1]);V&v=w[r];
   if(best){for(int i=0;i<H;i++){int h=tp[i][0];for(int s=0;s<M;s++){double S=0;for(int p=0;p<7;p++){double m=0;for(int a:act[(h*M+s)*7+p]){int x=i*M+(a&1023);m=max(m,a>>15?e[x]:v[x]);}S+=m;}t[i*M+s]=S/7;}}}
   else{const P&q=pick(r);for(int i=0;i<N;i++){double S=0;int B=i/M*M;for(int p=0;p<7;p++){int a=q[i*7+p];S+=a>>15?e[B+(a&1023)]:v[B+(a&1023)];}t[i]=S/7;}}
   swap(v,t);} out[b]=start(w[R]);}return out;}
int main(int c,char**a){k=atoi(a[1]);build(atoi(a[2]));int T1=atoi(a[3]),T2=atoi(a[4]);
 auto q=[](int x){return x%9?1./9:1./18;};auto pr=[&](int h,int x){return h==x?0:q(x)/(1-q(h));};
 for(int i=0;i<10;i++)for(int j=0;j<10;j++)if(k==1?i==j:i!=j)tp.push_back({i,j});H=tp.size();N=H*M;nx.resize(H);
 for(int i=0;i<H;i++){int l=tp[i][1];st.push_back(k==1?q(l):q(tp[i][0])*pr(tp[i][0],l));for(int j=0;j<H;j++)if(tp[j][1]!=l&&(k==1||tp[j][0]==l))nx[i].push_back({j,pr(l,tp[j][1])});}
 vector<V>f(R+1,V(N));vector<P>fp(R+1);V z(N),u;for(int r=1;r<=R;r++)dig1(f[r-1],z,f[r],u,fp[r],0);
 double opt=start(f[R]);printf("k%d wall%s rate %.5f opt100 %.4f\n",k,a[2],f[R][0]-f[R-1][0],opt);
 auto fin=[&](int r)->const P&{return fp[r];};auto sta=[&](int)->const P&{return fp[60];};
 printf("stationary policy over 100 digs: +%.4f\n",mean(sta)-opt);fflush(stdout);
 V hh=f[60];for(auto&x:hh)x-=f[60][0];
 for(int mode:{-1,0,1}){vector<V>v(10,V(N)),uu(10,V(N));vector<P>pp(10);uu[0]=hh;for(int r=1;r<=9;r++)dig1(v[r-1],uu[r-1],v[r],uu[r],pp[r],mode);
  printf("hard cut tie %+d: +%.4f\n",mode,mean([&](int r)->const P&{return r<=1?fp[r]:pp[min(r,9-(R-r)%9)];})-opt);fflush(stdout);}
 int X=T1+6;V B=cdf(T1,fin,1),A=cdf(X,fin,0),S=cdf(X,sta,0);
 for(int T:{T1,T2})for(auto*Q:{&S,&A}){V&C=*Q;int t=T;while(t+1<X&&C[t+1]<B[T])t++;double d=t-T+log(B[T]/C[t])/log(C[t+1]/C[t]);printf("T%d %s P0 %.4e best %.4e ratio %.4f pieces %.4f\n",T,Q==&S?"stationary":"finite    ",C[T],B[T],B[T]/C[T],d);}
 // Prop 3: one-step variance of V(S') versus total variance of remaining locks, r=50
 if(k==1){int r=50;vector<V>m2(r+1,V(N));V Vr; // variance of N under fp
  for(int g=1;g<=r;g++){V e(N),v(N,20.),t(N);/* second moment about mean via var recursion*/V ev=aft(m2[g-1]),e1=aft(f[g-1]);V e2(N);{V sq=f[g-1];for(auto&x:sq)x*=x;e2=aft(sq);}
   for(;;){double d=0;for(int i=0;i<N;i++){int b=i/M*M;double s1=0,s2=0;for(int p=0;p<7;p++){int a=fp[g][i*7+p],x=b+(a&1023);double m=a>>15?e1[x]:f[g][x];s1+=m;s2+=a>>15?ev[x]+e2[x]:v[x]+m*m;}s1/=7;t[i]=s2/7-s1*s1;d=max(d,fabs(t[i]-v[i]));}swap(v,t);if(d<1e-9)break;}m2[g]=v;}
  V e1=aft(f[r-1]),ev=aft(m2[r-1]),sq=f[r-1];for(auto&x:sq)x*=x;V e2=aft(sq);
  // piece-level values: Q(i,s,p)=min over actions; Var over (next hole, next piece)
  auto pv=[&](int g){V o(N);V e=aft(f[g-1]);for(int i=0;i<N;i++){double s2=0;for(int p=0;p<7;p++){int a=fp[g][i*7+p],x=i/M*M+(a&1023);double m=1+(a>>15?e[x]:f[g][x]);s2+=m*m;}o[i]=s2/7;}return o;};
  V q0=pv(r),q1=aft(pv(r-1));long n=0,bad=0,badgain=0;double ex=0;string es;
  for(int i=0;i<N;i++)for(int p=0;p<7;p++){int o=fp[r][i*7+p];auto g=[&](int a){int x=i/M*M+(a&1023);bool D=a>>15;double m=D?e1[x]:f[r][x];double one=(D?q1[x]:q0[x])-m*m;double tot=D?ev[x]+e2[x]-m*m:m2[r][x];return array<double,3>{m,one,tot};};auto O=g(o);
   for(int a:act[i*7+p])if(a!=o){auto A=g(a);double d=A[0]-O[0];if(d>.1)continue;n++;double x=A[1]-O[1],y=A[2]-O[2];if(x*y<0)bad++;bool c1=d<.5*x,c2=d<.5*y;if(c1!=c2)badgain++;if(fabs(x-y)>ex){ex=fabs(x-y);char s[200];sprintf(s,"hole %d mask %d piece %d: dmean %.4f donestep %.4f dtotal %.4f",i/M,i%M,p,d,x,y);es=s;}}}
  printf("prop3 pairs with dmean<0.1: %ld; variance sign differs %ld; decision (theta=1) differs %ld; widest: %s\n",n,bad,badgain,es.c_str());}
}
