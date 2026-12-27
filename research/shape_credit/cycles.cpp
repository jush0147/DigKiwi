// Three locks, two garbage lines, one ordinary line. Every play returns
// to its initial cell count, independent of the order of the three moves.
#include "cover9.h"
using Path6=array<Move,6>;
using StateKey=tuple<int,int,array<uint16_t,32>>;
using Id=pair<int,StateKey>;
struct Cycle:Test {
    bool verbose=false;
    int startCells,src[6];
    Path6 route{};
    struct Leaf{
        int code;
        StateKey id;
        Path6 moves;
    };
    map<Id,Leaf> candidates;
    static int cells(const Cap& c){
        int n=0;
        for(int j=0;j<c.n;j++)n+=popcount(c.b[j]);
        return n;
    }
    static StateKey key(const Pos& v,int g){
        return {g,v.h,v.c.b};
    }
    static Pos position(const StateKey& k){
        Pos v{{get<2>(k),0},0,0,get<1>(k)};
        for(int i=0;i<20;i++)if(v.c.b[i])v.c.n=i+1;
        return v;
    }
    Engine kernel[9];
    // If two digs came first, the last non-dig does not have to open
    // the next hole. Disable the inherited final-preparation cut.
    template<class F>
    bool moves(const Pos& a,int g,int t,int d,int cur,F yes){
        int used=t-d;
        bool prep=d==2;
        Engine& w=kernel[t+offset];
        w.hole[6]=holes[2*(offset/3)+d]-'0';
        Pos s{a.c,prep?7:8+used,6,a.h};
        if(!prep&&w.dead(s))return false;
        int old=cells(a.c);
        ++nodes;
        return w.each(s,cur,g,[&](Move m,const Pos& v,int ng){
            int dig=v.d-6;
            if(prep&&dig)return false;
            int n=cells(v.c),r=(old+4-dig-n)/10;
            assert(r>=0&&old+4-dig-n==10*r);
            if(t==2){
                if(n!=startCells||d+dig!=2)return false;
            }else if(n<startCells+4*(t+1)-(d+dig)-10)return false;
            return yes(v,ng,m,r,d+dig,s,w);
        });
    }
    int offset;
    Pos before[6];
    int height[6],holeAt[6],grades[6];
    void prefixes(const Pos& a,int g,int t,int d,int code){
        if(t==3){
            if(offset==0){
                offset=3;prefixes(a,g,0,0,code);offset=0;
                return;
            }
            auto id=key(a,g);
            if(candidates.contains({code,id}))return;
            for(int j=0;j<6;j++){
                if(grades[j]<0){
                    kernel[j].hole[6]=holeAt[j];
                    grades[j]=grade(kernel[j],before[j],height[j],src[j],route[j]);
                }
                if(grades[j]<level)return;
            }
            candidates.emplace(Id{code,id},Leaf{code,id,route});
            return;
        }
        int j=offset+t;
        moves(a,g,t,d,src[j],[&](const Pos& v,int ng,Move m,int r,int nd,const Pos& s,Engine& w){
            route[j]=m;
            before[j]=s;height[j]=g;holeAt[j]=w.hole[6];grades[j]=-1;
            // Five bits per lock encode piece, dig and ordinary line.
            prefixes(v,ng,t+1,nd,(code<<5)|(m.p<<2)|((nd-d)<<1)|r);
            return false;
        });
    }
    struct Reply{
        Mask wins;
        array<array<Move,3>,210> way;
    };
    map<StateKey,Reply> cache;
    Mask tail(const Pos& a,int g,int t,int d,Mask pending,Reply& r){
        if(t==3)return pending;
        Mask out;
        for(int p=0;p<7;p++){
            Mask need=pending&by[t][p];
            if(need.none())continue;
            moves(a,g,t,d,p,[&](const Pos& v,int ng,Move m,int,int nd,const Pos& s,Engine& w){
                Mask sub=tail(v,ng,t+1,nd,need,r);
                if(sub.none()||grade(w,s,g,p,m)<level)return false;
                if(verbose)for(int i=0;i<int(words.size());i++)if(sub[i])r.way[i][t]=m;
                out|=sub;need&=~sub;
                return need.none();
            });
        }
        return out;
    }
    void runQueries(){
        for(auto& w:kernel)w.reverse=false;
        char held;
        int g,pool;
        Pos root{};
        while(cin>>holes>>q>>held>>pool>>g>>root.c.n){
            root.c.b.fill(0);
            for(int j=0;j<root.c.n;j++)cin>>root.c.b[j];
            assert(cin&&q.size()==6&&holes.size()==size_t(g)&&g>=7&&root.c.n+g<=20);
            auto start=clock();nodes=0;cache.clear();candidates.clear();
            setup(pool);startCells=cells(root.c);
            for(int j=0;j<6;j++)src[j]=types.find(q[j]);
            root.h=types.find(held);offset=0;
            prefixes(root,g,0,0,0);
            offset=6;
            for(auto& [id,v]:candidates){
                auto it=cache.find(v.id);
                if(it==cache.end()){
                    it=cache.try_emplace(v.id).first;
                    it->second.wins=tail(position(v.id),get<0>(v.id),0,0,all,it->second);
                }
            }
            auto elapsed=clock()-start;
            for(auto& [id,v]:candidates){
                auto& [ng,h,c]=v.id;
                auto& rep=cache.at(v.id);
                cout<<"A "<<v.code<<" "<<ng<<" "<<h;
                for(int j=0;j<20&&c[j];j++)cout<<" "<<c[j];
                cout<<" / "<<rep.wins.to_string().substr(210-words.size());
                for(auto m:v.moves)cout<<" "<<token(m);
                cout<<'\n';
                if(verbose)for(int j=0;j<int(words.size());j++)if(rep.wins[j]){
                    cout<<"W "<<words[j];
                    for(auto m:rep.way[j])cout<<" "<<token(m);
                    cout<<'\n';
                }
            }
            cout<<"@ "<<words.size()<<" "<<candidates.size()<<" "<<cache.size()<<" "<<nodes<<" "<<elapsed<<'\n';
        }
    }
};
int main(int argc,char**){
    ios::sync_with_stdio(false);cin.tie(nullptr);readRules();
    static Cycle solver;
    solver.verbose=argc>1;
    solver.level=argc>2?1:2;
    solver.runQueries();
}
