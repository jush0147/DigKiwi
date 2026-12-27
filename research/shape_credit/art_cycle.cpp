// Independent necessary check. Hand shapes, scalar rows and arbitrary
// grounded landings from frontier5 and rejoin, with no movement limit.
#include "art_paths.h"
int mass(const Rows& a){
    int n=0;
    for(int x:a)n+=popcount(unsigned(x));
    return n;
}
int target;
bool chain(const Rows& a,char h,int t,int d){
    ++work;
    if(t==3||t==6){
        if(d!=2*t/3||mass(a)!=target)return false;
        if(t==6)return true;
    }
    int j=t%3,already=d-(t/3)*2;
    bool mustDig=j-already==1;
    char src=sources[t];
    for(char p:{src,h}){
        if(actions(a,holes[d]-'0',p,mustDig,[&](const Rows& b,int y,auto code){
            int gained=(y==-1);
            if(already+gained>2)return false;
            if(!chain(b,p==src?h:src,t+1,d+gained))return false;
            return !motion||sky::possible(a,holes[d]-'0',p,y,code);
        }))return true;
        if(src==h)break;
    }
    return false;
}
int main(){
    add('I',{"####"});add('O',{"##","##"});add('T',{".#.","###"});
    add('J',{"#..","###"});add('L',{"..#","###"});
    add('S',{".##","##."});add('Z',{"##.",".##"});
    ios::sync_with_stdio(false);
    sky::init();
    int n;char h;
    while(cin>>holes>>sources>>h>>n){
        Rows a(n);
        for(auto& r:a)cin>>r;
        assert(cin&&holes.size()==5&&sources.size()==6);
        target=mass(a);
        for(bool withMovement:{false,true}){
            work=0;motion=withMovement;
            bool ok=chain(a,h,0,0);
            cout<<int(ok)<<" "<<work<<" ";
        }
        cout<<"\n";
    }
}
