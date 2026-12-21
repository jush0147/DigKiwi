#include "kernel.hpp"
// Besides a first action code we can instead require exactly one or two
// setup locks before the first dig. Each run minimizes the total locks.
struct Role{int p,h,r; bool d,swap;};
Role order[5];
int holes[3], rem, start_g, n, stamp, failed, wanted;
U initial;
string queue6, keys;
char hold;
int memo[5][1024];
vector<int> base[7];
bool upper;
long long nodes;
int action(bool swap,const Tile& t){return 40*swap+10*t.r+t.x;}
bool viable(int i,int b){
    int& a=memo[i][b];
    if(abs(a)==stamp)return a>0;
    auto [p,h,r,d,sw]=order[i];
    auto use=[&](int m){
        return !(b&m) && (i+1==n || (b|m)==ROW || viable(i+1,b|m));
    };
    if(d){
        for(auto& t:dig[h][p])if(use(t.m&ROW)){a=stamp;return true;}
    }else{
        for(int m:base[p])if(use(m)){a=stamp;return true;}
    }
    a=-stamp;return false;
}
bool dfs(int i,U s,int g,int k,bool wild){
    if(!viable(i,s&ROW))return false;
    nodes++;
    auto [p,h,r,d,sw]=order[i];
    auto put=[&](const Tile& t,int y){
        if(failed<i)return false;
        if(!i && wanted>=0 && action(sw,t)!=wanted)return false;
        failed=n;
        path[i]={s,p,h,g,t,d?-1:y,wild||((g<6||!(s>>(10*(17-g))))&&!((s>>(10*y))&t.above))};
        if(i==n-1){
            keys.clear();
            for(int j=0;j<n;j++){
                string m=move_keys(path[j]);
                if(m.empty()||(!upper&&m=="?")){failed=j;return false;}
                if(order[j].swap)keys+='H';
                keys+=(m=="?"?"!":m);
            }
            return true;
        }
        // Only k ordinary rows are trusted. Clip optimistically if crossed.
        bool clip=wild||(t.m>>(10*min(4,k-y)));
        if(clip&&!upper)return false;
        U v=(s|(U(t.m)<<(10*y)))&((U(1)<<(10*k))-1);
        int c=0;
        for(int j=min(y+3,k-1);j>=y;j--){
            int u=j*10;
            if(((v>>u)&ROW)==ROW){
                v=(v&((U(1)<<u)-1))|((v>>(u+10))<<u);
                c++;
            }
        }
        int ng=d?max(g-1,min(3,r-1)):c?g:min(9,r);
        if(!upper && v>>(10*min(12,18-ng)))return false;
        return dfs(i+1,v,ng,clip?k-c:11,clip);
    };
    if(d){
        for(auto& t:dig[h][p])if(!(s&t.m)&&put(t,0))return true;
    }else{
        for(auto& t:anypos[p])for(int y=0;y<=k;y++){
            int u=10*y;
            if(y&&!wild&&!(s&(U(t.m)<<(u-10)))){
                if(!(s>>(u-10)))break;
                continue;
            }
            if(!y&&(t.m&ROW)==(1u<<h)&&!(s&(t.m>>10)))continue;
            if(!(t.m&(s>>u))&&put(t,y))return true;
        }
    }
    return false;
}
string solve(int digs,int a,int maxn,bool relax){
    upper=optimistic=relax;
    int first=max(0,-a);
    wanted=a;
    for(n=first+digs;n<=maxn;n++){
        for(int b=first+1;b<=(digs==3?n-2:first+1);b++){
            for(int bits=0;bits<(1<<n);bits++){
                if(a>=0 && (bits&1)!=a/40)continue;
                int idx=0,z=0;
                char deferred=hold;
                bool valid=true;
                for(int i=0;i<n;i++){
                    bool sw=(bits>>i)&1;
                    char p=queue6.at(idx++);
                    if(sw){
                        if(deferred=='-')deferred=queue6.at(idx++);
                        swap(p,deferred);
                    }
                    bool d=i==first||i==b||i==n-1;
                    // For two digs only first and last are mandatory.
                    if(digs==2)d=i==first||i==n-1;
                    int j=pc.find(p);
                    order[i]={j,holes[z],rem-z,d,sw};
                    if(d&&dig[holes[z]][j].empty()){valid=false;break;}
                    z+=d;
                }
                if(!valid)continue;
                assert(z==digs);
                ++stamp;failed=n;
                if(dfs(0,initial,start_g,11,false))return keys;
            }
        }
    }
    return "-";
}
int cost(const string& s){return s=="-"?9:count(s.begin(),s.end(),'!');}
void report(int id,int a,string first,int limit){
    cout<<id<<" "<<a<<" "<<first;
    for(int d:{2,3}){
        int bound=limit+d-3;
        string lower=solve(d,a,bound,false);
        // An optimistic path need only be searched for shorter budgets.
        string shorter=solve(d,a,min(bound,cost(lower)-1),true);
        cout<<" "<<lower<<" "<<min(cost(shorter),cost(lower));
    }
    cout<<"\n";
}
int main(int argc,char**argv){
    assert(argc==3);
    int limit=stoi(argv[2]);assert(limit==4||limit==5);
    load(argv[1]);read_poses(argv[1]);
    for(int p=0;p<7;p++){
        auto& v=base[p];
        v.push_back(0);
        for(auto t:anypos[p])v.push_back(t.m&ROW);
        sort(v.begin(),v.end());v.erase(unique(v.begin(),v.end()),v.end());
    }
    int id;
    while(cin>>id>>rem>>start_g>>hold>>queue6){
        initial=0;
        for(int j=0;j<20;j++){
            int m;cin>>m;
            if(j>=start_g){
                if(m){assert(j-start_g<11);initial|=U(m)<<(10*(j-start_g));}
            }else if(j>=start_g-3)holes[start_g-1-j]=__builtin_ctz(ROW^m);
        }
        assert(cin && queue6.size()==6);
        // Enumerate reachable immediate digs, keeping Hold distinct.
        int h=holes[0];
        for(bool sw:{false,true}){
            int p=pc.find(!sw?queue6[0]:hold=='-'?queue6[1]:hold);
            for(auto t:dig[h][p])if(!(initial&t.m)){
                optimistic=false;
                string m=move_keys({initial,p,h,start_g,t,-1,!(initial&t.above)});
                optimistic=true;
                assert(m.find('?')==string::npos);
                if(m.empty())assert(move_keys({initial,p,h,start_g,t,-1,!(initial&t.above)}).empty());
                if(!m.empty())report(id,action(sw,t),(sw?"H":"")+m,limit);
            }
        }
        for(int delay=1;delay<=limit-3;delay++)report(id,-delay,"-",limit);
    }
    cerr<<"states "<<nodes<<" motion "<<searches<<"\n";
}
