// independent re-implementation: actions derived from tetromino geometry
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#define F 1023
typedef unsigned short u16;
int nt,tup[90][2],nn[90],nj[90][10];double np_[90][10],st[90];
u16 act[10][1023][7][40];int na[10][1023][7];
double q(int c){return c==0||c==9?1/18.:1/9.;}
int R=100,n,WALL=1;
void build(int k){
 const char*sh[7]={"XXXX/....","XX/XX","XXX/.X.",".XX/XX.","XX./.XX","XXX/X..","XXX/..X"};
 nt=0;for(int a=0;a<10;a++)for(int b=0;b<10;b++)if(k==1?a==b:a!=b){tup[nt][0]=a;tup[nt][1]=b;st[nt++]=k==1?q(a):q(a)*q(b)/(1-q(a));}
 for(int i=0;i<nt;i++){nn[i]=0;int l=tup[i][1];for(int c=0;c<10;c++)if(c!=l){int a=k==1?c:l;for(int j=0;j<nt;j++)if(tup[j][0]==a&&tup[j][1]==c){nj[i][nn[i]]=j;np_[i][nn[i]++]=q(c)/(1-q(l));}}}
 static unsigned char seen[2048];
 for(int p=0;p<7;p++){int x[4],y[4],m=0,r=0,c=0;for(const char*s=sh[p];*s;s++){if(*s=='/'){r++;c=0;continue;}if(*s=='X'){x[m]=c;y[m++]=r;}c++;}
  int low[80],nl=0,dig[10][8],nd[10]={0};
  for(int o=0;o<4;o++){int mx=9,my=9;for(int i=0;i<4;i++){int t=x[i];x[i]=-y[i];y[i]=t;}for(int i=0;i<4;i++){if(x[i]<mx)mx=x[i];if(y[i]<my)my=y[i];}
   int b0=0,b1=0;for(int i=0;i<4;i++){x[i]-=mx;y[i]-=my;if(y[i]==0)b0|=1<<x[i];if(y[i]==1)b1|=1<<x[i];}
   int w=0;for(int i=0;i<4;i++)if(x[i]>w)w=x[i];
   for(int c=-3;c<10;c++){int B0=c<0?b0>>-c:b0<<c;if(c<0&&((B0<<-c)!=b0))continue;if(B0>F)continue; // bottom-row cells only for placement on row
     if(WALL?(c>=0&&c+w<10):1)low[nl++]=B0;
     if((WALL?(c>=0&&c+w<10):(c<0?1:(b1<<c)<=F))&&!(b0&(b0-1))){int h=__builtin_ctz(b0)+c;if(c<0&&((b1>>-c)<<-c)!=b1)continue;dig[h][nd[h]++]=c<0?b1>>-c:b1<<c;}}
  }
  for(int h=0;h<10;h++)for(int s=0;s<1023;s++){memset(seen,0,2048);int*N=&na[h][s][p];*N=0;
   #define AD(v) if(!seen[v]){seen[v]=1;act[h][s][p][(*N)++]=v;}
   AD(s);for(int i=0;i<nl;i++)if(!(s&low[i])){int t=s|low[i];if(t==F)t=0;AD(t);}
   for(int i=0;i<nd[h];i++)if(!(s&dig[h][i])){int t=s|dig[h][i];if(t==F)t=0;AD(t|1024);}}
  if(getenv("SORT"))for(int h=0;h<10;h++)for(int s=0;s<1023;s++){u16*A=act[h][s][p];int N=na[h][s][p];for(int i=1;i<N;i++)for(int j=i;j&&A[j]>A[j-1];j--){u16 t=A[j];A[j]=A[j-1];A[j-1]=t;}}
 }}
