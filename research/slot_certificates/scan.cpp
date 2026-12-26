// Candidate generator only. Drop straight down on every move after a fixed trigger.
// Visit all 5-hole continuations sharing a first hole, and all new-hole scenarios.
// The first response is NOT tied across r here. Never use this as final evidence.
#include <bits/stdc++.h>
using namespace std;
using U=__uint128_t;
const int F=1023;
const string names="IJLOSTZ";
struct Tile{U mask,shadow; int foot;};
vector<Tile> digs[7][10],prep[7];
void add(int p,U v){
    U s=0;
    for(U t=v;t;t=(t<<10)&((U(1)<<90)-1))s|=t;
    int f=v&F;
    prep[p].push_back({v,s,f});
    if(!(f&(f-1)))digs[p][__builtin_ctz(f)].push_back({v>>10,s>>10,f});
}
U compact(U b){
    U r=0;int i=0;
    while(b){
        if((b&F)!=F){r|=(b&F)<<i;i+=10;}
        b>>=10;
    }
    return r;
}
int openholes(U b,int p){
    int r=0;int avail=F&~int(b);
    for(int v=avail;v;v&=v-1){
        int j=__builtin_ctz(v);
        for(auto &t:digs[p][j])if(!(b&t.shadow)){r|=1<<j;break;}
    }
    return r;
}
template<class Fn> void land(U b,int p,Fn fn){
    for(auto &t:prep[p]){
        U a=t.shadow,m=t.mask;
        int y=0;
        while(b&a){
            y++; a<<=10; m<<=10;
        }
        if((m>>90)==0){
            // With a singleton bottom cell over the garbage hole it would fall in.
            int avoid=y||__builtin_popcount(t.foot)>1?0:t.foot;
            fn(compact(b|m),F^avoid);
        }
    }
}
struct Cover{
    // r represented by piece bits. Slots 0..5 plus 6 (no preparation).
    unsigned char hits[7][10][7];
    void mark(int j,int q,int xs,int rs){
        for(;xs;xs&=xs-1)hits[j][__builtin_ctz(xs)][q]|=rs;
    }
};
Cover all[10000];
int qs[7],nq,tail[7],tape[5];
void finish(Cover &a,U b,int hold,int last,int j,int q){
    const int newx=F^(1<<last);
    if(j==6){
        for(int k=0;k<nq;k++){
            int u=qs[k];
            a.mark(6,u,newx&(openholes(b,hold)|openholes(b,u)),tail[u]);
            for(int use=0;use<=int(hold!=u);use++){
                land(b,use?hold:u,[&](U c,int eligible){
                    int e=newx&eligible&~int(c);
                    if(e==0)return;
                    int h=openholes(c,use?u:hold);
                    a.mark(5,u,e&h,tail[u]);
                    e&=~h;
                    if(e)for(int rs=tail[u];rs;rs&=rs-1){
                        int r=__builtin_ctz(rs);
                        a.mark(5,u,e&openholes(c,r),1<<r);
                    }
                });
            }
        }
    }else{
        int e=newx&~int(b);
        int h=openholes(b,hold);
        a.mark(j,q,e&h,tail[q]);
        e&=~h;
        if(e)for(int rs=tail[q];rs;rs&=rs-1){
            int r=__builtin_ctz(rs);
            a.mark(j,q,e&openholes(b,r),1<<r);
        }
    }
}
// At depth d the next old hole is drawn from allowed. A preparation must use the
// same next hole for its support test and the immediate subsequent dig.
void walk(U b,int hold,int d,int allowed,int code,int j){
    int i=d+(j!=6);
    for(int k=0;k<(i==5?nq:1);k++){
        int p=i==5?qs[k]:tape[i];
        for(int swap=0;swap<=int(p!=hold);swap++){
            int use=swap?hold:p, carry=swap?p:hold;
            if(j==6)land(b,use,[&](U c,int ok){
                int avail=allowed&ok&~int(c);
                if(avail)walk(c,carry,d,avail,code,d);
            });
            for(int cand=allowed&~int(b);cand;cand&=cand-1){
                int x=__builtin_ctz(cand);
                for(auto &t:digs[use][x])if(!(t.shadow&b)){
                    U c=compact(b|t.mask);
                    int next=d==0?code:code*10+x;
                    if(d==4)finish(all[next],c,carry,x,j,p);
                    else walk(c,carry,d+1,F^(1<<x),next,j);
                }
            }
        }
    }
}
int main(){
#include "target/minos.h"
    string id,s,t,q;
    int h;
    unsigned long long b;
    while(cin>>id>>s>>b>>t>>q){
        int hold=names.find(t[0]);
        h=s[0]-'0';
        nq=q.size();
        for(int j=0;j<nq;j++){
            int u=qs[j]=names.find(q[j]);tail[u]=0;
            if(nq==1)tail[u]=127;
            else for(char v:q)if(v!=q[j])tail[u]|=1<<names.find(v);
        }
        for(int j=0;j<5;j++)tape[j]=names.find(t[j+1]);
        memset(all,0,sizeof all);
        walk(b,hold,0,1<<h,0,6);
        int counts[7]={};
        for(int i=0;i<10000;i++){
            auto &a=all[i];
            int req[64]={},pos=0;
            for(int x=0;x<10;x++)for(int k=0;k<nq;k++){
                int u=qs[k],mask=0;
                for(int j=0;j<6;j++)mask|=a.hits[j][x][u];
                if(mask|a.hits[6][x][u])pos++;
                for(int rest=mask&~a.hits[6][x][u];rest;rest&=rest-1){
                    int m=0;
                    for(int j=0;j<6;j++)if((rest&-rest)&a.hits[j][x][u])m|=1<<j;
                    req[m]++;
                }
            }
            if(!pos)continue;
            int n=6;
            for(int j=0;j<64;j++)if(__builtin_popcount(j)<n){
                bool ok=true;
                for(int k=1;k<64;k++)if(req[k]&&!(k&j)){ok=false;break;}
                if(ok)n=__builtin_popcount(j);
            }
            counts[n]++;
            if(n>=3){
                cout<<id<<" "<<h<<setw(4)<<setfill('0')<<i<<" "<<n<<" "<<pos;
                for(int j=0;j<64;j++)if(req[j])cout<<" "<<j<<"x"<<req[j];
                cout<<'\n';
            }
        }
        cerr<<id; for(auto n:counts)cerr<<" "<<n;cerr<<endl;
        cout<<flush;
    }
}
