#include "kernel.hpp"
// Empty cap, fixed sources. Exhaustive through 11 digs with at most
// one setup (or 9 with none). A larger limit would need new height checks.
string holes11, source, result;
int goal;
string forced;
bool teleport=false;
long long visits;
bool possible(U s,int g,int d,int i,int active,char held,int min_setup,string prefix){
    ++visits;
    if(d==goal){result=prefix;return true;}
    for(bool sw:{false,true}){
        int next=active;
        char h=held,play=source.at(next++);
        if(sw){
            if(h=='-')h=source.at(next++);
            swap(play,h);
        }
        int x=holes11[d]-'0',p=pc.find(play);
        auto put=[&](const Tile& t,int y,bool digging){
            if((s>>(10*y))&t.m)return false;
            string k=teleport?"!":move_keys({s,p,x,g,t,digging?-1:y,!((s>>(10*y))&t.above)});
            if(k.empty())return false;
            assert(k.find('?')==string::npos);
            string moves=prefix+(sw?"H":"")+k;
            if(i<8 && !forced.empty() && forced.compare(0,moves.size(),moves))return false;
            U v=s|(U(t.m)<<(10*y));
            assert(!(v>>70));
            int c=0;
            for(int r=6;r>=0;r--){
                int u=r*10;
                if(((v>>u)&ROW)==ROW){
                    ++c;
                    v=(v&((U(1)<<u)-1))|((v>>(u+10))<<u);
                }
            }
            int ng=digging?max(g-1,3):c?g:9;
            return possible(v,ng,d+digging,i+1,next,h,min_setup,moves);
        };
        for(auto& t:dig[x][p])if(put(t,0,true))return true;
        if(i==d&&d>=min_setup){
            for(auto& t:anypos[p])for(int y=0;y<=3;y++){
                if(y && !(s&(U(t.m)<<(10*y-10))))continue;
                if(!y&&(t.m&ROW)==(1u<<x)&&!(s&(t.m>>10)))continue;
                if(put(t,y,false))return true;
            }
        }
    }
    return false;
}
string solve(int n,int earliest){
    goal=n;
    return possible(0,9,0,0,0,'-',earliest,"")?result:"-";
}
int main(int argc,char**argv){
    assert(argc==2);
    load(argv[1]);read_poses(argv[1]);
    string common=">lllll!>lll!>!2rrr!<rrrrr!>l!H>rr!<ll!";
    auto exact=[](int depth,int begin){
        optimistic=false;
        auto p=solve(depth,begin);
        if(p=="-"){optimistic=true;assert(solve(depth,begin)=="-");}
        return p;
    };
    while(cin>>holes11>>source){
        forced="";
        auto ninth=exact(9,9);
        assert(ninth!="-");
        auto fastest=exact(11,11);
        auto strict=fastest!="-"?fastest:exact(11,9);
        auto free=strict!="-"?strict:exact(11,0);
        forced=common;
        auto adaptive=exact(11,11);
        if(adaptive=="-")adaptive=exact(11,9);
        if(adaptive=="-")adaptive=exact(11,0);
        assert(adaptive==free || (adaptive!="-" && free!="-" &&
            count(adaptive.begin(),adaptive.end(),'!')==count(free.begin(),free.end(),'!')));
        forced="";
        bool excluded=false;
        if(free!="-"&&strict=="-"){
            teleport=true;
            excluded=solve(11,9)=="-";
            teleport=false;
        }
        cout<<holes11<<" "<<source<<" "<<ninth<<" "<<strict<<" "<<free<<" "<<adaptive<<" "<<excluded<<"\n";
    }
    cerr<<"nodes "<<visits<<"\n";
}