void after(double*v,double*e){memset(e,0,n*8);for(int i=0;i<nt;i++)for(int m=0;m<nn[i];m++){double*a=e+i*1023,*b=v+nj[i][m]*1023,p=np_[i][m];for(int s=0;s<1023;s++)a[s]+=p*b[s];}}
// solve one dig level, min expected locks, end via e
void level(double*e,double*v,u16*pol){for(int i=0;i<nt;i++){int h=tup[i][0];double*V=v+i*1023,*E=e+i*1023;
  for(int s=0;s<1023;s++)V[s]=E[s]+3;
  for(int it=0;it<2000;it++){double d=0;for(int s=1022;s>=0;s--){double S=0;for(int p=0;p<7;p++){double b=1e99;u16 ba=0;u16*A=act[h][s][p];for(int a=na[h][s][p];a--;){double z=A[a]&1024?E[A[a]&1023]:V[A[a]];if(z<b-1e-12){b=z;ba=A[a];}}S+=b;if(pol)pol[(i*1023+s)*7+p]=ba;}
    S=1+S/7;d=fmax(d,fabs(S-V[s]));V[s]=S;}if(d<1e-11)break;}}}
void evalp(double*e,double*v,u16*pol){for(int i=0;i<nt;i++){double*V=v+i*1023,*E=e+i*1023;for(int s=0;s<1023;s++)V[s]=E[s]+3;
  for(int it=0;it<5000;it++){double d=0;for(int s=1022;s>=0;s--){double S=0;u16*P=pol+(i*1023+s)*7;for(int p=0;p<7;p++)S+=P[p]&1024?E[P[p]&1023]:V[P[p]];S=1+S/7;d=fmax(d,fabs(S-V[s]));V[s]=S;}if(d<1e-11)break;}}}
double start(double*v){double z=0;for(int i=0;i<nt;i++)z+=st[i]*v[i*1023];return z;}
double*D(size_t m){return calloc(m,8);}
void law(u16**pol,int T,double*cdf,int pst){double*x=D((size_t)(R+1)*n),*y=D((size_t)(R+1)*n),*b=D(n);double done=0;cdf[0]=0;for(int i=0;i<nt;i++)x[(size_t)R*n+i*1023]=st[i];
 for(int t=1;t<=T;t++){memset(y,0,(size_t)(R+1)*n*8);for(int r=1;r<=R;r++){if(R-r>t)continue;memset(b,0,n*8);u16*P=pol[pst?60:r];double*X=x+(size_t)r*n,*Y=y+(size_t)r*n;
   for(int i=0;i<n;i++){double m=X[i]/7;if(m==0)continue;int B=i/1023*1023;for(int p=0;p<7;p++){int a=P[i*7+p];if(a&1024)b[B+(a&1023)]+=m;else Y[B+a]+=m;}}
   if(r==1){for(int i=0;i<n;i++)done+=b[i];continue;}
   Y-=n;for(int i=0;i<nt;i++)for(int m=0;m<nn[i];m++){double*q=Y+nj[i][m]*1023,*c=b+i*1023,w=np_[i][m];for(int s=0;s<1023;s++)q[s]+=w*c[s];}}
  double*z=x;x=y;y=z;cdf[t]=done;}free(x);free(y);free(b);}
void best(int T,double*out){double*w=D((size_t)(R+1)*n),*e=D(n),*o=D(n);for(int i=0;i<n;i++)w[i]=1;
 for(int b=1;b<=T;b++){for(int r=b<R?b:R;r>=1;r--){ // descending: w[r-1] is still old
   if(T-b<R-r)continue; // level unreachable from start in the remaining time
   if(r==1)memcpy(e,w,n*8);else after(w+(size_t)(r-1)*n,e);double*W=w+(size_t)r*n;
   for(int i=0;i<nt;i++){int h=tup[i][0];double*V=W+i*1023,*E=e+i*1023;for(int s=0;s<1023;s++){double S=0;for(int p=0;p<7;p++){double m=0;u16*A=act[h][s][p];for(int a=na[h][s][p];a--;){double z=A[a]&1024?E[A[a]&1023]:V[A[a]];if(z>m)m=z;}S+=m;}o[i*1023+s]=S/7;}}
   memcpy(W,o,n*8);}
  if(b>=T-0)out[b]=start(w+(size_t)R*n);}free(w);free(e);free(o);}
