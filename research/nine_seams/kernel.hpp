#include <algorithm>
#include <cassert>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>
#include <map>
using namespace std;
using U=__uint128_t;
using Mask=uint64_t;
constexpr int ROW=1023;
const string pc="IJLOSTZ";
struct Tile{
    Mask m;
    int r,x;
    U above;
};
vector<Tile> dig[10][7],anypos[7];

U shadow(U m){
    U s=m;
    for(int i=0;i<4;i++)s|=s<<(10<<i);
    return s;
}
void load(const char* file){
    ifstream in(file);
    char p;
    int r,x;
    Mask m;
    while(in>>p>>r>>x>>m){
        int k=pc.find(p);
        anypos[k].push_back({m,r,x,shadow(m)});

        if(__builtin_popcount(m&ROW)==1){
            dig[__builtin_ctz(m&ROW)][k].push_back({m>>10,r,x,shadow(m>>10)});
        }
    }
    assert(anypos[0].size()==17);
}
bool optimistic;
#include "motion.hpp"
