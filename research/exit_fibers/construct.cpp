// Construction search only. A successful hit needs separate motion checks.
#include <iostream>
#include <vector>
#include <algorithm>
#include <string>
#include <array>
#include <cstdint>
using namespace std;
struct Form {int h; uint64_t bits;};
vector<Form> piece[7];
vector<int> masks[100000];
int q[7],L;
vector<int> active;
uint64_t calls,items,covers[10];
uint64_t place(uint64_t a,uint64_t x){
    a|=x;
    // only the first three rows can be cleared
    for(int j=20;j>=0;j-=10)if(((a>>j)&1023)==1023)
        a=(a&((1ULL<<j)-1))|((a>>(j+10))<<j);
    return a;
}
void visit(uint64_t a,int t,int hold,int last,int key){
    int c=q[t];
    if(t==L){
        int m=0;
        for(int p:{c,hold})for(auto f:piece[p])if(!(a&f.bits))m|=1<<f.h;
        m&=~(1<<last);
        if(!m)return;
        auto &v=masks[key];
        if(v.empty())active.push_back(key);
        for(int z:v)if((z&m)==m)return;
        for(int i=(int)v.size()-1;i>=0;i--)if((m&v[i])==v[i]){v[i]=v.back();v.pop_back();}
        v.push_back(m);
        return;
    }
    for(int p:{c,hold}){
        for(auto f:piece[p])if(f.h!=last&&!(a&f.bits))
            visit(place(a,f.bits),t+1,p==hold?c:hold,f.h,key*10+f.h);
        if(c==hold)break;
    }
}
int cost(const vector<int>&v,int rem){
    if(!rem)return 0;
    int k=rem&-rem,best=11;
    for(int z:v)if(z&k)best=min(best,1+cost(v,rem&~z));
    return best;
}
int main(){
    ios::sync_with_stdio(false);cin.tie(nullptr);
    int p,h,n;
    uint64_t mask;
    cin>>n;
    for(int i=0;i<n;i++){cin>>p>>h>>mask;piece[p].push_back({h,mask});}
    string id;
    while(cin>>id>>L>>mask>>p>>h){
        for(int i=0;i<=L;i++)cin>>q[i];
        visit(mask,0,p,h,0);
        calls++;
        for(int k:active){
            auto &v=masks[k];
            items++;
            if(v.size()>=5){
                int all=0;
                for(int z:v)all|=z;
                int c=cost(v,all);
                covers[c]++;
                if(c>=5){
                    cout<<id<<" "<<k<<" "<<c;
                    for(int z:v)cout<<" "<<z;
                    cout<<"\n";
                }
            }
            v.clear();
        }
        active.clear();
    }
    cerr<<calls<<" "<<items;
    for(int i=1;i<=9;i++)cerr<<" "<<covers[i];
    cerr<<endl;
}
