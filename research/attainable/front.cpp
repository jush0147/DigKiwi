// Two deadlines. First score by lock 8, second by lock 10, with no first-score
// condition on the second. Only the first three choices precede full disclosure.
#define LIB_ROUTE
#include "../exit_cost/frontier.cpp"
#include <map>
#include <set>
#include <tuple>
#include <sstream>

using Bits=unsigned;
constexpr Bits ALL=(1u<<24)-1;
struct Hits {
    Bits a=0,b=0,both=0;
    void add(Hits v,Bits mask) {
        a|=v.a&mask; b|=v.b&mask; both|=v.both&mask;
    }
    bool any() const {return a||b;}
};
struct Move {int p,r,x,y;};
struct Pos {
    Cap c;
    int t,d,h;
};
using Score=pair<int,int>;
using Set=vector<Score>;
const Set zero={{0,0}};

Set pareto(const Set& choices) {
    int best[25];
    fill(best,best+25,-1);
    for(auto [a,b]:choices) best[a]=max(best[a],b);
    int hi=-1;
    Set v;
    for(int a=24;a>=0;--a) if(best[a]>hi) {
        v.push_back({a,best[a]});
        hi=best[a];
    }
    return v;
}
Set sum(const Set& x,const Set& y) {
    if(x==zero) return y;
    if(y==zero) return x;
    Set v;
    for(auto [a,b]:x) for(auto [u,w]:y) v.emplace_back(a+u,b+w);
    return pareto(v);
}
Set realized(Hits hits,int w) {
    Bits bit=1u<<w;
    if(hits.both&bit) return {{1,1}};
    if(hits.a&hits.b&bit) return {{1,0},{0,1}};
    return {{bool(hits.a&bit),bool(hits.b&bit)}};
}
struct Policy {
    // Prefix groups in lexicographic word order. At t=2 there are twelve groups.
    Hits hits;
    vector<Set> f;
};
struct Solver {
    bool direct;
    int q[6],hole[7],bag[4];
    Bits prob[4][7]{};
    vector<string> words;
    long nodes=0;
    void setup(const string& src,const string& holes,const string& tail) {
        for(int i=0;i<6;i++) q[i]=types.find(src[i+1]);
        for(int i=0;i<7;i++) hole[i]=holes[i]-'0';
        string order="0123";
        for(int i=0;i<4;i++) bag[i]=types.find(tail[i]);
        do {
            string w;
            for(int j=0;j<4;j++) {
                int p=bag[order[j]-'0'];
                prob[j][p]|=1u<<words.size();
                w+=types[p];
            }
            words.push_back(w);
        } while(next_permutation(order.begin(),order.end()));
        assert(words.size()==24);
    }
    bool impossible(const Pos& s) const {
        int spare=3-(s.t-s.d);
        if(spare<0) return true;
        int missing=0;
        for(int j=0;(s.c.b[j]>>hole[s.d])&1;j++) {
            if(slices[s.c.b[j]]>spare) return true;
            missing+=10-popcount(s.c.b[j]);
        }
        return missing>4*spare;
    }
    // Every entry to visit has not yet reached the seventh dig. The caller
    // separately credits A on FIRST entry to dig six, before merging children.
    template<class F>
    bool actions(const Pos& s,int cur,F emit) const {
        const Cap& c=s.c;
        int h=hole[s.d];
        U top=c.window(0);
        if(direct) {
            assert(c.n<=6);
            top=sky(top|(U(c.b[4])<<40)|(U(c.b[5])<<50));
        }
        for(int p:{cur,s.h}) {
            int held=p==cur?s.h:cur;
            auto step=[&](Form f,int y,U m) {
                return emit(Move{p,f.rot,f.x,y},Pos{c.put(max(0,y),m),s.t+1,s.d+(y<0),held});
            };
            for(auto f:digs[p][h]) if(!(top&(f.m>>10)) && step(f,-1,f.m>>10)) return true;
            if(s.t-s.d<3) for(auto f:shapes[p]) {
                if(direct) {
                    if(f.anchor==h && !(top&(f.m>>10))) continue;
                    U m=f.m; int y=0;
                    while((m&top) && !(m>>50)) {++y; m<<=10;}
                    if(!(m&top) && step(f,y,f.m)) return true;
                } else {
                    for(int y=0;y<=c.n;y++) {
                        if(c.window(y)&f.m) continue;
                        U below=y?c.window(y-1):((top<<10)|(row^(U(1)<<h)));
                        if((below&f.m) && step(f,y,f.m)) return true;
                    }
                }
            }
            if(cur==s.h) break;
        }
        return false;
    }
    // Once six digs have been reached, compute only the remaining chance of B.
    // This avoids retaining the time of the sixth dig in the transposition key.
    Hits award(const Pos& s,const Pos& n,Hits h) const {
        if(s.d==5 && n.d==6 && n.t<=8) {h.a=ALL; h.both=h.b;}
        return h;
    }
    unordered_map<State,Hits,Hash> memo;
    Hits suffix(const Pos& s) {
        if(s.d==7) return {0,ALL,0};
        if(impossible(s)) return {};
        if(s.t==9) {
            assert(s.d==6);
            U top=s.c.window(0);
            if(direct) top=sky(top|(U(s.c.b[4])<<40)|(U(s.c.b[5])<<50));
            auto good=[&](int p) {
                for(auto f:digs[p][hole[6]]) if(!(top&(f.m>>10))) return true;
                return false;
            };
            if(good(s.h))return {0,ALL,0};
            Bits b=0;
            for(int p:bag) if(good(p)) b|=prob[3][p];
            return {0,b,0};
        }
        State key{s.c,s.t,s.d,s.h,0};
        bool cache=s.t-s.d<3 || s.t<=4;
        if(cache) if(auto it=memo.find(key);it!=memo.end())return it->second;
        nodes++;
        Hits total;
        auto run=[&](int cur,Bits mask) {
            actions(s,cur,[&](Move,const Pos& n) {
                total.add(award(s,n,suffix(n)),mask);
                return (mask&(s.d==6||s.t-s.d==3?total.b:total.both))==mask;
            });
        };
        if(s.t<6) run(q[s.t],ALL);
        else for(int p:bag) run(p,prob[s.t-6][p]);
        if(cache)memo.emplace(key,total);
        return total;
    }

