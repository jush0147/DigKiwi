// Exact six digs in at most eight locks for the specified direct drops.
// The RPC reads only a public spawn plus an optional fixed, legal first landing.
#include <algorithm>
#include <array>
#include <cassert>
#include <cstdint>
#include <iostream>
#include <vector>
#include <unordered_map>
using namespace std;
using U=uint64_t;
constexpr U row=1023, all=(U(1)<<60)-1, col=all/row;
const string pieces="IOTSZJL";
struct Form { int r,x,h; U m; };
vector<Form> forms[7];
vector<U> dig[7][10];

inline U shadow(U cap) {
    U m=cap|(cap>>10);
    m|=m>>20;
    return m|(m>>40);
}
inline U clear(U a) {
    // Simultaneous deletion of full rows, including nonbottom rows.
    U b=a&(a>>1);
    b&=b>>2;
    b&=b>>4;
    b&=(a>>8)&(a>>9)&col;
    while(b) {
        int s=63-__builtin_clzll(b);
        a=(a&((U(1)<<s)-1))|((a>>(s+10))<<s);
        b^=U(1)<<s;
    }
    return a;
}

struct Step { U cap; int hand,d,p,r,x,y; };
struct Solver {
    int q[7],holes[6];
    U valid=0;
    int n[7]={};
    // One cache per depth, dig deficit and held piece. Exact key comparison.
    unordered_map<U,U> cache[8][3][7];
    size_t nodes=0;

    // The whole column above the anchor must be open. The other three
    // cells are entirely ordinary, so no deeper garbage hole is relevant.
    inline bool fits(int hole,U sky,U shape) const {
        return !(sky & ((U(1)<<hole)|shape));
    }
    inline bool can(int p,int hole,U sky) const {
        for(U m:dig[p][hole]) if(fits(hole,sky,m)) return true;
        return false;
    }
    template<class F>
    void visit(U cap,int d,int p,int next,bool prep,F emit) {
        U sky=shadow(cap);
        int h=holes[d];
        if(!prep) {
            for(U m:dig[p][h]) if(fits(h,sky,m))
                if(emit(Step{clear(cap|m),next,d+1,p,-1,-1,-1})) break;
            return;
        }
        for(const auto& s:forms[p]) {
            if(s.h==h && fits(h,sky,s.m>>10)) {
                if(emit(Step{clear(cap|(s.m>>10)),next,d+1,p,s.r,s.x,-1})) break;
                continue;
            }
            int y=0;
            U mask=s.m;
            while(mask&sky) {
                if(mask>>50) {mask=0;break;}
                mask<<=10;
                y++;
            }
            if(mask && emit(Step{clear(cap|mask),next,d,p,s.r,s.x,y})) break;
        }
    }
    template<class F> void step(U cap,int d,int h,int c,bool prep,F emit) {
        visit(cap,d,c,h,prep,emit);
        if(h!=c) visit(cap,d,h,c,prep,emit);
    }
    // Bit 7*a+b denotes the seventh and eighth incoming pieces, which
    // enter Next-5 after locks one and two, respectively.
    U solve(int t,U cap,int d,int h) {
        if(d>=6) return valid;
        assert(t<=7 && t>=d && t-d<=2);
        auto& db=cache[t][t-d][h];
        auto it=db.find(cap);
        if(it!=db.end()) return it->second;
        ++nodes;
        U v=0;
        if(t==7) {
            U sky=shadow(cap);
            if(can(h,holes[d],sky)) v=127;
            else for(int b=0;b<7;++b) if(can(b,holes[d],sky)) v|=1<<b;
        } else if(t==6) {
            for(int a=0;a<7;++a) if(n[a]) {
                U w=0;
                step(cap,d,h,a,t-d<2,[&](Step m){
                    w|=m.d==6 ? 127 : solve(7,m.cap,m.d,m.hand);
                    return (w&n[a])==U(n[a]);
                });
                v|=(w&n[a])<<(7*a);
            }
        } else {
            step(cap,d,h,q[t+1],t-d<2,[&](Step m){
                v|=solve(t+1,m.cap,m.d,m.hand);
                return v==valid;
            });
        }
        db.emplace(cap,v);
        return v;
    }