int main(int c,char**v){int k=atoi(v[1]);int mode=atoi(v[2]);if(getenv("WALL"))WALL=atoi(getenv("WALL"));build(k);n=nt*1023;double*V[101],*e=D(n);u16*P[101];V[0]=D(n);P[0]=0;
 for(int r=1;r<=R;r++){V[r]=D(n);P[r]=malloc(n*14);after(V[r-1],e);level(r==1?V[0]:e,V[r],P[r]);}
 printf("k=%d optimum %.4f rate %.5f\n",k,start(V[R]),(start(V[60])-start(V[50]))/10);fflush(stdout);
 if(mode==1){double*w=D(n),*u=D(n);
  #define RUN(name,sel) {memset(w,0,n*8);for(int r=1;r<=R;r++){after(w,e);evalp(r==1?w:e,u,sel);double*t=w;w=u;u=t;}printf("%-34s +%.6f\n",name,start(w)-start(V[R]));fflush(stdout);}
  #define LEFT(r) ((r)<=R%9?(r):((r)-R%9-1)%9+1)
  RUN("stationary",P[60]) RUN("roll4",P[r<4?r:4]) RUN("roll9",P[r<9?r:9]) RUN("block9 ignore",P[LEFT(r)])
  double*g=D(n);u16*Q[10],*L[10];for(int i=1;i<10;i++){Q[i]=malloc(n*14);L[i]=malloc(n*14);}
  double*a=D(n),*b=D(n);
  #define WIN(end,O) {memcpy(a,end,n*8);for(int i=1;i<10;i++){after(a,e);level(e,b,O[i]);double*t=a;a=b;b=t;}}
  for(int z=0;z<2;z++){for(int i=0;i<n;i++)g[i]=(z?-1e-7:1e-7)*(V[60][i]-V[60][0]);WIN(g,Q) RUN(z?"block9 ignore, worst ties":"block9 ignore, best ties",r<=R%9?P[r]:Q[LEFT(r)])}
  WIN(V[1],L) WIN(V[60],Q)
  RUN("exit h (row-free)",r<=R%9?P[r]:Q[LEFT(r)]) RUN("exit h + true last seam",r<=R%9?P[r]:r<=R%9+9?L[LEFT(r)]:Q[LEFT(r)])
  const char*nm[]={"cells","blocked","cells+blocked","cells+blocked+gaps","gaps only","blocked+gaps","cells+gaps"};
  for(int f=0;f<7;f++){double s[2000]={0},m[2000]={0};int*C=malloc(n*4);for(int i=0;i<n;i++){int z=i%1023,*t=tup[i/1023];int fill=__builtin_popcount(z),sh=(z>>t[0]&1)+(k>1?2*(z>>t[1]&1):0),g=0,in=0;for(int x=0;x<10;x++){int o=!(z>>x&1);if(o&&!in)g++;in=o;}
     int U0=f==0||f==2||f==3||f==6,U1=f==1||f==2||f==3||f==5,U2=f>=3;C[i]=(U0?fill:0)+11*(U1?sh:0)+44*(U2?g:0);s[C[i]]+=V[60][i];m[C[i]]++;}
   int cnt=0;for(int i=0;i<2000;i++)cnt+=m[i]>0;for(int i=0;i<n;i++)g[i]=s[C[i]]/m[C[i]];WIN(g,Q) char B[60];sprintf(B,"exit %s (%d)",nm[f],cnt);RUN(B,r<=R%9?P[r]:Q[LEFT(r)])}
 } else {int Tm=atoi(v[3]);double*A=D(400),*B=D(400);law(P,Tm,A,0);law(P,Tm,B,1);for(int t=140;t<=Tm;t++)printf("T%d finite-mean-opt %.6e stationary %.6e\n",t,A[t],B[t]);fflush(stdout);
  for(int i=4;i<c;i++){int t=atoi(v[i]);double*o=D(400);best(t,o);printf("BEST T%d %.6e\n",t,o[t]);fflush(stdout);}}
}