    // Fold a single action's child policies across mutually exclusive reveals.
    // No action can depend on the new piece until it enters the preview.
    static int groups(int t) {return array<int,4>{1,4,12,24}.at(t);}
    Policy fold(const Pos& n) {
        Policy r;
        int t=n.t-1,m=groups(t),k=groups(t+1)/m;
        Policy child;
        if(n.t==3) child.hits=suffix(n);
        else child=early(n);
        r.hits=child.hits;
        if(!r.hits.any()) return r;
        for(int j=0;j<m;j++) {
            Set z=zero;
            for(int i=j*k;i<(j+1)*k;++i)
                z=sum(z,n.t==3?realized(r.hits,i):child.f[i]);
            r.f.push_back(z);
        }
        return r;
    }
    Policy early(const Pos& s) {
        Policy p;
        if(impossible(s))return p;
        actions(s,q[s.t],[&](Move,const Pos& n) {
            auto v=fold(n);
            if(v.hits.any()) {
                p.hits.add(v.hits,ALL);
                if(p.f.empty())p.f.resize(v.f.size());
                for(size_t i=0;i<v.f.size();i++)
                    p.f[i].insert(p.f[i].end(),v.f[i].begin(),v.f[i].end());
            }
            return false;
        });
        for(auto& f:p.f)f=pareto(f);
        return p;
    }
};
#ifndef LIB_FRONT
int main(int argc,char** argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    init();
    int i,t;
    string src,holes,tail;
    while(cin>>i>>t>>src>>holes>>tail) {
        Solver s;
        s.direct=argc>1 && string(argv[1])=="direct";
        s.setup(src,holes,tail);
        Pos root{{},0,0,int(types.find(src[0]))};
        for(int j=0;j<6;j++) {
            cin>>root.c.b[j];
            if(root.c.b[j]) root.c.n=j+1;
        }
        assert(cin && root.c.n<=6);
        auto p=s.early(root);
        auto h=p.hits;
        assert((h.both&(h.a&h.b))==h.both);
        cout<<i<<' '<<t<<' '<<h.a<<' '<<h.b<<' '<<h.both<<' '<<s.nodes<<' '<<s.memo.size();
        for(auto [a,b]:p.f.empty()?zero:p.f[0]) cout<<' '<<a<<','<<b;
        cout<<'\n'<<flush;
    }
}
#endif
