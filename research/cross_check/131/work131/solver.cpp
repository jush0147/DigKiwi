// C++17. One instance per line: id, source word, top-down garbage word.
#include <algorithm>
#include <array>
#include <cassert>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include <tuple>
#include <vector>

using namespace std;
using Mask = uint32_t;
using Time = uint16_t;
constexpr Time INF = 400;
constexpr int O = 6;
// Encode both (number of O pairs, 10 * deletions - 2 * pairs).
// At most 300 deletions on the supported 100-hole inputs.
constexpr int STRIDE = 4096;
constexpr Mask ROW = 1023;
constexpr uint64_t BOARD = (1u<<30)-1;
const string KINDS = "ISZTLJO";
int bits(Mask s) { return __builtin_popcount(s); }

struct Move {
    int p;
    Mask shape;
    vector<Mask> routes;
};
vector<Move> moves[10];
vector<Mask> tiles[1024];

// All possible collections of disjoint horizontal dominoes among the gaps.
void dominoes(Mask blocked, Mask chosen=0, int from=0) {
    tiles[blocked].push_back(chosen);
    for (int x=from; x<9; ++x)
        if (!(blocked & (3u<<x))) dominoes(blocked, chosen|(3u<<x), x+2);
}

void init(const char* file) {
    int h,p,n,total=0;
    Mask m;
    ifstream in(file);
    while (in>>h>>p>>m>>n) {
        assert(0<=h && h<10 && 0<=p && p<O && n>0 && bits(m)==3);
        vector<Mask> routes(n);
        for (auto& r: routes) {
            in>>r;
            assert(in && (m&r)==m);
        }
        moves[h].push_back({p,m,move(routes)});
        ++total;
    }
    if (total!=88) throw runtime_error("expected 88 dig templates");
    for (Mask i=0;i<1024;i++) dominoes(i);
}

// a[h] is the earliest lock count for which h can be deferred.
// Each component has its own witness, and can wait arbitrarily long.
struct Times {
    array<Time,7> a;
    Times() { a.fill(INF); }
    Time best() const { return *min_element(a.begin(),a.end()); }
    void merge(const Times& b) {
        for (int i=0;i<7;i++) a[i]=min(a[i],b.a[i]);
    }
};

struct Tape {
    Time next[7][INF+2];
    Time enough[2][5000];
    Time enough_o[2][INF+1];
    int max_o=0, max_value=0, limit=0;
    explicit Tape(const string& src, bool pair) {
        int n=int(src.size());
        limit=n-1;
        if (n==0 || n>INF || src.find_first_not_of(KINDS)!=string::npos)
            throw runtime_error("invalid tape");
        for (int p=0;p<7;p++) {
            next[p][INF+1]=INF;
            for (int i=INF;i>=0;--i)
                next[p][i]=(i<n && src[i]==KINDS[p])?Time(i):next[p][i+1];
        }
        // At time i we have seen i+1 sources with one still deferred.
        // Defer h. Total value locked = sum over this prefix minus value(h).
        for (int h=0;h<2;h++) {
            int os=0, z=0, running=0, value=(pair && h)?2:4, j=0;
            for (int i=0;i<n;i++) {
                os+=(src[i]=='O');
                while (z<=os-h) enough_o[h][z++]=Time(i);
                running+=(pair && src[i]=='O')?2:4;
                while (j<=running-value) enough[h][j++]=Time(i);
            }
            max_o=os;
            max_value=max(max_value,running-value);
            while (z<=INF) enough_o[h][z++]=INF;
            while (j<5000) enough[h][j++]=INF;
        }
    }
    Times start() const {
        Times t;
        for (int h=0;h<7;h++) t.a[h]=next[h][0];
        return t;
    }
    void wait(Times& t) const {
        Time b=t.best();
        for (int h=0;h<7;h++) t.a[h]=min(t.a[h],next[h][b+1]);
    }
    Times dig(const Times& t, int p) const {
        Times out;
        for (int h=0;h<7;h++)
            out.a[h]=min(next[h][t.a[p]+1],next[p][t.a[h]+1]);
        return out;
    }
};

// Exact-key linear probing. A hash collision never merges distinct labels.
struct Slot { uint64_t key; Times t; };
struct Table {
    vector<Slot> slots;
    vector<int> index;
    Table():index(4096,-1) {}
    void clear() {
        fill(index.begin(), index.end(), -1);
        slots.clear();
    }
    size_t locate(uint64_t key) const {
        uint64_t h=key*0x9e3779b97f4a7c15ULL;
        size_t i=(h^(h>>32)) & (index.size()-1);
        while (index[i]>=0 && slots[index[i]].key!=key)
            i=(i+1)&(index.size()-1);
        return i;
    }
    void add(Mask s,int k,const Times& t) {
        if (slots.size()*10>index.size()*7) {
            index.assign(index.size()*2,-1);
            for (size_t i=0;i<slots.size();i++) index[locate(slots[i].key)]=int(i);
        }
        uint64_t key=(uint64_t(k)<<30)|s;
        int& pos=index[locate(key)];
        if (pos<0) {
            pos=int(slots.size());
            slots.push_back({key,t});
        } else slots[pos].t.merge(t);
    }
};

struct Label {
    Mask s;
    int k;
    Times t;
    int link;
};

struct Solve {
    bool pair, route, dominance, terminal, free_choice;
    Tape tape;
    Table after,before;
    vector<int>& head;
    vector<Label> todo;
    Solve(const string& src, const string& mode, bool prune, vector<int>& buckets)
        : pair(mode=="pair"), route(pair || mode=="reach"), dominance(prune),
          terminal(mode=="terminal"), free_choice(mode=="free"), tape(src,pair),
          head(buckets) {}

