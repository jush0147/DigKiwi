// Existential reachability, with or without a fixed number of source draws.
// All cap rows retained. No restriction on height in the outer search.
#define LIB_COST
#include "cost.cpp"
#include <unordered_set>

struct Cap {
    array<uint16_t,32> b{};
    int n=0;
    bool operator==(const Cap&) const = default;
    Cap put(int y,U m) const {
        Cap a=*this;
        int i=y;
        bool clear=false;
        for(;m;m>>=10) {
            assert(i<32 && !(a.b[i]&m));
            a.b[i]|=m&row;
            if(a.b[i]==row) clear=true;
            ++i;
        }
        a.n=max(n,i);
        if(clear) {
            int dst=y;
            for(int j=y;j<a.n;j++) if(a.b[j]!=row) a.b[dst++]=a.b[j];
            fill(a.b.begin()+dst,a.b.begin()+a.n,0);
            a.n=dst;
        }
        return a;
    }
    U window(int y) const {
        return U(b[y])|U(b[y+1])<<10|U(b[y+2])<<20|U(b[y+3])<<30;
    }
};
struct State {
    Cap c;
    int t,d,h,mask;
    bool operator==(const State&) const = default;
};
struct Hash {
    size_t operator()(const State& s) const {
        U z=(((s.t*8+s.d)*7+s.h)*128+s.mask);
        for(int j=0;j<s.c.n;j++) z=(z*1000003)^s.c.b[j];
        return z;
    }
};
struct Witness {
    int src,p,r,x,y;
};
struct Route {
    string queue,holes;
    int limit;
    bool direct;
    vector<Witness> path;
    unordered_set<State,Hash> failed;
    long nodes=0;

    bool solve(const Cap& c,int t,int d,int hold,int mask) {
        ++nodes;
        if(d==7) return true;
        if(t+7-d>limit || (d<6 && t-d>2)) return false;
        int h=holes[d]-'0';
        bool prep=t+7-d<limit && (d==6 || t-d<2);
        int spare=d==6?limit-t-1:min(2-(t-d),limit-t-7+d);
        int gaps=0;
        for(int j=0;(c.b[j]>>h)&1;j++) {
            if(slices[c.b[j]]>spare) return false;
            gaps+=10-popcount(c.b[j]);
        }
        if(gaps>4*spare) return false;
        // Successful suffixes stop the search immediately. Only failures recur.
        if(t+1<limit && !failed.insert({c,t,d,hold,mask}).second) return false;
        bool known=t<int(queue.size());
        int options=known?(1<<types.find(queue[t])):mask;
        U top=c.window(0);
        if(direct) {
            assert(c.n<=6);
            top=sky(top|(U(c.b[4])<<40)|(U(c.b[5])<<50));
        }
        auto choose=[&](int cur,int p,Form s,int y,U m) {
            int next=cur==p?hold:cur;
            int rest=known?mask:mask^(1<<cur);
            int gain=y<0;
            if(d+gain==7 || solve(c.put(max(0,y),m),t+1,d+gain,next,rest?rest:127)) {
                path.push_back({cur,p,s.rot,s.x,y});
                return true;
            }
            return false;
        };
        for(int set=options;set;set&=set-1) {
            int cur=countr_zero(unsigned(set));
            for(int p:{cur,hold}) {
                for(Form s:digs[p][h]) {
                    if(!(top&(s.m>>10)) && choose(cur,p,s,-1,s.m>>10)) return true;
                }
                if(hold==cur) break;
            }
        }
        if(!prep) return false;
        for(int set=options;set;set&=set-1) {
            int cur=countr_zero(unsigned(set));
            for(int p:{cur,hold}) {
                for(Form s:shapes[p]) {
                    if(direct) {
                        if(s.anchor==h && !(top&(s.m>>10))) continue;
                        U m=s.m;
                        int y=0;
                        while((m&top) && m<(U(1)<<50)) {m<<=10; ++y;}
                        if(!(m&top) && choose(cur,p,s,y,s.m)) return true;
                    } else {
                        // All supported non-digs, including inaccessible tucks.
                        for(int y=0;y<=c.n;y++) {
                            if(c.window(y)&s.m) continue;
                            U below=y?c.window(y-1):((top<<10)|(row^(U(1)<<h)));
                            if((below&s.m) && choose(cur,p,s,y,s.m)) return true;
                        }
                    }
                }
                if(hold==cur) break;
            }
        }
        return false;
    }
};

#ifndef LIB_ROUTE
int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    init();
    int t,d,m,n;
    char hold;
    while(cin>>t>>d>>hold>>m>>n) {
        Route s;
        Cap c;
        c.n=n;
        assert(n<=10);
        for(int j=0;j<n;j++) cin>>c.b[j];
        cin>>s.queue>>s.holes>>s.limit>>s.direct;
        assert(cin && s.holes.size()==7 && s.queue.size()>=6);
        assert(t<=8 && d<=6 && s.limit>=9 && s.limit<=12);
        bool ok=s.solve(c,t,d,types.find(hold),m);
        cout<<ok<<" "<<s.nodes;
        reverse(s.path.begin(),s.path.end());
        for(auto a:s.path) cout<<" "<<a.src<<","<<a.p<<","<<a.r<<","<<a.x<<","<<a.y;
        cout<<'\n'<<flush;
    }
}
#endif
