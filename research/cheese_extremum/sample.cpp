// Geometric necessary test for 115 locks, conditional on O late in bag 17.
// A set at layer i contains (eleven rows of dig/setup residues, deferred source).
#include <algorithm>
#include <array>
#include <cassert>
#include <cstdint>
#include <iostream>
#include <random>
#include <string>
#include <vector>
using namespace std;
using U = uint64_t;
constexpr int O = 6;
using Board = __uint128_t;
constexpr int HEIGHT=11, BITS=10*HEIGHT;
constexpr Board MASK = (Board(1)<<BITS)-1;
using Bag = array<int,7>;
vector<U> moves[6][10];

void init() {
    // I S Z T L J. Lowest mino in the garbage is omitted.
    auto add = [](int p, int tip, int a, int b=0, int c=0) {
        for (int x=0; ((a|b|c)<<x)<1024; ++x)
            moves[p][tip+x].push_back(U(a|(b<<10)|(c<<20))<<x);
    };
    add(0,0,1,1,1); add(1,1,3,1); add(2,0,3,2);
    add(3,0,3,1); add(3,1,7); add(3,1,3,2);
    add(4,0,7); add(4,1,2,3); add(5,2,7); add(5,0,1,3);
}

struct Generator {
    mt19937_64 rng;
    int draw(U n) {
        U r;
        do { r=rng(); } while (r < (U(0)-n)%n);
        return int(r%n);
    }
    Bag bag() {
        Bag b={0,1,2,3,4,5,O};
        for(int i=6;i>0;--i) swap(b[i], b[draw(i+1)]);
        return b;
    }
    void sample(int* src, int* holes) {
        for(int i=0;i<17;++i) {
            Bag b;
            do { b=bag(); } while (
                (i==0 && ((b[0]==1 && b[1]==2)||(b[0]==2 && b[1]==1))) ||
                (i==16 && find(b.begin(),b.begin()+4,O)!=b.begin()+4));
            copy(b.begin(),b.end(),src+i*7);
        }
        for(int i=0;i<100;++i) {
            do { holes[i]=(draw(18)+1)/2; } while(i && holes[i]==holes[i-1]);
        }
    }
};

Board clear_rows(Board b) {
    Board t=0;
    for(int k=BITS-10;k>=0;k-=10) {
        int r=int((b>>k)&1023);
        if(r!=1023) t=(t<<10)|r;
    }
    return t;
}

struct Result { int depth; bool limit; uint64_t work; };
Result test(const int* src, const int* holes, uint64_t limit, bool loose=false) {
    vector<Board> layer={Board(src[0])<<BITS}, next;
    int non_o=src[0]!=O, best=0;
    uint64_t work=0;
    for(int i=1;i<=115 && !layer.empty();++i) {
        non_o += src[i]!=O;
        next.clear();
        if(work+layer.size()>limit) return {best,true,work};
        work+=layer.size();
        for(Board state:layer) {
            int held=int(state>>BITS);
            Board b=state&MASK;
            for(int choice=0;choice<1+(held!=src[i]);++choice) {
                int p=choice ? src[i] : held;
                int keep=choice ? held : src[i];
                int d=non_o-(keep!=O);
                if(i-d>15) continue;
                auto emit=[&](Board m) {
                    next.push_back((Board(keep)<<BITS)|clear_rows(b|m));
                    best=max(best,d);
                };
                if(p!=O) {
                    for(U m:moves[p][holes[d-1]]) if(!(m&b)) emit(m);
                } else {
                    // Negative control: allow an O lock to leave no cells.
                    if(loose) emit(0);
                    for(int x=0;x<9;++x) {
                        Board foot=Board(3)<<x;
                        for(int y=0;y<=HEIGHT;++y,foot<<=10) {
                            if(y && !(b&(foot>>10))) continue;
                            if(y==HEIGHT) return {best,true,work};
                            Board m=foot|(foot<<10);
                            if(b&m) continue;
                            // No clipping. The first branch that might cross
                            // row 10 makes the *whole* input inconclusive.
                            if(y+2>HEIGHT) return {best,true,work};
                            emit(m);
                        }
                    }
                }
            }
        }
        sort(next.begin(),next.end());
        next.erase(unique(next.begin(),next.end()),next.end());
        layer.swap(next);
    }
    return {best,false,work};
}

int main(int argc,char** argv) {
    init();
    int src[119],holes[100];
    if(argc==2 && string(argv[1])=="--witness") {
        string pieces,word;
        while(cin>>pieces>>word) {
            assert(pieces.size()>=116 && word.size()==100);
            int count=0;
            for(int i=0;i<116;++i) {
                auto p=string("ISZTLJO").find(pieces[i]);
                assert(p!=string::npos);
                src[i]=int(p);
                count+=src[i]!=O;
            }
            assert(count==100 && word.find_first_not_of("0123456789")==string::npos);
            for(int i=0;i<100;++i) holes[i]=word[i]-'0';
            auto r=test(src,holes,10000000);
            cout<<r.depth<<' '<<r.limit<<' '<<r.work<<'\n';
            assert(r.depth==100 && !r.limit);
        }
        return 0;
    }
    if(argc!=5) return 1;
    assert(string(argv[4])=="loose" || string(argv[4])=="samples");
    bool loose=string(argv[4])=="loose";
    int start=stoi(argv[1]), count=stoi(argv[2]), n=stoi(argv[3]);
    for(int batch=start;batch<start+count;++batch) {
        Generator g{mt19937_64(0xC4EE5E100ULL+batch)};
        array<int,101> hist={},unknown={};
        uint64_t work=0;
        for(int i=0;i<n;++i) {
            g.sample(src,holes);
            auto r=test(src,holes,2000000,loose);
            ++(r.limit?unknown:hist)[r.depth];
            work+=r.work;
        }
        cout<<batch<<','<<n<<','<<work;
        for(int v:hist) cout<<','<<v;
        for(int v:unknown) cout<<','<<v;
        cout<<endl;
    }
}