    // Only the n old rows (at indices 0..n-1) may be billed.
    // For pair, the order matters: an intermediate deletion can bring
    // previously nonadjacent rows together. Otherwise use sorted order.
    void erase(Mask s,int k,int first,int n,int x,int d,const Times& t) {
        if (k%STRIDE+bits(s)+d>tape.max_value) return;
        if (!(s&(1u<<x))) before.add(s,k,t);
        for (int y=first;y<n;y++) {
            int u=10*y;
            if (!(s>>u)) break; // Removing trailing zero rows cannot help.
            Mask rem=(s&((1u<<u)-1))|((s>>(u+10))<<u);
            if (!pair) {
                erase(rem,k+10,y,n-1,x,d,t);
                continue;
            }
            Mask row=(s>>u)&ROW;
            Mask below=y?(s>>(u-10))&ROW:ROW;
            Mask above=(s>>(u+10))&ROW;
            // Exactly 10 - popcount(row) more units become due.
            if (k%STRIDE+bits(s)+d+10-bits(row)>tape.max_value) continue;
            int budget=2*(tape.max_o-k/STRIDE);
            for (Mask down:tiles[row|below]) {
                if (bits(down)>budget) continue;
                Mask r=y?rem|(down<<(u-10)):rem;
                for (Mask up:tiles[row|above|down]) {
                    int gift=bits(up|down);
                    if (gift>budget) continue;
                    int key=k+10-gift+STRIDE*(gift/2);
                    erase(r|(up<<u),key,0,n-1,x,d,t);
                }
            }
        }
    }
    void prepare(int d,int x) {
        before.clear();
        for (auto& item:after.slots) {
            tape.wait(item.t);
            erase(item.key&BOARD,int(item.key>>30),0,3,x,d,item.t);
        }
        todo.clear();
        for (auto& item:before.slots) {
            Mask s=item.key&BOARD;
            int k=int(item.key>>30);
            int need=k%STRIDE+bits(s)+d;
            assert(need<5000);
            for (int h=0;h<7;h++) {
                auto& a=item.t.a[h];
                if (!terminal) a=max(a,tape.enough[h==O][need]);
                if (pair) a=max(a,tape.enough_o[h==O][k/STRIDE]);
            }
            if (item.t.best()!=INF) todo.push_back({s,k,item.t,-1});
        }
        // Every possible dominator is earlier: proper subsets have smaller
        // integer masks. Sorting never uses hash iteration order.
        sort(todo.begin(),todo.end(),[](const Label& a,const Label& b){
            return tie(a.k,a.s)<tie(b.k,b.s);
        });
    }
    bool prune(Label& z) {
        Mask top=z.s>>10;
        for (Mask sub=top;;sub=(sub-1)&top) {
            for (int j=head[sub];j!=-1;j=todo[j].link) {
                const Label& b=todo[j];
                if ((b.s&z.s)!=b.s || b.k%STRIDE>z.k%STRIDE) continue;
                for (int h=0;h<7;++h)
                    if (b.t.a[h]<=z.t.a[h]) z.t.a[h]=INF;
                if (z.t.best()==INF) return true;
            }
            if (!sub) break;
        }
        return false;
    }
    void run(const string& id,const string& word) {
        if (word.size()>100) throw runtime_error("at most 100 holes");
        after.add(0,0,tape.start());
        for (int d=0;d<int(word.size());d++) {
            int x=word[d]-'0';
            if (x<0 || x>9 || (d && word[d]==word[d-1]))
                throw runtime_error("invalid holes");
            prepare(d,x);
            after.clear();
            int best=INF,kept=0;
            for (int j=0;j<int(todo.size());j++) {
                auto& z=todo[j];
                if (dominance && prune(z)) continue;
                ++kept;
                z.link=head[z.s>>10];
                head[z.s>>10]=j;
                for (const auto& m:moves[x]) {
                    if (z.s&m.shape) continue;
                    if (route && none_of(m.routes.begin(),m.routes.end(),
                            [&](Mask r){return !(r&z.s);})) continue;
                    auto t=tape.dig(z.t,m.p);
                    if (free_choice) {
                        t.a.fill(z.t.best()<tape.limit ? z.t.best()+1 : INF);
                    }
                    int finish=t.best();
                    if (finish==INF) continue;
                    // Terminal allows setup credit to be borrowed until
                    // the end of the prefix. Do not propagate this payment.
                    if (terminal) {
                        int need=z.k+bits(z.s)+d;
                        finish=max(finish,int(tape.enough[0][need])+1);
                    }
                    best=min(best,finish);
                    after.add(z.s|m.shape,z.k,t);
                }
            }
            for (auto& z:todo) head[z.s>>10]=-1;
            cout<<id<<','<<d+1<<','<<best<<','<<before.slots.size()<<','
                <<kept<<','<<after.slots.size()<<'\n';
        }
        cout.flush();
    }
};

int main(int argc,char** argv) {
    if (argc<3 || argc>4) return 1;
    init(argv[1]);
    string mode=argv[2];
    if (mode!="area" && mode!="reach" && mode!="pair" &&
        mode!="terminal" && mode!="free") return 1;
    if (argc==4 && string(argv[3])!="unpruned") return 1;
    vector<int> buckets(1<<20,-1); // Cleared incrementally after each layer.
    string id,src,word;
    while (cin>>id>>src>>word) {
        Solve solver(src,mode,argc==3,buckets);
        solver.run(id,word);
    }
}
