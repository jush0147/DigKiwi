#include <algorithm>
// Search a fixed range of horizons 3..6. A reported 7 means >= 7.
// Compile with assertions enabled. See THEORY.md for both enclosures.
#include <cassert>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>
#include <map>
using namespace std;
using U=__uint128_t;
using Mask=uint64_t;
constexpr int ROW=1023;
const string pc="IJLOSTZ";
struct Tile{
    Mask m;
    int r,x;
    U above;
};
vector<Tile> dig[10][7],anypos[7];
int capacity[7];
U shadow(U m){
    U s=m;
    for(int i=0;i<4;i++)s|=s<<(10<<i);
    return s;
}
void load(const char* file){
    ifstream in(file);
    char p;
    int r,x;
    Mask m;
    while(in>>p>>r>>x>>m){
        int k=pc.find(p);
        anypos[k].push_back({m,r,x,shadow(m)});
        for(auto a=m;a;a>>=10)capacity[k]=max(capacity[k],__builtin_popcount(a&ROW));
        if(__builtin_popcount(m&ROW)==1){
            dig[__builtin_ctz(m&ROW)][k].push_back({m>>10,r,x,shadow(m>>10)});
        }
    }
    assert(anypos[0].size()==17);
}
Mask omit(Mask s,int y){
    int u=10*y;
    return (s&((Mask(1)<<u)-1))|((s>>(u+10))<<u);
}
struct Word{
    int p[6]={},n=0;
    string str()const{string s;for(int i=0;i<n;i++)s+=pc[p[i]];return s;}
};
// Source enumeration and geometry are separate. Each lock chooses
// either a deferred piece or the next source and defers the other.
vector<Word> words;
map<string,int> index_of;
struct Bag{
    string s;
    vector<int> w[7];
    void add(Word word,int h){
        int n=word.n;
        if(n>=3){
            auto it=index_of.emplace(word.str(),words.size());
            if(it.second)words.push_back(word);
            w[n].push_back(it.first->second);
        }
        if(n==6)return;
        int next=pc.find(s[n+1]);
        word.n++;
        word.p[n]=h;add(word,next);
        word.p[n]=next;add(word,h);
    }
};
vector<Bag> bags;
void init(){
    string s=pc;
    do{
        if(s.substr(0,2)=="SZ"||s.substr(0,2)=="ZS")continue;
        Bag b;
        b.s=s;b.add(Word(),pc.find(s[0]));bags.push_back(move(b));
    }while(next_permutation(s.begin(),s.end()));
}
#include "motion.hpp"
struct Role{
    int p,h,remain;
    bool isdig;
};
struct Answer{
    int found=-1;
    string moves;
};
int holes[3];
Role seq[6];
int n;
bool low_only=false;
int failed;
string keys;
long long nodes[3][7]={},tests[3][7]={};
// With two digs and at most three setups the ordinary mass before
// dig three is <= 18. If three footprints cannot coexist, there must
// be exactly one erasure. Return possible row bits, or 8 for no constraint.
int possible(int p,int q,int r){
    int out=0;
    for(auto a:dig[holes[0]][p])for(auto b:dig[holes[1]][q])for(auto c:dig[holes[2]][r]){
        if(!(a.m&b.m)&&!((a.m|b.m)&c.m))return 8;
        for(int y=0;y<3;y++){
            if(!(a.m&b.m)&&!(omit(a.m|b.m,y)&c.m))out|=1<<y;
            if(!(b.m&c.m)&&!(omit(a.m,y)&(b.m|c.m)))out|=1<<y;
        }
    }
    return out;
}
enum Mode { Straight, Ground, Sonic };
// Search grounded sequences first. Test movement only on a complete
// sequence. If it fails at j, changing later placements cannot help.
template<Mode mode>
bool dfs(U s,int i,int need,int g){
    nodes[mode][n]++;
    auto [p,h,rem,is_dig]=seq[i];
    if(need!=8){
        int keep=0;
        for(int y=0;y<=2;y++)if((need>>y&1)&&__builtin_popcount((s>>(10*y))&ROW)+rem>=10)keep|=1<<y;
        if(!keep)return false;
        need=keep;
    }
    auto place=[&](const Tile& t,int y){
        if(failed<i)return false;
        failed=n;
        path[i]={s,p,h,g,t,is_dig?-1:y,!((s>>(10*y))&t.above)};
        if(i+1==n){
            if(mode==Ground)return true;
            keys.clear();
            for(int j=0;j<n;j++){
                string k=move_keys(path[j]);
                if(k.empty()){failed=j;return false;}
                keys+=pc[path[j].p]+k;
            }
            return true;
        }
        U v=s|(U(t.m)<<(10*y));
        // A full row could only be one that the new piece touches.
        for(int j=y;j<y+4&&j<=10;j++){
            int u=j*10;
            if(((v>>u)&ROW)==ROW){
                if(need!=8&&!(need>>j&1))return false;
                v=(v&((U(1)<<u)-1))|((v>>(u+10))<<u);
                if(low_only && (v>>70))return false;
                return dfs<mode>(v,i+1,8,g-int(is_dig));
            }
        }
        if(low_only && (v>>70))return false;
        return dfs<mode>(v,i+1,need,is_dig?g-1:9);
    };
    if(is_dig){
        for(const auto& t:dig[h][p])
            if(!(s&(mode!=Straight?t.m:t.above))&&place(t,0))return true;
    }else{
        for(const auto& t:anypos[p]){
            for(int y=0;y<=10;y++){
                int u=y*10;
                if(y&&!(s&(U(t.m)<<(u-10)))){if(!(s>>(u-10)))break;continue;}
                // The sole bottom cell over the hole can still stop at
                // row zero if an overhang is supported by another cell.
                if(!y&&(t.m&ROW)==(1u<<h)&&!(s&(t.m>>10)))continue;
                if((s>>u)&(mode!=Straight?t.m:t.above))continue;
                if(place(t,y))return true;
                if(mode==Straight)break;
            }
        }
    }
    return false;
}
template<Mode mode>
Answer test(const Word& w){
    n=w.n;
    tests[mode][n]++;
    if(dig[holes[2]][w.p[n-1]].empty())return {0,{}};
    for(int a=0;a<n-2;a++)for(int b=a+1;b<n-1;b++){
        int need=possible(w.p[a],w.p[b],w.p[n-1]);
        if(!need)continue;
        int rem=0;
        for(int i=n-1;i>=0;--i){
            bool d=i==a||i==b||i==n-1;
            int j=(i>a)+(i>b);
            int p=w.p[i];
            if(i!=n-1)rem+=d?min(3,capacity[p]):capacity[p];
            seq[i]={p,holes[j],rem,d};
        }
        failed=n;
        if(dfs<mode>(0,0,need,9))return {1,mode==Ground?w.str():keys};
    }
    return {0,{}};
}
template<Mode mode>
pair<int,string> solve(const Bag& bag, vector<Answer>& table,int hi=6){
    for(int t=3;t<=hi;t++)for(int key:bag.w[t]){
        Answer& v=table[key];
        if(v.found<0)v=test<mode>(words[key]);
        if(v.found)return {t,v.moves};
    }
    return {7,"-"};
}
int main(int argc,char** argv){
    if(argc!=5||stoi(argv[3])<=0)return 1;
    string method=argv[4];
    if(method!="low" && method!="relax" && method!="reflect")return 1;
    low_only=method=="low";
    load(argv[1]);
    read_poses(argv[1]);
    if(method=="reflect"){
        // Change only I's 90 degree kick priority. The offsets stay fixed.
        for(auto& r:pieces[0].rot)for(int turn:{0,1}){
            auto& k=r.kicks[turn];
            assert(k.n==5);
            for(int i:{1,3}){
                swap(k.dy[i],k.dy[i+1]);
                swap(k.dx[i],k.dx[i+1]);
            }
        }
    }
    init();
    assert(bags.size()==4800);
    for(int j=stoi(argv[2]);j<1000;j+=stoi(argv[3])){
        holes[0]=j/100;holes[1]=j/10%10;holes[2]=j%10;
        if(holes[0]==holes[1]||holes[1]==holes[2])continue;
        vector<Answer> t(words.size()),g(words.size()),e(words.size());
        for(auto& b:bags){
            auto [hi,r]=solve<Straight>(b,t);
            auto [lo,l]=solve<Ground>(b,g,hi-1);
            auto [a,m]=lo<hi?solve<Sonic>(b,e,hi-1):make_pair(7,string("-"));
            assert(a>=min(hi,lo));
            if(!low_only){
                cout<<min(a,hi)<<min(hi,lo)<<hi;
                continue;
            }
            cout<<j<<' '<<b.s<<' '<<hi<<' '<<r<<' '<<min(hi,lo)<<' '<<min(a,hi)<<' '<<(a<hi?m:"-")<<'\n';
        }
        if(!low_only)cout<<'\n';
        cout.flush();
    }
    cerr<<"BFS "<<searches<<"\n";
    for(int m=0;m<3;m++)for(int k=3;k<=6;k++)cerr<<m<<' '<<k<<' '<<tests[m][k]<<' '<<nodes[m][k]<<'\n';
}
