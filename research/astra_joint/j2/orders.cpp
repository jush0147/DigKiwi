// Enumerate nested world subsets. Input rows sorted by (full score, root id).
#include <algorithm>
#include <array>
#include <cassert>
#include <cstdint>
#include <iostream>
#include <vector>
using namespace std;
using I = int64_t;
using Scores = array<I,16>;
int count_bits(int x){ return __builtin_popcount(unsigned(x)); }
int first(int x){ assert(x); return __builtin_ctz(unsigned(x)); }
vector<int> subsets(int x,int n){
    vector<int> v;
    for(int y=x;y;y=(y-1)&x) if(count_bits(y)==n) v.push_back(y);
    return v;
}
int cut(int mask,const Scores& scores,int gap){
    I best=INT64_MAX;
    for(int b=mask;b;b&=b-1) best=min(best,scores[first(b)]);
    for(int b=mask;b;b&=b-1)
        if(scores[first(b)]>best+gap) mask^=b&-b;
    return mask;
}
struct Group { int mask,weight; };
struct Prefix {
    Group g[7];
    int size;
};
static Prefix prefixes[65536];
struct Totals {
    I cells=0,miss2=0,miss4=0,miss8=0,regret=0,paths=0;
    void print() const {
        assert(paths>0);
        cout<<' '<<cells<<' '<<miss2<<' '<<miss4<<' '<<miss8<<' '<<regret;
    }
};
int main(int argc,char **argv){
    bool stratified=argc==2 && string(argv[1])=="--stratified";
    assert(argc==1 || stratified);
    auto fours=subsets(65535,4), eights=subsets(65535,8);
    vector<vector<int>> by_eight;
    for(int e:eights)by_eight.push_back(subsets(e,4));
    int k;
    while(cin>>k){
        assert(k>=2 && k<=14);
        int stride=1;
        if(stratified)cin>>stride;
        assert(1<=stride && stride<=7);
        // The j-th world takes first unknown piece j mod stride.
        auto ways=[&](int mask,int next){
            int choices=1;
            for(int j=0;j<stride;++j){
                int used=0,need=0,n=0;
                for(int l=j;l<16;l+=stride){
                    used+=(mask>>l)&1;
                    need+=l<next;
                    n++;
                }
                if(used>need)return 0;
                int c=1;
                for(int i=1;i<=need-used;++i)c=c*(n-used-i+1)/i;
                choices*=c;
            }
            return choices;
        };
        array<Scores,14> v;
        for(int i=0;i<k;++i)for(I& x:v[i]){cin>>x;assert(cin && x>=-1000000000000LL && x<=1000000000000LL);}
        auto score=[&](int mask){
            Scores r{};
            int n=count_bits(mask);
            for(int i=0;i<k;++i){
                I total=0;
                I worst[4]={INT64_MIN,INT64_MIN,INT64_MIN,INT64_MIN};
                for(int b=mask;b;b&=b-1){
                    I x=v[i][first(b)];
                    total+=x;
                    for(int p=0;p<n/4;++p)if(x>worst[p])swap(x,worst[p]);
                }
                I tail=0;
                for(int p=0;p<n/4;++p) tail+=worst[p];
                r[i]=(3*(total/n)+tail/(n/4))/4;
            }
            return r;
        };
        Scores final=score(65535);
        assert(is_sorted(final.begin(),final.begin()+k));
        int all=(1<<k)-1;
        Totals t[2];
        int pairs[65536];
        for(int p:subsets(65535,2)){
            int a=first(p),b=first(p&(p-1));
            int m=all;
            for(int i=0;i<k;i++)for(int j=0;j<k;j++)
                if(v[i][a]-v[j][a]>240 && v[i][b]-v[j][b]>240){m&=~(1<<i);break;}
            pairs[p]=m;
        }
        for(int f:fours){
            auto& pref=prefixes[f];
            auto r=score(f);
            pref.size=0;
            if(stride>1 && !ways(f,4))continue;
            int ne=stride==1?495:ways(f,8);
            pref.size=1;
            int base=cut(all,r,120);
            pref.g[0]={base,0};
            for(int p:subsets(f,2)){
                if(stride>1 && !ways(p,2))continue;
                pref.g[0].weight++;
                t[0].cells+=4*k*ne;
                if(!(base&1))t[0].miss4+=ne;
                int m=pairs[p],n=count_bits(m);
                t[1].cells+=(2*k+(n>1?2*n:0))*ne;
                int z=cut(m,r,120);
                if(!(m&1))t[1].miss2+=ne;
                else if(!(z&1))t[1].miss4+=ne;
                int j=1;
                while(j<pref.size && pref.g[j].mask!=z) ++j;
                if(j==pref.size)pref.g[pref.size++]={z,0};
                pref.g[j].weight++;
            }
        }
        for(size_t i=0;i<eights.size();++i){
            if(stride>1 && !ways(eights[i],8)) continue;
            auto r=score(eights[i]);
            for(int f:by_eight[i]){
                auto& pref=prefixes[f];
                for(int j=0;j<pref.size;++j){
                    auto [mask,w]=pref.g[j];
                    auto& a=t[j!=0];
                    int n=count_bits(mask);
                    int z=n>1?cut(mask,r,60):mask;
                    int left=count_bits(z);
                    a.paths+=w;
                    a.cells+=w*((n>1?4*n:0)+(left>1?8*left:0));
                    if((mask&1)&&!(z&1)) a.miss8+=w;
                    a.regret+=w*(final[first(z)]-final[0]);
                }
            }
        }
        assert(t[0].paths==t[1].paths);
        if(stratified)cout<<t[0].paths;
        else assert(t[0].paths==5405400);
        t[0].print(); t[1].print(); cout<<'\n';
    }
}
