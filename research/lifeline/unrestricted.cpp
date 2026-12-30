// Independent geometric supersets. The input comes from the second engine.
// No ceiling, spawn, rotation, key limit, strip bound or row-alignment test.
#include <array>
#include <cassert>
#include <cstdint>
#include <iostream>
#include <string>
#include <vector>
using namespace std;
constexpr int Full=1023;
struct Shape {int p,r,x,n; int m[4];};
struct Move {Shape f;int y;};
struct Board {int n;int row[100];};
vector<Shape> forms[7],dig[7][10];
Move path[24];
int holes[24],q[24],limit,D;
uint64_t visits,maximum,solutions,stop;
bool variable;
struct Cut{};
void search(const Board &s,int t,int d,int held,int stock){
    if(++visits>maximum)throw Cut{};
    if(d==D){
        cout<<"R";
        for(int i=0;i<t;i++){
            auto &a=path[i];
            cout<<' '<<a.f.p<<' '<<a.f.r<<' '<<a.f.x<<' '<<a.y;
        }
        cout<<'\n';
        if(++solutions>=stop)throw Cut{};
        return;
    }
    const int spare=limit-t-(D-d),h=holes[d];
    if(spare<0)return;
    if(!variable){
        int need=0;
        for(int i=0;i<s.n&&(s.row[i]&(1<<h));i++)need+=10-__builtin_popcount(s.row[i]);
        if(need>4*spare)return;
    }
    const int floorMask=Full^(1<<h);
    bool free=variable&&t>=6;
    if(free&&t==6)stock+=1<<(held*2);
    for(int k=0;k<(free?7:2);k++){
        int p=free?k:(k?held:q[t]);
        if(free?!(stock>>(p*2)&3):(k&&held==q[t]))continue;
        for(int y=-1;y<=(spare?s.n:-1);y++){
            const vector<Shape> &list=(y<0?dig[p][h]:forms[p]);
            for(auto &f:list){
                bool ok=true,support=y<0;
                for(int j=(y<0);j<f.n;j++){
                    int a=y+j;
                    if(a<s.n&&(s.row[a]&f.m[j])){ok=false;break;}
                    if((a==0?floorMask:(a<=s.n?s.row[a-1]:0))&f.m[j])support=true;
                }
                if(!ok||!support)continue;
                Board b;
                b.n=0;
                int height=max(s.n,y+f.n);
                assert(height<100);
                for(int i=0;i<height;i++){
                    int mask=(i<s.n?s.row[i]:0);
                    if(i>=y&&i-y<f.n)mask|=f.m[i-y];
                    if(mask!=Full)b.row[b.n++]=mask;
                }
                path[t]={f,y};
                search(b,t+1,d+(y<0),free?0:(k?q[t]:held),free?stock-(1<<(p*2)):stock);
            }
        }
    }
}
int main(){
    ios::sync_with_stdio(false);
    for(int i=0;i<162;i++){
        Shape f{};
        cin>>f.p>>f.r>>f.x>>f.n;
        for(int j=0;j<f.n;j++)cin>>f.m[j];
        forms[f.p].push_back(f);
        if(__builtin_popcount(f.m[0])==1)dig[f.p][__builtin_ctz(f.m[0])].push_back(f);
    }
    string id;
    while(cin>>id>>variable>>maximum>>stop>>limit>>D){
        Board root;
        int held,stock;
        cin>>held>>stock>>root.n;
        assert(limit<24&&D<24&&root.n<=20);
        for(int i=0;i<root.n;i++)cin>>root.row[i];
        for(int i=0;i<D;i++)cin>>holes[i];
        for(int i=0;i<(variable?6:limit);i++)cin>>q[i];
        assert(cin);
        cout<<"B "<<id<<'\n';
        solutions=visits=0;
        bool complete=true;
        try{search(root,0,0,held,stock);}catch(Cut &){complete=false;}
        cout<<"E "<<id<<' '<<visits<<' '<<solutions<<' '<<complete<<endl;
    }
}
