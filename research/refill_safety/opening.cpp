#include<bits/stdc++.h>
#include "drop.h"
map<B,string>res;
void go(B b,int prev,int used,string path){
    if(used==127){
        if(__builtin_popcountll(b)==2 && b<(1<<20))res.emplace((b<<4)+prev,path);
        return;
    }
    B sh=block(b);
    for(int p=0;p<7;p++)if(!(used>>p&1)){
        for(auto [m,x]:ds[p])if(x!=prev&&!(m&sh)){
            B v=clear(b|m);
            go(v,x,used|(1<<p),path+" "+alphabet[p]+to_string(x)+" "+to_string(v));
        }
    }
}
int main(){
#include "target/forms.h"
    for(auto b:zs(0,3,30))go(b,10,1<<3,to_string(b));
    for(auto [k,path]:res)cout<<(k>>4)<<" "<<(k&15)<<" "<<path<<"\n";
}
