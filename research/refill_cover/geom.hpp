#include <algorithm>
#include <array>
#include <bit>
#include <cassert>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <map>
#include <set>
#include <string>
#include <tuple>
#include <unordered_map>
#include <vector>
using namespace std;
using B=uint64_t;
using M=__uint128_t;
constexpr B F=1023;
const string P="IJLSTZ";
int bc(M m){return popcount(uint64_t(m))+popcount(uint64_t(m>>64));}
M row(int x){return M(F^(1<<x))<<(10*x);}
M need(int h){M m=0;for(int x=0;x<10;x++)if(x!=h)m|=row(x);return m;}
struct Form{int p,x;B bits;};
vector<Form> forms;
void init(){
    // Masks on ordinary rows 1,2,3, anchored at the sole foot x.
    auto add=[](int p,int x,int a,int b=0,int c=0){
        forms.push_back({p,x,B(a)|(B(b)<<10)|(B(c)<<20)});
    };
    for(int i=0;i<10;++i){
        int x=1<<i,l=x>>1,r=x<<1;
        add(0,i,x,x,x);
        if(i<9)add(1,i,x,x|r);
        if(i>=2)add(1,i,7<<(i-2));
        if(i>0)add(2,i,x,x|l);
        if(i<8)add(2,i,7<<i);
        if(i>0)add(3,i,x|l,l);
        if(i>0)add(4,i,x|l,x);
        if(i<9)add(4,i,x|r,x);
        if(i>0&&i<9)add(4,i,l|x|r);
        if(i<9)add(5,i,x|r,r);
    }
    assert(forms.size()==88);
}
B collapse(B b){
    B v=0;
    for(int i=0;b;b>>=10)if((b&F)!=F){v|=(b&F)<<i;i+=10;}
    return v;
}
struct State{B b;int used;};
map<B,int> inputs(){
    map<B,int> ans;
    ifstream f("target/places");
    assert(f.good());
    B orig,b;int m;
    while(f>>orig>>m>>b)ans[b]|=m;
    return ans;
}
