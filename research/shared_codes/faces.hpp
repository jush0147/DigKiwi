// Deterministic constructive search. Table validity is checked separately in Python.
#include <algorithm>
#include <array>
#include <bit>
#include <cassert>
#include <iostream>
#include <random>
#include <sstream>
#include <vector>
using namespace std;
using M=__uint128_t;
const M ONE=1;
int pc(M x){return popcount(uint64_t(x))+popcount(uint64_t(x>>64));}
int first(M x){return uint64_t(x)?countr_zero(uint64_t(x)):64+countr_zero(uint64_t(x>>64));}
using L=vector<int>;
using Table=vector<M>;
M full;
struct Row{vector<M> f;array<M,100> adj{};int degree=0;};
Row rows[2000];
L order;
mt19937_64 rng(42);
M extend(int i,M g){
    M r=0;
    for(auto v:rows[i].f)if((g&v)==g)r|=v;
    return r;
}
void input(){
    for(int i=0;i<100;++i)if(i%11)full|=ONE<<i;
    string line;
    while(getline(cin,line)){
        istringstream s(line);
        int i;s>>i;
        order.push_back(i);
        Row& r=rows[i];
        for(string a;s>>a;){
            M x=0;
            for(auto c:a)x=x*16+(c<='9'?c-'0':c-'a'+10);
            r.f.push_back(x);
        }
        for(int j=0;j<100;++j)if(j%11){
            r.adj[j]=full^extend(i,ONE<<j);
            r.degree+=pc(r.adj[j]);
        }
    }
    assert(order.size()==234);
}
