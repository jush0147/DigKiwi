#include <algorithm>
#include <array>
#include <bit>
#include <cassert>
#include <cstdint>
#include <iostream>
#include <string>
#include <unordered_map>
#include <vector>
using namespace std;
using U=uint32_t;
using T=uint8_t;
using Hand=array<T,7>;
constexpr T INF=255;
constexpr Hand blank(){ Hand a{};a.fill(INF);return a; }
constexpr string_view types="IOTSZJL";
struct Table {

    int value(int x) const {return x==1 ? 0 : x==0 ? 4 : 2;}
    int odd[1024]={};
    int enough[1024]={};
    Hand next[256]; // source on first lock strictly after the index
    vector<pair<int,U>> put[10];
    int mode;
    explicit Table(const string& pieces,int mode):mode(mode){
        for(int j=0;j<1024;j++){
            int oddRun=0;
            for(int k=0;k<10;k++){
                if(j>>k&1)oddRun=0;
                else {odd[j]+=oddRun?-1:1; oddRun^=1;}
            }
        }
        int v=0,pos=0;
        fill(enough,enough+1024,INF);
        for(int j=0;j<int(pieces.size());j++){
            assert(types.find(pieces[j])<7);
            v+=value(types.find(pieces[j]));
            while(pos<=v)enough[pos++]=j;
        }
        fill(next,next+256,blank());
        for(int t=int(pieces.size())-1;t>=1;t--){
            next[t-1]=next[t];next[t-1].at(types.find(pieces[t]))=t;
        }
        // Each digit encodes a cell at offset dx = digit%10-4, layer=digit/10.
        auto form=[&](int p,int x,int y,int z){
            for(int h=0;h<10;h++){
                U a=0;
                for(int k:{x,y,z})if(0<=h+k%10-4&&h+k%10-4<10)a|=1u<<(k+h-4);
                if(popcount(a)==3)put[h].emplace_back(p,a);
            }
        };
        form(0,4,14,24);
        form(2,4,5,14);form(2,3,4,5);form(2,3,4,14);
        form(3,3,4,13);form(4,4,5,15);
        form(5,4,14,15);form(5,2,3,4);
        form(6,4,13,14);form(6,4,5,6);
    }
    Hand dig(const Hand& a,int p)const{
        Hand b;
        for(int r=0;r<7;r++)b[r]=min(next[a[r]][p],next[a[p]][r]);
        return b;
    }
    Hand pay(const Hand& a,int floor,int demand=0)const{
        Hand b;
        const auto& n=next[*min_element(a.begin(),a.end())];
        for(int r=0;r<7;r++){
            int need=mode?max(floor,enough[demand+value(r)]):floor;
            b[r]=max<int>(need,min(a[r],n[r]));
        }
        return b;
    }
};
struct Label {U s; int c,z; Hand t;};
struct Frontier {
    vector<Label> v;
    explicit Frontier(size_t n){v.reserve(4*n);ids.reserve(4*n);}
    unordered_map<uint64_t,int> ids;
    void add(U s,int c,int z,Hand t){
        uint64_t id=(uint64_t(c)<<48)|(uint64_t(z)<<32)|s;
        auto [it,fresh]=ids.emplace(id,v.size());
        if(fresh)v.push_back({s,c,z,t});
        else{
            auto& b=v[it->second].t;
            for(int h=0;h<7;h++)b[h]=min(b[h],t[h]);
        }
    }
    void prune(){
        sort(v.begin(),v.end(),[](const Label& a,const Label& b){
            if(a.c!=b.c)return a.c<b.c;
            if(a.z!=b.z)return a.z<b.z;
            return popcount(a.s)<popcount(b.s);
        });
        // Postings by bottom row. Only subsets of the queried row can dominate.
        size_t n=0;
        int first[1024]={};
        vector<int> prev(v.size());
        for(auto& x:v){
            Hand best=blank();
            U row=x.s&1023,sub=0;
            bool covered=false;
            do{
                for(int j=first[sub]-1;j>=0;j=prev[j]){
                    const auto& y=v[j];
                    if((y.s&~x.s)||y.z>x.z)continue;
                    for(int h=0;h<7;h++)best[h]=min(best[h],y.t[h]);
                    covered=true;
                    for(int h=0;h<7;h++)if(best[h]>x.t[h]){covered=false;break;}
                    if(covered)break;
                }
                sub=(sub-row)&row;
            }while(!covered&&sub!=0);
            if(!covered){
                prev[n]=first[row]-1;
                v[n++]=x;
                first[row]=n;
            }
        }
        v.resize(n);
    }
};
vector<int> solve(const string& w,const string& q,bool verbose,int mode){
    assert(!w.empty()&&w.size()<=100&&!q.empty()&&q.size()<=254);
    Table tab(q,mode);
    vector<int> ans;
    Hand first=blank();
    first[types.find(q[0])]=0;
    vector<Label> layer={{0,0,0,tab.pay(first,0)}};
    for(int d=1;d<=int(w.size());d++){
        int best=INF;
        U nextHole=d==int(w.size())?0:1u<<(w[d]-'0');
        Frontier next(layer.size());
        for(auto& x:layer){
            for(auto [p,m]:tab.put[w[d-1]-'0']){
                if(x.s&m)continue;
                auto a=tab.dig(x.t,p);
                int earliest=*min_element(a.begin(),a.end());
                if(earliest==INF)continue;
                best=min(best,earliest);
                if(!nextHole)continue;
                U s=x.s|m;
                for(int del=0;del<8;del++){
                    U f=0;
                    int top=0,odd=mode?x.z-popcount(x.s)+tab.value(p):0;
                    bool skip=false;
                    for(int i=0;i<3;i++){
                        U row=(s>>(i*10))&1023;
                        if(del>>i&1){odd+=tab.odd[row];if(row==0){skip=true;break;}}
                        else {f|=row<<top;top+=10;}
                    }
                    if(skip||(f&nextHole))continue;
                    int c=x.c+popcount(unsigned(del));
                    int due=d+(10*c+popcount(f)-3*d+3)/4;
                    if(due+1>=int(q.size()))continue;
                    auto b=tab.pay(a,due,odd);
                    if(*min_element(b.begin(),b.end())<INF)
                        next.add(f,c,mode?odd+popcount(f):0,b);
                }
            }
        }
        auto n=next.v.size();
        next.prune();
        layer=move(next.v);
        ans.push_back(best);
        if(verbose)cerr<<d<<' '<<best<<" labels "<<n<<" -> "<<layer.size()<<'\n';
    }
    return ans;
}
int main(int argc,char**argv){
    if(argc<2||argc>3||string("01").find(argv[1])==string::npos||string(argv[1]).size()!=1)
        return 2;
    string w,q;
    while(cin>>w>>q){
        for(char c:w)assert(c>='0'&&c<='9');
        auto v=solve(w,q,argc>2,atoi(argv[1]));
        for(int n:v)cout<<n<<' ';
        cout<<endl;
    }
}
