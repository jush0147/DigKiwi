// Instrument the fixed #69 controller. The old search's second command only
// breaks otherwise identical ties. It cannot change the selected first move.
#include "../overlap/plan.cpp"
#include <cstring>

struct Input {
    U board=0;
    int z=0,hold=7,g=0;
    uint8_t q[6],holes[9];
};
struct Result {
    int first=-1,second=-1,work=0,hit=0,prev=0,read=0;
};
struct Shape {
    U b;
    int cost;
    uint8_t height,cmd,dig;
};
struct Bucket {
    U board;
    int piece,hole,count,generation;
    Shape child[36];
};
constexpr int SLOTS=2048;
static Bucket tab[SLOTS];
static int generation=0;

// The tag excludes the rest of the hole queue, the incoming Hold, absolute
// garbage height and the origin of this path. Never store those fields.
static inline unsigned slot(U board, int p, int h) {
    uint64_t x=uint64_t(board)^((uint64_t(board>>64)*0xd1b54a32d192ed03ULL));
    x^=(p+7*h)*0xbf58476d1ce4e5b9ULL;
    return (x*0x9e3779b97f4a7c15ULL)>>53;
}
static inline const Bucket& transitions(const Position& s,int p,int h,Result& r,
                                        bool carry){
    Bucket& bucket=tab[slot(s.board,p,h)];
    if((bucket.generation==generation || (carry && bucket.generation==generation-1)) &&
            bucket.board==s.board && bucket.piece==p && bucket.hole==h) {
        r.hit+=anypos[p].size();
        if(bucket.generation!=generation)r.prev+=anypos[p].size();
        bucket.generation=generation;
        return bucket;
    }
    bucket.generation=generation;
    bucket.board=s.board;bucket.piece=p;bucket.hole=h;bucket.count=0;
    for(const Tile& t:anypos[p]){
        Position v;
        if(!add(s,h,7,0,t,v))continue;
        bool dig=v.digs!=s.digs;
        Shape& a=bucket.child[bucket.count++];
        a.b=v.board;
        a.height=v.height;
        a.dig=dig;
        a.cmd=t.r*10+t.x;
        // Blockage for a dig must be scored after reading the next hole.
        a.cost=v.score+(dig?0:blocked(v,h));
    }
    return bucket;
}
// mode 0 regenerates all candidates, 1 permits identity within a search,
// 2 also reuses transitions requested during the immediately previous search.
template<int mode> Result solve(const Input& a,int depth,int g){
    ++generation;
    Result result;
    Position beam[MAXW];
    beam[0]={a.board,a.z,a.hold,0,-1,0};
    int n=1,best=-1;
    constexpr int W=56;
    static Position tmp[W*80];
    assert(a.g>=g && g>=1 && depth>=1 && depth<=5);
    for(int t=0;t<depth;t++){
        int k=0;
        bool terminal=false;
        Position win{};
        for(int i=0;i<n;i++){
            const auto& s=beam[i];
            int cur=a.q[t+(s.held!=7 && a.hold==7)],d=s.digs;
            int h=a.holes[d];
            result.read=max(result.read,d+1);
            for(int sw=0;sw<2;sw++){
                int p=sw?(s.held==7?a.q[t+1]:s.held):cur;
                if(sw && p==cur && s.held!=7)continue;
                int held=sw?cur:s.held;
                result.work+=anypos[p].size();
                auto visit=[&](Position v,int c){
                    int key=c+40*sw;
                    v.first=t==0?100*key+99:t==1?(s.first/100)*100+key:s.first;
                    if(v.digs==g){
                        if(!terminal || v<win)win=v;
                        terminal=true;
                        return;
                    }
                    result.read=max(result.read,v.digs+1);
                    if(mode==0 || v.digs!=d)v.score+=blocked(v,a.holes[v.digs]);
                    v.score-=86*v.digs;
                    tmp[k++]=v;
                };
                if constexpr(mode==0){
                    for(auto& tile:anypos[p]){
                        Position v;
                        if(add(s,h,held,0,tile,v))visit(v,tile.r*10+tile.x);
                    }
                } else {
                    auto& lst=transitions(s,p,h,result,mode==2);
                    for(int j=0;j<lst.count;j++){
                        const auto& x=lst.child[j];
                        visit(Position{x.b,x.height,held,d+x.dig,0,x.cost+holdcost[held]},x.cmd);
                    }
                }
            }
        }
        if(terminal){best=win.first;break;}
        if(!k)break;
        n=0;
        for(int start=0;start<k && n<W;){
            int end=min(k,start+W+8);
            if(end<k)nth_element(tmp+start,tmp+end,tmp+k);
            sort(tmp+start,tmp+end);
            for(int j=start;j<end && n<W;j++){
                const auto& v=tmp[j];
                if(n && beam[n-1].board==v.board && beam[n-1].digs==v.digs &&
                           beam[n-1].held==v.held)continue;
                beam[n++]=v;
            }
            start=end;
        }
        best=beam[0].first;
    }
    if(best!=-1){
        result.first=best/100;
        result.second=best%100;
        if(result.second==99)result.second=-1;
    }
    return result;
}
