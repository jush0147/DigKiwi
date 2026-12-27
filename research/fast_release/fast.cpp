#include "reference.h"
// Shrink the region after each completed ordinary row, including the case
// of zero retained rows. Cache per word. The projection allows clairvoyance
// and any movement. A failure is a sound exclusion at this node only.
struct Fast:Test {
    int layers=2,cut=1;
    long queries,visits,effective,hits;
    struct Entry{Mask tried,ok;};
    unordered_map<U,Entry> memo[9][6][7];
    void begin() override {
        queries=visits=effective=hits=0;
        for(auto& a:memo)for(auto& b:a)for(auto& c:b)c.clear();
    }
    void extraStats() override {
        cout<<" "<<queries<<" "<<visits<<" "<<effective<<" "<<hits;
    }
    Mask project(Board a,int t,int d,int held,Mask need){
        ++visits;
        if(d==6)return need;
        int spare=3-t+d,x=holes[d]-'0',gaps=0;
        for(U z=a.b; z>>x&1;z>>=10){
            if(slices[z&row]>spare)return {};
            gaps+=10-popcount(z&row);
        }
        if(gaps>4*spare)return {};
        auto& e=memo[t][d][held][a.b|(U(a.n)<<60)];
        Mask out=e.ok&need;
        need&=~e.tried;
        if(need.none()){++hits;return out;}
        e.tried|=need;
        U keep=(U(1)<<(10*a.n))-1;
        U below=(a.b<<10)|(row^(U(1)<<x));
        auto visitPiece=[&](int cur,Mask todo){
            for(int p:{cur,held}){
                int next=cur==p?held:cur;
                auto attempt=[&](U m,int delta){
                    auto ok=project(a.add(m,false),t+1,d+delta,next,todo);
                    out|=ok;todo&=~ok;
                    return todo.none();
                };
                for(auto f:digs[p][x]){
                    U m=(f.m>>10)&keep;
                    if(!(a.b&m)&&attempt(m,1))return;
                }
                if(spare){
                    if(attempt(0,0))return;
                    for(auto f:shapes[p]){
                        for(int y=0;y<a.n;y++){
                            U m=(f.m<<(10*y))&keep;
                            if(a.b&m)continue;
                            if(!(below&m)&&!(f.m>>(10*(a.n-y))))continue;
                            if(attempt(m,0))return;
                        }
                    }
                }
                if(cur==held)break;
            }
        };
        if(t<6)visitPiece(types.find(q[t]),need);
        else for(int p=0;p<7;p++){
            auto v=need&by[t-6][p];
            if(v.any())visitPiece(p,v);
        }
        e.ok|=out;
        return out;
    }
    Mask searchFree(const Pos& a,int g,int t,int d,const Mask& need) override {
        if(layers&&3-t+d==cut&&d<6){
            ++queries;
            U m=a.c.window(0)&((U(1)<<(10*layers))-1);
            auto small=project({m,layers},t,d,a.h,need);
            if(small.none()){++effective;return {};}
            return Test::searchFree(a,g,t,d,small);
        }
        return Test::searchFree(a,g,t,d,need);
    }
};

// Does maximizing success require giving up every joint completion NOW?
struct Duo {Mask lo,hi;};
struct Probe:Fast {
    bool single=false,backward=true;
    long tests=0,checks=0,reverseNo=0,bfs=0;
    int reachable9(const Pos& s,int g,int d,int cur,Move m){
        ++checks;
        Motion v{s.c,g,holes[d]-'0'};
        if(!v.spawns(cur)||!v.spawns(m.p))return 1;
        if(v.straight(m))return 2;
        if(backward&&v.reverseCheck(m)==0){++reverseNo;return 0;}
        ++bfs;
        if(v.walk(m,false,cur==m.p?39:38))return 2;
        return v.walk(m,true,2048)?1:0;
    }
    Duo free9(const Pos& a,int g,int t,int d,Mask need){
        if(d==6)return {need,need};
        ++nodes;
        int spare=3-t+d;
        Pos s{a.c,9-spare,6,a.h};
        auto& w=freeEngine[d];
        if(w.dead(s))return {};
        if(layers&&spare==cut){
            ++queries;
            U m=a.c.window(0)&((U(1)<<(10*layers))-1);
            need=project({m,layers},t,d,a.h,need);
            if(need.none()){++effective;return {};}
        }
        Duo out;
        auto visit=[&](int cur,const Mask& set){
            return w.each(s,cur,g,[&](Move m,const Pos& v,int ng){
                auto child=free9(v,ng,t+1,d+v.d-6,t<3?set:(set&~out.lo));
                if(child.hi.none())return false;
                if(t>=3 && child.lo.none() && (child.hi&~out.hi).none())return false;
                auto grade=reachable9(s,g,d,cur,m);
                if(!grade)return false;
                if(grade==2)update(out.lo,child.lo,t,0,m,d+v.d-6==6);
                bool keepTrace=emit;
                emit=false;
                update(out.hi,child.hi,t,0,m,false);
                emit=keepTrace;
                return (single&&out.lo.any())||(set&~out.lo).none();
            });
        };
        if(t<6)visit(types.find(q[t]),need);
        else for(int p=0;p<7;p++){
            Mask u=need&by[t-6][p];
            if(u.any())visit(p,u);
            if(single&&out.lo.any())break;
        }
        return out;
    }