    // Re-enter the certificate on a later PUBLIC spawn. At t=1 a is
    // revealed, but b is integrated out. At t>=2 both are known.
    void follow(int t,int d,U cap,U remaining,int c) {
        valid=remaining;
        for(int a=0;a<7;++a) n[a]=(valid>>(7*a))&127;
        cout<<valid<<" 1";
        step(cap,d,q[0],c,true,[&](Step s) {
            if(t+1-s.d>2) return false;
            U v=0;
            if(s.d==6) v=valid;
            else if(t==6) v=valid&(solve(7,s.cap,s.d,s.hand)<<(7*c));
            else v=solve(t+1,s.cap,s.d,s.hand);
            if(v) cout<<" "<<s.p<<","<<s.r<<","<<s.x<<","<<s.y<<","<<s.d<<","<<s.cap<<","
                      <<v<<","<<v<<","<<v<<",0";
            return false;
        });
        cout<<" "<<nodes<<'\n'<<flush;
    }

    void inspect(U cap,int mask,int p,int r,int x,int y,U post,int gain) {
        for(int a=0;a<7;a++) if(mask>>a&1) {
            int left=mask^(1<<a);
            n[a]=left ? left:127;
            valid|=U(n[a])<<(7*a);
        }
        vector<Step> roots;
        bool matched=false;
        step(cap,0,q[0],q[1],true,[&](Step s) {
            if(p==s.p && x==s.x && y==s.y && post==s.cap && gain==s.d)
                matched=true;
            roots.push_back(s);
            return false;
        });
        if(!matched) roots.push_back({post,p==q[1]?q[0]:q[1],gain,p,r,x,y});
        cout<<valid<<" "<<matched;
        for(Step s:roots) {
            U best=0,legal=0,oracle=0;
            int fixed=0;
            step(s.cap,s.d,s.hand,q[2],true,[&](Step u) {
                U v=solve(2,u.cap,u.d,u.hand);
                oracle|=v;
                if(__builtin_popcountll(v)>fixed) {
                    best=v;
                    fixed=__builtin_popcountll(v);
                }
                for(int a=0;a<7;a++) if(n[a]) {
                    U rowmask=U(127)<<(7*a);
                    if(__builtin_popcountll(rowmask&v)>__builtin_popcountll(rowmask&legal))
                        legal=(legal&~rowmask)|(v&rowmask);
                }
                return best==valid;
            });
            bool ref=p==s.p && x==s.x && y==s.y && post==s.cap && gain==s.d;
            assert((legal&~oracle)==0 && __builtin_popcountll(legal)>=fixed);
            if(oracle || ref)
                cout<<" "<<s.p<<","<<s.r<<","<<s.x<<","<<s.y<<","<<s.d<<","<<s.cap<<","
                    <<best<<","<<legal<<","<<oracle<<","<<ref;
        }
        cout<<" "<<nodes<<'\n'<<flush;
    }
};
int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    int i,r,x,h;
    U m;
    for(int j=0;j<162;j++) {
        cin>>i>>r>>x>>h>>m;
        assert(cin && i>=0 && i<7);
        forms[i].push_back({r,x,h,m});
        if(h>=0) dig[i][h].push_back(m>>10);
    }
    string queue,hs;
    int mask,p,y,gain;
    U cap,post;
    int t;
    while(cin>>t>>queue>>hs>>mask>>cap>>p>>r>>x>>y>>post>>gain) {
        Solver s;
        for(int j=0;j<7;j++) s.q[j]=pieces.find(queue[j]);
        for(int j=0;j<6;j++) s.holes[j]=hs[j]-'0';
        if(t) s.follow(t,gain,cap,post,p);
        else s.inspect(cap,mask,p,r,x,y,post,gain);
    }
}
