// Capped shortest distance to the next dig. No tape, seed or hidden information.
// Outer model: any grounded placement on the retained bottom K ordinary rows.
// Inner model: direct drops only, requiring the full cap to fit within six rows.
#include <algorithm>
#include <array>
#include <bit>
#include <cassert>
#include <chrono>
#include <iostream>
#include <string>
#include <unordered_map>
#include <vector>

using namespace std;
using U = uint64_t;
constexpr U row = 1023, six = (U(1)<<60)-1, col = six/row;
const string types = "IOTSZJL";
struct Form { int rot,x,anchor; U m; };
vector<Form> shapes[7], digs[7][10];
int slices[1024];

void init() {
    int p;
    Form s;
    for(int j=0;j<162;j++) {
        cin >> p >> s.rot >> s.x >> s.anchor >> s.m;
        assert(cin && p>=0 && p<7 && popcount(s.m)==4);
        shapes[p].push_back(s);
        if(s.anchor>=0) digs[p][s.anchor].push_back(s);
    }
    for(int i=0;i<1024;i++) {
        int run=0;
        for(int x=0;x<10;++x) {
            if((i>>x)&1) run=0;
            else if(run++%4==0) slices[i]++;
        }
    }
}
U sky(U b) {
    b|=b>>10; b|=b>>20;
    return b|(b>>40);
}
struct Board {
    U b;
    int n;
    Board add(U mask, bool inner) const {
        U a=b|mask, f=a&(a>>1);
        f&=f>>2;
        f&=f>>4;
        f&=(a>>8)&(a>>9)&col;
        int kept=inner?n:n-popcount(f);
        while(f) {
            int s=63-countl_zero(f);
            a=(a&((U(1)<<s)-1))|((a>>(s+10))<<s);
            f^=U(1)<<s;
        }
        return {a,kept};
    }
};
struct Action { int p,r,x,y; };
struct Search {
    int q[7], hole;
    bool inner;
    bool cage=false;
    vector<Action> trace;
    // Horizon is relative to the original public queue. Cache the largest
    // number of remaining moves already proved insufficient for each state.
    unordered_map<U,int> failed[6][7];
    long nodes=0;
    bool visit(Board c, int t, int hold, int left) {
        nodes++;
        int cur=q[t+1];
        U occupied=inner?sky(c.b):c.b;
        for(int p:{cur,hold}) {
            for(auto s:digs[p][hole]) if(!(occupied&(s.m>>10))) {
                trace.push_back({p,s.rot,s.x,-1});
                return true;
            }
        }
        if(left==1) return false;
        // All consecutively blocked bottom rows must vanish BEFORE the dig.
        int missing=0;
        for(U a=c.b; (a>>hole)&1; a>>=10) {
            if(slices[a&row]>=left) return false;
            missing+=10-popcount(a&row);
        }
        if(missing>4*(left-1)) return false;
        U key=(U(c.n)<<60)|c.b;
        auto& limit=failed[t][hold][key];
        if(limit>=left) return false;
        limit=left;
        for(int p:{cur,hold}) {
            int next=p==cur?hold:cur;
            auto attempt=[&](Board b, Form s, int y) {
                if(!visit(b,t+1,next,left-1)) return false;
                trace.push_back({p,s.rot,s.x,y});
                return true;
            };
            if(!inner && attempt(c,{},c.n)) return true; // entirely above projection
            U full=(U(1)<<(10*c.n))-1;
            for(auto s:shapes[p]) {
                U m=s.m;
                if(inner) {
                    if(s.anchor==hole && !(occupied&(s.m>>10))) continue;
                    int y=0;
                    while((m&occupied) && m<(U(1)<<50)) {m<<=10; ++y;}
                    if(!(m&occupied) && attempt(c.add(m,true),s,y)) return true;
                } else {
                    // Cells above the projection may provide support.
                    for(int y=0;y<c.n;y++,m<<=10) {
                        U v=m&full;
                        if(v&c.b) continue;
                        // O cannot rotate into a closed pocket. At the floor it must
                        // have entered by falling or by a one-column lateral move.
                        if(cage && p==1 && y==0 && c.n>=3 && ((c.b>>20)&s.m&row)) {
                            U sides=(c.b | (c.b>>10))&row;
                            bool left=s.x==0 || (sides&(U(1)<<(s.x-1)));
                            bool right=s.x==8 || (sides&(U(1)<<(s.x+2)));
                            if(left && right) continue;
                        }
                        U below=c.b<<10 | (row^(U(1)<<hole));
                        if(!(v&below) && ((s.m>>(10*(c.n-y)))==0)) continue;
                        if(attempt(c.add(v,false),s,y)) return true;
                    }
                }
            }
            if(hold==cur) break;
        }
        return false;
    }
    int distance(Board c, int bound) {
        for(int k=1;k<=bound;++k) if(visit(c,0,q[0],k)) {
            assert(int(trace.size())==k);
            reverse(trace.begin(),trace.end());
            return k;
        }
        return bound+1;
    }
};

#ifndef LIB_COST
int main(int argc,char** argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    init();
    string queue;
    int k=argc>1?stoi(argv[1]):6;
    int depth=argc>2?stoi(argv[2]):6;
    assert(1<=k && k<=6 && depth>=1 && depth<=6);
    while(cin>>queue) {
        Search s;
        cin>>s.hole;
        for(int i=0;i<7;i++) s.q[i]=types.find(queue[i]);
        Board cap={0,k};
        for(int i=0;i<6;i++) {
            U m; cin>>m; assert(cin && m<row);
            if(i<k) cap.b|=m<<(10*i);
        }
        s.inner=argc>3 && string(argv[3])=="direct";
        s.cage=argc>3 && string(argv[3])=="cage";
        assert(!s.inner || k==6);
        auto start=chrono::steady_clock::now();
        int d=s.distance(cap,depth);
        auto end=chrono::steady_clock::now();
        cout<<d<<" "<<s.nodes<<" "<<chrono::duration_cast<chrono::microseconds>(end-start).count();
        for(auto a:s.trace) cout<<" "<<a.p<<","<<a.r<<","<<a.x<<","<<a.y;
        cout<<'\n'<<flush;
    }
}
#endif
