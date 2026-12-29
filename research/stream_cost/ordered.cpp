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

// The increment in future odd charge after inserting common residuals is at
// most the number of odd runs in the extra cells, summed over deleted rows.
struct Frontier {
    vector<Label> v;
    unordered_map<uint64_t,int> ids;
    explicit Frontier(size_t n){v.reserve(3*n);ids.reserve(3*n);}
    void add(U s,int c,int z,Hand t){
        uint64_t id=(uint64_t(c)<<48)|(uint64_t(z)<<32)|s;
        auto [it,fresh]=ids.emplace(id,v.size());
        if(fresh)v.push_back({s,c,z,t});
        else{
            auto& b=v[it->second].t;
            for(int h=0;h<7;h++)b[h]=min(b[h],t[h]);
        }
    }
    int prune(const Table& tab){
        sort(v.begin(),v.end(),[](const Label& a,const Label& b){
            if(a.s!=b.s)return a.s<b.s;
            if(a.c!=b.c)return a.c<b.c;
            return a.z<b.z;
        });
        struct Group {U s;int start,end,next;};
        vector<Group> groups;
        int first[1024]={};
        int n=0;
        vector<pair<int,int>> rivals;
        for(int i=0;i<int(v.size());){
            U mask=v[i].s,row=mask&1023,sub=0;
            int start=n;
            rivals.clear();
            do{
                for(int j=first[sub]-1;j>=0;j=groups[j].next){
                    U m=groups[j].s;
                    if(m&~mask)continue;
                    U x=m^mask;
                    int penalty=0;
                    if(tab.mode)while(x){
                        penalty+=tab.odd[1023^(x&1023)];
                        x>>=10;
                    }
                    rivals.emplace_back(j,penalty);
                }
                sub=(sub-row)&row;
            }while(sub!=0);
            while(i<int(v.size())&&v[i].s==mask){
                auto& x=v[i++];
                Hand best=blank();
                auto cover=[&](int l,int r,int diff){
                    for(int j=l;j<r;j++){
                        const auto& y=v[j];
                        if(y.c>x.c)break;
                        if(y.z+diff>x.z)continue;
                        for(int h=0;h<7;h++)best[h]=min(best[h],y.t[h]);
                        bool all=true;
                        for(int h=0;h<7;h++)all&=best[h]<=x.t[h];
                        if(all)return true;
                    }
                    return false;
                };
                if(cover(start,n,0))continue;
                bool ok=false;
                for(auto [j,d]:rivals){
                    if(cover(groups[j].start,groups[j].end,d)){ok=true;break;}
                }
                if(!ok)v[n++]=x;
            }
            if(n>start){
                groups.push_back({mask,start,n,first[row]-1});
                first[row]=groups.size();
            }
        }
        v.resize(n);
        return groups.size();
    }
};
vector<int> solve(const string& w,const string& q,bool verbose,int mode,const vector<int>& upper={}){
    const int D=int(w.size());
    // Try the supplied prefix deadlines. With an empty vector run unclipped.
    // Only count the current reserve and the future non-O sources before each
    // deadline. If no later endpoint is possible, an arrival can be discarded.
    vector<int> last(D+1,-1);
    for(int d=0;d<D;d++){
        if(upper.empty()){last[d]=INF;continue;}
        for(int k=d+1;k<=D;k++){
            int t=upper[k-1],need=k-d-1;
            int j=t;
            while(need>0&&j>0)need-=int(q[j--]!='O');
            if(!need)last[d]=max(last[d],min(j,t-(k-d)));
        }
    }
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
                    int top=0,odd=mode?x.z+tab.value(p):0;
                    bool skip=false;
                    for(int i=0;i<3;i++){
                        U row=(s>>(i*10))&1023;
                        if(del>>i&1){odd+=tab.odd[row];if(row==0){skip=true;break;}}
                        else {f|=row<<top;top+=10;}
                    }
                    if(skip||(f&nextHole))continue;
                    int c=x.c+popcount(unsigned(del));
                    int due=d+(10*c+popcount(f)-3*d+3)/4;
                    if(due>last[d]||earliest>last[d])continue;
                    if(due+1>=int(q.size()))continue;
                    auto b=tab.pay(a,due,odd);
                    if(*min_element(b.begin(),b.end())<=last[d]&&*min_element(b.begin(),b.end())<INF)
                        next.add(f,c,mode?odd:0,b);
                }
            }
        }
        auto n=next.v.size();
        int count=next.prune(tab);
        layer=move(next.v);
        ans.push_back(best);
        if(verbose)cerr<<d<<' '<<best<<" labels "<<n<<" -> "<<layer.size()<<" masks "<<count<<'\n';
    }
    return ans;
}
int main(int argc,char**argv){
    if(argc<2||argc>3||string("01").find(argv[1])==string::npos||string(argv[1]).size()!=1)
        return 2;
    string w,q;
    while(cin>>w>>q){
        for(char c:w)assert(c>='0'&&c<='9');
        int mode=atoi(argv[1]);
        bool verbose=argc>2;
        vector<int> v;
        // No oracle estimate is needed. Wrong guesses only cause a retry.
        // All possible values are covered once the deadline is q.size()-1.
        vector<int> upper;
        for(int d=1;d<=int(w.size());d++)
            upper.push_back(min(int(q.size())-1,(d*126+99)/100+1));
        for(;;){
            v=solve(w,q,verbose,mode,upper);
            bool retry=false;
            for(size_t d=0;d<w.size();d++){
                if(v[d]<=upper[d])upper[d]=v[d];
                else if(upper[d]+1<int(q.size())){
                    upper[d]=min(int(q.size())-1,max(v[d]==INF?0:v[d],upper[d]+3));
                    retry=true;
                }
            }
            if(!retry)break;
        }
        for(int n:v)cout<<n<<' ';
        cout<<endl;
    }
}
