// Can a supported placement be approached from above the cap?
// The entire empty sky is free. Undo shifts, unit falls and ordered kicks.
struct Pose{int w,n,id;unsigned m[4];} P[7][4];
struct Back{int from;vector<pair<int,int>> kick;};
vector<Back> backs[7][4];
#include "rules.h"
template<class R> bool reachable(const R *rows,int n,int hole,const Shape &f,int target,bool partial=false){
    const int p=f.p;
    struct Pos{int r,y,x;};
    Pos queue[1024];
    int next=0;
    unsigned short seen[24][4]{};
    auto fit=[&](int r,int y,int x){
        auto &rot=P[p][r];
        if(y< -1||x<0||x>=rot.w)return false;
        for(int j=0;j<rot.n&&y+j<n;j++){
            unsigned b=y+j<0?full^(1u<<hole):rows[y+j];
            if(b&(rot.m[j]<<x))return false;
        }
        return true;
    };
    auto push=[&](int r,int y,int x){
        if(!fit(r,y,x))return false;
        if(y>=n)return true;
        auto &b=seen[y+1][r];
        if(!(b>>x&1)){b|=1<<x;queue[next++]={r,y,x};}
        return false;
    };
    assert(n<=20);
    for(int r=0;r<4;r++)if(P[p][r].id==P[p][f.r].id&&push(r,target,f.x))return true;
    for(int i=0;i<next;i++){
        auto [r,y,x]=queue[i];
        if(push(r,y+1,x)||push(r,y,x+1)||push(r,y,x-1))return true;
        for(auto &b:backs[p][r]){
            for(int j=0;j<int(b.kick.size());j++){
                auto [dy,dx]=b.kick[j];
                int a=y-dy,c=x-dx;
                if(!fit(b.from,a,c))continue;
                bool ok=true;
                // An earlier kick entering unknown space might be blocked.
                // Only a guaranteed earlier fit can rule out this transition.
                for(int k=0;k<j;k++){
                    int low=a+b.kick[k].first;
                    if(partial&&low+P[p][r].n>n)continue;
                    if(fit(r,low,c+b.kick[k].second)){ok=false;break;}
                }
                if(ok&&push(b.from,a,c))return true;
            }
        }
    }
    return false;
}