    static bool same(Move a,Move b){
        return a.p==b.p&&a.x==b.x&&a.y==b.y&&
            model[a.p][a.r].shape==model[b.p][b.r].shape;
    }
    struct Value {
        int lo=0,hi=0;
        Move first{-1,0,0,0};
        void add(int grade,Duo v,Move m){
            if(grade==2&&int(v.lo.count())>lo){
                first=m;lo=v.lo.count();
            }
            if(grade)hi=max(hi,int(v.hi.count()));
        }
    };
    void runDecisions(bool policy){
        int pool,g,n;
        char hold;
        for(auto& w:e)w.reverse=false;
        emit=false;level=2;
        while(cin>>holes>>q>>hold>>pool>>g>>n){
            Cap c;c.n=n;
            for(int j=0;j<n;j++)cin>>c.b[j];
            for(auto& x:due)cin>>x;
            Move wide;cin>>wide.p>>wide.r>>wide.x>>wide.y;
            assert(cin&&g>=6&&q.size()==6&&int(holes.size())>=6&&n<=20-g);
            auto start=clock();
            begin();
            for(int d=0;d<6;d++)freeEngine[d].hole[6]=holes[d]-'0';
            setup(pool);target=due[6];nodes=tests=checks=reverseNo=bfs=0;
            Branch root{2,{},{c,0,0,int(types.find(hold))},g,{}};
            if(policy){
                emit=true;
                single=false;
                Duo result=free9(root.s,g,0,0,all);
                auto stop=clock();
                output(result.lo,0);
                cout<<"@ "<<words.size()<<" "<<result.lo.count()<<" "<<result.hi.count()
                    <<" "<<nodes<<" "<<visits<<" "<<checks<<" "<<bfs<<" "<<stop-start<<endl;
                continue;
            }
            int ok=tree(root);
            assert(ok==2);
            Value kept;
            single=false;
            for(auto& v:root.kids){
                kept.add(v.grade,free9(v.s,v.g,1,v.s.d,all),v.m);
                if(kept.lo==int(words.size()))break;
            }
            auto split=clock();
            Value any=kept;
            single=!kept.hi;
            auto& w=freeEngine[0];int cur=types.find(q[0]);
            Pos s{c,6,6,root.s.h};
            for(bool preferred:{true,false}){
                if(any.lo>kept.hi||kept.lo==int(words.size()))break;
                w.each(s,cur,g,[&](Move m,const Pos& v,int ng){
                    if(same(m,wide)!=preferred)return false;
                    ++tests;
                    int grade=reachable9(s,g,0,cur,m);
                    if(!grade)return false;
                    any.add(grade,free9(v,ng,1,v.d-6,all),m);
                    return any.lo>kept.hi;
                });
            }
            char answer=any.lo>kept.hi?'R':!any.hi?'Z':
                (kept.lo&&kept.lo>=any.hi?'K':'?');
            auto stop=clock();
            cout<<answer<<" "<<words.size()<<" "<<kept.lo<<" "<<kept.hi<<" "
                <<any.lo<<" "<<(answer=='R'||answer=='?'?int(words.size()):any.hi)<<" "
                <<token(kept.first)<<" "<<token(any.first)<<" "
                <<tests<<" "<<nodes<<" "<<checks<<" "<<reverseNo<<" "<<bfs<<" "
                <<queries<<" "<<effective<<" "<<visits<<" "<<hits<<" "
                <<split-start<<" "<<stop-start<<endl;
        }
    }
};
int main(int argc,char**argv){
    ios::sync_with_stdio(false);cin.tie(nullptr);
    readRules();
    static Probe test;
    test.emit=false;
    if(argc>1)test.layers=stoi(argv[1]);
    if(argc>2)test.cut=stoi(argv[2]);
    if(argc>3)test.backward=stoi(argv[3]);
    assert(test.layers>=0&&test.layers<=4);
    string mode=argc>4?argv[4]:"probe";
    if(mode=="profile")test.run();
    else{
        assert(mode=="probe"||mode=="policy");
        test.runDecisions(mode=="policy");
    }
}
