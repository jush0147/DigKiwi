// Astra 2. Extends ../three_digs/search.cpp to simultaneous clears,
// common public prefixes and nonanticipating policies. Keep asserts on.
#include <array>
#include <tuple>
#include <algorithm>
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

        if(__builtin_popcount(m&ROW)==1){
            dig[__builtin_ctz(m&ROW)][k].push_back({m>>10,r,x,shadow(m>>10)});
        }
    }
    assert(anypos[0].size()==17);
}
struct Word{
    int p[6]={},n=0;
    int rest()const{int v=21;for(int t:p)v-=t;return v;}
    string str()const{string s;for(int i=0;i<n;i++)s+=pc[p[i]];return s;}
};
// Source enumeration and geometry are separate. Each lock chooses
// either a deferred piece or the next source and defers the other.
vector<Word> words;
map<string,int> index_of;
struct Bag{
    string s;
    vector<int> w;
    void add(Word word,int h){
        int n=word.n;
        if(n==6){
            auto it=index_of.emplace(word.str(),words.size());
            if(it.second)words.push_back(word);
            w.push_back(it.first->second);
            return;
        }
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
#include "../three_digs/motion.hpp"
struct Role{
    int p,h;
    bool d;
};
int holes[3];
int n;
Step trace[8];
using Prefix=pair<int,int>;
using Routes=map<Prefix,string>;
using Seven=array<string,7>;
Routes* collect;
Prefix need,current;
// Canonical shape + left edge + lowest row (-1 for a dig).
int code(int p,const Tile& t,int y){
    return 1+(((p*4+t.r)*10+t.x)*16+y+1);
}
int kind(int c){assert(c);return (c-1)/640;}
Role seq[8];
int failed,stamp;
int ok[8][1024]={};
long long nodes=0, tests=0;
bool upper,detail;
int cover=0;
// For the seven-only policy, require the very same six placements
// to work for every last piece in cover. This is constructive only.
string tails(U s,int g){
    string result;
    for(int v=0;v<7;v++)if(cover>>v&1){
        int h=holes[2];
        string k;
        for(auto& t:dig[h][v]){
            if(s&t.m)continue;
            k=move_keys({s,v,h,g,t,-1,!(s&t.above)});
            if(!k.empty())break;
        }
        if(k.empty())return "";
        result+=pc[v]+k;
    }
    return result;
}
string keys;
vector<int> bottom[7];
// Project to the lowest ordinary row. At the first erasure of that
// row, immediately allow every future move. False is conclusive.
bool possible(int i,int b){
    auto& memo=ok[i][b];
    if(abs(memo)==stamp)return memo>0;
    auto [p,h,d]=seq[i];
    auto trial=[&](int m){
        return !(m&b) && (i==n-1 || (m|b)==ROW || possible(i+1,m|b));
    };
    if(d){
        for(auto& t:dig[h][p])if(trial(t.m&ROW)){memo=stamp;return true;}
    }else{
        for(int m:bottom[p])if(trial(m)){memo=stamp;return true;}
    }
    memo=-stamp;
    return false;
}
bool dfs(U s,int i,int g,int k,bool wild){
    // Delay the projection test until after any fixed prefix.
    if(!(i==0&&need.first)&&!(i==1&&need.second)&&!possible(i,s&ROW))return false;
    ++nodes;
    auto [p,h,d]=seq[i];
    auto place=[&](const Tile& t,int y){
        if(failed<i)return false;
        if(i<2){
            int c=code(p,t,d?-1:y);
            int target=i?need.second:need.first;
            if(target&&target!=c)return false;
            (i?current.second:current.first)=c;
            if(i&&collect&&collect->count(current))return false;
        }
        failed=n;
        trace[i]={s,p,h,g,t,d?-1:y,wild||!((s>>(10*y))&t.above)};
        if(i==n-1){
            string suffix;
            if(cover){
                suffix=tails(s,g);
                if(suffix.empty())return false;
            }
            keys.clear();
            for(int j=0;j<n-int(cover!=0);j++){
                string m=move_keys(trace[j]);
                if(m.empty()){failed=j;return false;}
                keys+=pc[trace[j].p]+m;
            }
            keys+=suffix;
            if(collect){
                // A single line per pair of initial footprints suffices.
                collect->emplace(current,keys);
                failed=1;
                return false;
            }
            return true;
        }
        U v=s|(U(t.m)<<(10*y));
        // Keep k trusted rows. Above them the upper solver may erase
        // everything, ignore movement and allow unsupported setups.
        bool clip=wild||((t.m>>(10*min(4,k-y)))!=0);
        if(clip&&!upper)return false;
        v&=(U(1)<<(10*k))-1;
        int c=0;
        for(int j=min(y+3,k-1);j>=y;j--){
            int u=j*10;
            if(((v>>u)&ROW)==ROW){
                v=(v&((U(1)<<u)-1))|((v>>(u+10))<<u);
                c++;
            }
        }
        if(!upper && v>>70)return false;
        return dfs(v,i+1,d?g-1:c?g:9,k-c,clip);
    };
    if(d){
        for(const auto& t:dig[h][p])if(!(s&t.m)&&place(t,0))return true;
    }else{
        for(const auto& t:anypos[p]){
            for(int y=0;y<=k;y++){
                int u=y*10;
                if(y&&!(s&(U(t.m)<<(u-10)))&&!wild){if(!(s>>(u-10)))break;continue;}
                if(!y&&(t.m&ROW)==(1u<<h)&&!(s&(t.m>>10)))continue;
                if((s>>u)&t.m)continue;
                if(place(t,y))return true;
            }
        }
    }
    return false;
}
string test(const Word& w,int last,int pen=-1,Prefix pre={},Routes* all=nullptr){
    n=pen<0?7:8;
    ++tests;
    if(dig[holes[2]][last].empty())return "-";
    need=pre;
    collect=all;
    auto piece=[&](int i){return i==n-1?last:i==6?pen:w.p[i];};
    for(int a=0;a<n-2;a++)for(int b=a+1;b<n-1;b++){
        if(pre.first&&(((pre.first-1)%16==0)!=(a==0)))continue;
        if(pre.second&&(((pre.second-1)%16==0)!=(a==1||b==1)))continue;
        if(dig[holes[0]][piece(a)].empty()||dig[holes[1]][piece(b)].empty())continue;
        for(int i=0;i<n;i++){
            seq[i]={piece(i),holes[(i>a)+(i>b)],i==a||i==b||i==n-1};
        }
        ++stamp;
        failed=n;
        if(dfs(0,0,9,11,false))return keys;
    }
    return "-";
}
map<pair<int,int>,Routes> seven;
map<tuple<int,int,Prefix>,pair<string,Prefix>> eight;
// On the first eight draws the last two locks must use v and rest
// in one of two orders. Prefix zero means the placement is free.
string extend(int t,int v,Prefix pr){
    auto& w=words[t];
    if(pr.first&&kind(pr.first)!=w.p[0])return "-";
    if(pr.second&&kind(pr.second)!=w.p[1])return "-";
    auto& [r,m]=eight[{t,v,pr}];
    if(r.empty()){
        int z=w.rest();
        r=test(w,z,v,pr);
        if(r=="-"&&z!=v)r=test(w,v,z,pr);
        m=current;
    }
    current=m;
    return r;
}
Prefix public_part(const Bag& b,Prefix k){
    if(pc[kind(k.first)]==b.s[1])k.second=0;
    return k;
}
int bits(const Seven& r){
    int mask=0;
    for(int v=0;v<7;v++)if(!r[v].empty())mask|=1<<v;
    return mask;
}
map<int,string> base;
map<pair<int,int>,string> late;
int count(int m){return __builtin_popcount(m);}
string late_policy(const Bag& b,int goal){
    if(!goal)return "-";
    int last=__builtin_ctz(goal);
    for(int v=0;v<7;v++)if(goal>>v&1){
        auto width=[](int p){return count(dig[holes[2]][p][0].m&ROW);};
        if(width(v)>width(last))last=v;
    }
    for(int t:b.w){
        auto& r=late[{t,goal}];
        if(r.empty()){
            cover=goal;
            r=test(words[t],last);
            cover=0;
        }
        if(r!="-")return r;
    }
    return "-";
}
void solve(const Bag& b){
    for(int t:b.w){
        auto& r=base[t];
        if(r.empty())r=test(words[t],words[t].rest());
        if(r!="-"){
            cout<<" 127 7";
            if(!upper)cout<<" "<<r;
            return;
        }
    }
    map<Prefix,Seven> family;
    int goal=0;
    for(int t:b.w)for(int v=0;v<7;v++){
        auto [it,inserted]=seven.try_emplace({t,v});
        auto& all=it->second;
        if(inserted)test(words[t],v,-1,{},&all);
        if(!all.empty())goal|=1<<v;
        for(auto& [k,r]:all){
            auto& slot=family[public_part(b,k)][v];
            if(slot.empty())slot=r;
        }
    }
    if(detail){
        // All observational prefixes that can score even one seven.
        cout<<" "<<goal<<" "<<family.size()<<"\n";
        for(auto& [pr,a]:family){
            int m=bits(a);
            for(int v=0;v<7;v++)if(a[v].empty()){
                for(int t:b.w)if(extend(t,v,pr)!="-"){m|=1<<v;break;}
            }
            cout<<pr.first<<" "<<pr.second<<" "<<bits(a)<<" "<<m<<"\n";
        }
        return;
    }
    cout<<" "<<goal;
    // For an upper bound on scoring at least one seven, it suffices
    // to consider prefixes with a seven. For a constructive zero,
    // try prefixes from O lines and then all initial Hold placements.
    for(int score=count(goal);score>=0;--score){
        if(score==0&&upper){cout<<" 0";return;}
        if(score==0){
            for(int t:b.w)if(extend(t,3,{})!="-")family[public_part(b,current)];
            int p=pc.find(b.s[1]);
            for(auto& t:anypos[p])family[{code(p,t,0),0}];
            for(auto& t:dig[holes[0]][p])family[{code(p,t,-1),0}];
        }
        for(int single:{1,0})for(auto& [pr,orig]:family){
            if(single!=(pr.second==0)||count(bits(orig))!=score)continue;
            auto a=orig;
            for(int v:{3,4,6,2,1,5,0})if(a[v].empty()){
                for(int t:b.w){
                    auto r=extend(t,v,pr);
                    if(r!="-"){a[v]=r;break;}
                }
                if(a[v].empty())break;
            }
            if(bits(a)==127){
                cout<<" "<<score;
                if(!upper){
                    cout<<" "<<late_policy(b,goal);
                    for(auto& r:a)cout<<" "<<r;
                }
                return;
            }
        }
    }
    cout<<" UNSOLVED";
}
int main(int argc,char**argv){
    assert(argc==3);
    load(argv[1]);
    read_poses(argv[1]);
    detail=string(argv[2])=="detail";
    upper=string(argv[2])=="upper"||detail;
    assert(upper||string(argv[2])=="low");
    init();
    assert(bags.size()==4800 && words.size()==5040);
    map<string,Bag*> id;
    for(auto& b:bags)id[b.s]=&b;
    for(int p=0;p<7;p++){
        auto& v=bottom[p];
        v.push_back(0);
        for(auto t:anypos[p])v.push_back(t.m&ROW);
        sort(v.begin(),v.end());
        v.erase(unique(v.begin(),v.end()),v.end());
    }
    int j,prev=-1;
    string bag;
    while(cin>>j>>bag){
        if(j!=prev){
            base.clear();
            late.clear();
            seven.clear();
            eight.clear();
            holes[0]=j/100;holes[1]=j/10%10;holes[2]=j%10;
            prev=j;
        }
        auto& b=*id.at(bag);
        assert(b.w.size()==64);
        cout<<j<<" "<<bag;
        solve(b);
        cout<<"\n";
    }
    cerr<<"tests "<<tests<<" visited "<<nodes<<" BFS "<<searches<<"\n";
}
