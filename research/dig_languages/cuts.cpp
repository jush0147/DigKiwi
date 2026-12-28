// A deterministic prefix traversal. Every state carries the sets of
// ancestors at each earlier depth that can reach it for this exact word.
#include <algorithm>
#include <array>
#include <bit>
#include <cassert>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <map>
#include <sstream>
#include <string>
#include <unordered_map>
#include <vector>
using namespace std;
using Board = uint32_t;
using Mask = uint16_t;
using Key = uint64_t;
const string P="IJLSTZ";

struct Edge { int x; Board b; };
using Library = unordered_map<Key, vector<Edge>>;
Library lib;
Key key(int used,Board b,int j){return ((Key(used)<<30)|b)*6+j;}
int mode;
void load(){
    ifstream in("target/table");
    assert(in.good());
    string line;
    while(getline(in,line)){
        istringstream s(line);
        int a,j,x,g; Board b,z;
        s>>a>>b>>j;
        auto &tab=lib[key(a,b,j)];
        while(s>>x>>z>>g) if(g>=mode) tab.push_back({x,z});
    }
}

struct Node{
    Board b=0;
    array<Mask,6> ancestors{};
};
using Layer=vector<Node>;
struct Family {
    vector<Mask> sets;
    int words=0;
    void add(Mask m) {
        assert(m);
        ++words;
        for(auto q:sets) if((m&q)==q)return;
        erase_if(sets,[&](Mask q){return (q&m)==m;});
        sets.push_back(m);
    }
    void merge(const Family &other){
        for(auto m:other.sets)add(m);
    }
    bool hits(Mask m) const {
        for(auto q:sets)if(!(m&q))return false;
        return true;
    }
    // Maximum number of pairwise disjoint support sets.
    int packing(size_t i=0, Mask taken=0) const {
        if(i==sets.size())return 0;
        int without=packing(i+1,taken);
        if(taken&sets[i])return without;
        return max(without,1+packing(i+1,taken|sets[i]));
    }
    int width(int size) const {
        if(sets.empty())return 0;
        if(sets.size()==1)return 1;
        if(all_of(sets.begin(),sets.end(),[](Mask m){return has_single_bit(m);}))
            return sets.size();
        int best=size;
        for(int i=1;i<(1<<size);++i){
            int n=popcount(unsigned(i));
            if(n<best && hits(i))best=n;
        }
        return best;
    }
};
using Record=map<string,Family>;
struct Frame { Record futures; };
array<Frame,7> path;
string pieces,holes;
struct Count{
    uint64_t nodes=0, boards=0;
    int maxsize=0;
};
array<Count,7> count_by_depth;
struct Summary {
    array<uint64_t,13> hist{};
    uint64_t words=0,raw=0,choices=0;
    int peak=0;
    string example;
    void add(int size,const Family &f,string suffix){
        int k=f.width(size);
        assert(k>=1 && k<=size);
        hist[k]++;if(suffix!="*")words+=f.words;raw+=size;++choices;
        if(k>peak) {peak=k;example=pieces+" "+holes+" "+suffix;}
    }
};
map<string,Summary> totals;
ofstream trace,solutions;
array<Mask,6> undominated{};
// For one fixed next piece retain every board maximal for the set of
// possible next columns. Ties survive. Each cut is tested in isolation.
Mask maximal(const Layer &s,int used,int j,int last){
    if(s.size()==1)return 1;
    array<Mask,12> cover{};
    for(int i=0;i<int(s.size());++i)
        for(auto [x,v]:lib.at(key(used,s[i].b,j)))
            if(x!=last) cover[i]|=1<<x;
    Mask ok=0;
    for(int i=0;i<int(s.size());++i){
        bool best=true;
        for(int k=0;k<int(s.size());++k)
            if(cover[i]!=cover[k] && (cover[i]&cover[k])==cover[i])best=false;
        if(best)ok|=1<<i;
    }
    return ok;
}
string name(char kind,int r,int n){return string(1,kind)+to_string(r)+to_string(n);}
void inspect(int r,int size){
    const auto &tab=path[r].futures;
    if(tab.empty())return;
    Family everything;
    for(const auto &[w,f]:tab){
        int n=r+w.size();
        totals[name('F',r,n)].add(size,f,w);
        everything.merge(f);
        if(f.packing()<f.width(size)){
            totals[name('G',r,n)].add(size,f,w);
            assert(f.width(size)==2 && f.packing()==1 && f.sets.size()==3);
            assert(r==5 && n==6 && w=="I");
        }
        // Hitting requirements for all nonempty prefixes of this suffix.
        Family joint=f;
        for(int k=1;k<int(w.size());++k) joint.merge(tab.at(w.substr(0,k)));
        if(n>r+1){joint.words=f.words; totals[name('J',r,n)].add(size,joint,w);}
        if(n==r+2 && size==2){
            const auto &first=tab.at(w.substr(0,1));
            if(first.width(size)==1 && first.sets[0]!=3 && joint.width(size)==2)
                totals[name('D',r,n)].add(size,f,w);
        }
        if(f.width(size)>1 || joint.width(size)>1){
            trace<<pieces<<' '<<holes<<' '<<w<<' '<<size<<' '<<f.words<<' '<<f.width(size)<<' '<<joint.width(size);
            for(auto m:f.sets)trace<<' '<<m;
            trace<<'\n';
        }
    }
    totals[name('U',r,r)].add(size,everything,"*");
}
void visit(int used,const Layer &s){
    int d=pieces.size(),last=d?holes.back()-'0':-1;
    assert(s.size() && s.size()<=12);
    auto &cnt=count_by_depth[d];
    cnt.nodes++;cnt.boards+=s.size();cnt.maxsize=max(cnt.maxsize,int(s.size()));
    int passes=0;
    for(int r=1;r<d;++r){
        Mask m=0;
        for(const auto &v:s)m|=v.ancestors[r];
        path[r].futures[pieces.substr(r)].add(m);
        if(m&undominated[r])passes|=1<<(r-1);
    }
    if(d==6){
        assert(passes&16);
        solutions<<pieces<<' '<<holes<<' '<<passes<<'\n';
        return;
    }
    for(int j=0;j<6;++j)if(!(used>>j&1)){
        undominated[d]=maximal(s,used,j,last);
        array<Layer,10> children;
        for(int i=0;i<int(s.size());++i){
            const auto &u=s[i];
            for(auto [x,b]:lib.at(key(used,u.b,j))){
                if(x==last)continue;
                auto &c=children[x];
                auto pos=find_if(c.begin(),c.end(),[&](const Node &v){return v.b==b;});
                if(pos==c.end()){
                    c.push_back(Node{b,{}});
                    pos=prev(c.end());
                }
                for(int r=1;r<d;++r)pos->ancestors[r]|=u.ancestors[r];
                pos->ancestors[d]|=1<<i;
            }
        }
        pieces.push_back(P[j]);
        for(int x=0;x<10;++x)if(!children[x].empty()){
            auto &c=children[x];
            sort(c.begin(),c.end(),[](auto &a,auto &b){return a.b<b.b;});
            holes.push_back('0'+x);
            visit(used|(1<<j),c);
            holes.pop_back();
        }
        pieces.pop_back();
    }
    if(d)inspect(d,s.size());
    path[d].futures.clear();
}
int main(int argc,char **argv){
    assert(argc==2);mode=stoi(argv[1]);assert(mode>=0&&mode<=2);
    trace.open("target/trace"+to_string(mode));assert(trace.good());
    solutions.open("target/solutions"+to_string(mode));assert(solutions.good());
    load();visit(0,Layer{Node{}});
    for(int i=0;i<=6;++i){
        auto &c=count_by_depth[i];
        cout<<"depth "<<i<<" "<<c.nodes<<" "<<c.boards<<" "<<c.maxsize<<"\n";
    }
    for(auto &[k,t]:totals){
        cout<<k<<" "<<t.choices<<" "<<t.raw<<" "<<t.words<<" "<<t.peak<<" "<<t.example;
        for(int i=1;i<=t.peak;++i)cout<<" "<<t.hist[i];
        cout<<"\n";
    }
}
