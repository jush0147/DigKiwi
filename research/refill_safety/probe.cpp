// Exploratory straight-drop filter. This never certifies impossibility.
#include <bits/stdc++.h>
#include "drop.h"
long long n=0,np=0,nt=0,nu=0;
void search(B b,int prev,int id,B v0,int a,int x,B b1,int p,int y,int q,int k,int u){
    int sh=block(b)&full;
    int filter=full&~(sh|sh>>1|sh<<1|1|512|1<<prev);
    if(!filter)return;
    n++;
    auto P=zs(b,O,60);
    for(int h=1;h<9;h++)if(filter>>h&1){
        np++;
        W rows[9][3]={},supp[9]={},doublez=0,total=0;
        int i=0;
        for(auto v:P){
            B occ=block(v);
            int j=0;
            for(auto [m,c]:ds[T])if(c==h&&!(m&occ)){
                W z=end2(clear(v|m),k,u,h);
                rows[i][j++]=z;
                supp[i]|=z;
            }
            doublez|=total&supp[i];total|=supp[i];i++;
        }
        for(int t=0;t<i;t++){
            W missing=supp[t]&~doublez;
            bool many=true,need=true;
            for(int j=0;j<3;j++){
                W rest=rows[t][(j+1)%3]|rows[t][(j+2)%3];
                if(!(supp[t]&~rest))many=false;
                if(!(missing&~rest))need=false;
            }
            nt+=many;
            if(!many)continue;
            nu+=need;
            cout<<id<<" "<<alphabet[a]<<alphabet[p]<<alphabet[q]<<"OT"<<alphabet[k]<<alphabet[u]<<" "<<x<<y<<h<<" "<<v0<<" "<<b1<<" "<<b<<" "<<P[t]<<" ";
            for(int j=0;j<100;j++)if(missing>>j&1)cout<<j<<",";
            cout<<"\n";
        }
    }
}
int main(){
#include "target/forms.h"
    B start;
    int prev,id;
    vector<int> ps={0,1,2,4,6};
    while(cin>>id>>prev>>start){
        for(int a:ps)for(B z:zs(start,a,40)){
            if(__builtin_popcount(block(z)&full)>7)continue;
            for(int p:ps)if(p!=a)for(auto [m,x]:ds[p])if(x!=prev&&!(m&block(z))){
                B b1=clear(z|m);
                for(int q:ps)if(q!=a&&q!=p)for(auto [r,y]:ds[q])if(y!=x&&!(r&block(b1))){
                    B b=clear(b1|r);
                    for(int k:ps)if(k!=a&&k!=p&&k!=q)
                        search(b,y,id,z,a,x,b1,p,y,q,k,13-a-p-q-k);
                }
            }
        }
    }
    cerr<<"DD orders passing shadow "<<n<<" triples "<<np<<" multi "<<nt<<" forced "<<nu<<"\n";
}
