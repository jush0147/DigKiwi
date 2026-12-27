// Development diagnostic after the paired trial. No bottom-row projection.
// Compare a tie-break at fixed win rate to making mass a hard constraint.
#include "reference.h"
struct Counts {
    Mask win,clean,hard,one,two;
};
struct Balance:Test {
    int initial;
    int cells(const Cap& c){
        int n=0;
        for(int j=0;j<c.n;j++)n+=popcount(c.b[j]);
        return n;
    }
    // With lock count j fixed, restrict the first j decisions to
    // actions preserving the conditional optimum for ordinary wins.
    void constrain(Mask& z,const Mask& v,const Counts& a,const Counts& b,
                   int j,int t,Move m,bool done){
        if(t>=j){update(z,v,t,j,m,done);return;}
        Mask gained;
        for(auto& x:blocks[t]){
            auto u=(a.win&x).count(),w=(b.win&x).count();
            if(w>u||(w==u&&(v&x).count()>(z&x).count())){
                z=(z&~x)|(v&x);
                gained|=v&x;
            }
        }
        if(level==2&&gained.any())
            for(int i=0;i<int(words.size());i++)if(gained[i]){
                auto& r=trace[t][j][i];
                r=trace[t+1][j][i];r.path[t]=m;
            }
    }
    void fold(Counts& a,const Counts& b,int t,Move m,bool done){
        constrain(a.one,b.one,a,b,1,t,m,done);
        constrain(a.two,b.two,a,b,2,t,m,done);
        Mask gained;
        if(t>=3){
            gained=(b.win&~a.win)|(b.clean&~a.clean);
            a.win|=b.win;a.clean|=b.clean;
        }else for(auto& x:blocks[t]){
            auto score=[&](const Counts& r){
                return pair{(x&r.win).count(),(x&r.clean).count()};
            };
            if(score(b)>score(a)){
                a.win=(a.win&~x)|(b.win&x);
                a.clean=(a.clean&~x)|(b.clean&x);
                gained|=b.win&x;
            }
        }
        if(level==2&&gained.any()){
            for(int i=0;i<int(words.size());i++)if(gained[i]){
                auto& r=trace[t][0][i];
                r=done?Route{t+1,{},nullptr}:trace[t+1][0][i];
                r.path[t]=m;
            }
        }
        update(a.hard,b.hard,t,7,m,done);
    }
    Counts visit(const Pos& a,int g,int t,int d,const Mask& need){
        if(d==6){
            Mask ok=cells(a.c)<=initial?need:Mask{};
            return {need,ok,ok,ok,ok};
        }
        ++nodes;
        Pos s{a.c,6+t-d,6,a.h};
        auto& w=freeEngine[d];
        if(w.dead(s))return {};
        Counts out;
        auto play=[&](int cur,const Mask& set){
            w.each(s,cur,g,[&](Move m,const Pos& v,int ng){
                int after=d+v.d-6;
                auto b=visit(v,ng,t+1,after,t<3?set:(set&~out.clean));
                if(b.win.none())return false;
                if(grade(w,s,g,cur,m)<level)return false;
                fold(out,b,t,m,after==6);
                return (set&~out.clean).none();
            });
        };
        if(t<6)play(types.find(q[t]),need);
        else for(int p=0;p<7;p++){
            auto u=need&by[t-6][p];
            if(u.any())play(p,u);
        }
        assert((out.clean&~out.win).none()&&out.clean.count()<=out.two.count()&&out.two.count()<=out.one.count()&&out.one.count()<=out.hard.count());
        return out;
    }
    void study(){
        emit=true;
        for(auto& w:freeEngine)w.reverse=false;
        int pool,g;
        char hold;
        while(cin>>holes>>q>>hold>>pool>>g){
            Pos root{{},0,0,int(types.find(hold))};
            cin>>root.c.n;
            for(int j=0;j<root.c.n;j++)cin>>root.c.b[j];
            for(auto& x:due)cin>>x;
            Move wide;cin>>wide.p>>wide.r>>wide.x>>wide.y;
            assert(cin&&g>=6&&q.size()==6&&int(holes.size())>=6);
            for(int d=0;d<6;d++)freeEngine[d].hole[6]=holes[d]-'0';
            setup(pool);initial=cells(root.c);nodes=0;
            for(level=2;level>=1;level--){
                auto z=visit(root,g,0,0,all);
                if(level==2){
                    output(z.win,0);
                    output(z.hard,7);
                    for(int j:{1,2})for(int i=0;i<int(words.size());i++)
                        if((j==1?z.one:z.two)[i]){
                            const auto& r=trace[0][j][i];
                            cout<<"W "<<j<<" "<<words[i];
                            for(int u=0;u<r.len;u++)cout<<" "<<token(r.path[u]);
                            cout<<" /\n";
                        }
                    cout<<"@ "<<words.size()<<" "<<initial;
                }
                cout<<" "<<z.win.count()<<" "<<z.clean.count()<<" "<<z.hard.count()<<" "<<z.one.count()<<" "<<z.two.count();
            }
            cout<<" "<<nodes<<endl;
        }
    }
};
int main(){
    ios::sync_with_stdio(false);cin.tie(nullptr);
    readRules();
    static Balance solver;solver.study();
}
