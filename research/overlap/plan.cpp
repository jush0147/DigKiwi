// Five locks, hard drops, first-hit extraction for all visible prefixes.
// Only public data enters the interface. No source state, seeds or samples.
#include "../nine_seams/kernel.hpp"
#include <array>
#include <tuple>
constexpr int H=5;
constexpr int MAXW=128;
struct Position {
    U board;
    int height, held, digs, first, score;
    bool operator<(const Position& o) const {
        return tie(score,board,held,digs,first)<tie(o.score,o.board,o.held,o.digs,o.first);
    }
};
static int rowcost[1024], holdcost[]={-12,0,0,8,6,-3,6,0};
extern "C" void setup(){
    load("target/shapes");
    read_poses("target/shapes");
    for(int i=0;i<=ROW;i++)
        rowcost[i]=5*__builtin_popcount((i^(i>>1))&511)+3*__builtin_popcount(i);
}
// 0..8 ordinary rows retained after line clears. Upper bound 8 rows
// keeps even an all-at-once refill below every spawn and rotation.
inline bool add(const Position& st,int h,int held,int first,const Tile& t,
                Position& v){
    int y=st.height;
    U a=st.board;
    while(y>0 && !(a>>(10*(y-1))&t.m))--y;
    bool dug=y==0 && (t.m&ROW)==(1u<<h) && !(a&(t.m>>10));
    U s=a|(dug? U(t.m>>10): U(t.m)<<(y*10));
    int z=0, val=holdcost[held];
    U b=0;
    unsigned below=ROW;
    while(s){
        unsigned m=s&ROW;
        s>>=10;
        if(m==ROW)continue;
        if(z==8)return false;
        b|=U(m)<<(z*10);
        val+=rowcost[m]+50*__builtin_popcount(m&~below);
        below=m;
        ++z;
    }
    v={b,z,held,st.digs+dug,first,val+7*z};
    return true;
}
inline int blocked(const Position& x,int h){
    int mask=1<<h, cost=0;
    for(U s=x.board;s;s>>=10)
        if(s&mask)cost+=16+4*(10-__builtin_popcount(unsigned(s)&ROW));
    return cost;
}
// out[h-1] = first key code for goal h, out[9+h-1] = hit depth or 0.
// An unset goal uses the last nonempty layer's best continuing node.
extern "C" int plan(const uint16_t *rows,int height,int held,const uint8_t *q,
                    const uint8_t *holes,int g,int width,int *out){
    assert(1<=width && width<=MAXW && g>=1 && g<=9 && height<=8);
    U b=0;
    for(int i=0;i<height;i++)b|=U(rows[i])<<(10*i);
    array<Position,MAXW> beam;
    beam[0]={b,height,held,0,-1,0};
    Position hit[10]{};
    int when[10]={},work[H+1]={};
    int n=1,backup=-1,nodes=0;
    static Position tmp[MAXW*80];
    for(int t=0;t<H;t++){
        int k=0;
        for(int i=0;i<n;i++){
            const auto& s=beam[i];
            int cur=q[t+(s.held!=7 && held==7)];
            for(int sw=0;sw<2;sw++){
                int p=sw?(s.held==7?q[t+1]:s.held):cur;
                if(sw && p==cur && s.held!=7)continue;
                for(const Tile& tile:anypos[p]){
                    int cmd=sw*40+tile.r*10+tile.x;
                    Position v;
                    ++nodes;
                    if(!add(s,holes[s.digs],sw?cur:s.held,t?s.first:cmd,tile,v))continue;
                    int d=v.digs;
                    if(d>s.digs && (!when[d] || (when[d]==t+1 && v<hit[d]))){
                        when[d]=t+1;
                        hit[d]=v;
                    }
                    if(d==g)continue;
                    v.score+=blocked(v,holes[d])-86*d;
                    tmp[k++]=v;
                }
            }
        }
        work[t+1]=nodes;
        if(!k)break;
        // Keep the best W unique states. Fill from sorted chunks as necessary.
        n=0;
        for(int start=0;start<k && n<width;){
            int end=min(k,start+width+8);
            if(end<k)nth_element(tmp+start,tmp+end,tmp+k);
            sort(tmp+start,tmp+end);
            for(int j=start;j<end && n<width;j++){
                const Position& v=tmp[j];
                if(n && beam[n-1].board==v.board && beam[n-1].digs==v.digs &&
                        beam[n-1].held==v.held)continue;
                beam[n++]=v;
            }
            start=end;
        }
        backup=beam[0].first;
    }
    for(int d=1;d<=g;d++){
        out[d-1]=when[d]?hit[d].first:backup;
        out[9+d-1]=when[d];
        out[18+d-1]=when[d]?work[when[d]]:nodes;
    }
    return nodes;
}
// Keys for rotation at spawn, horizontal shift and hard drop.
extern "C" int dx_for(int p,int r,int x){
    return x-pieces[p].rot[r].left-pieces[p].x;
}
