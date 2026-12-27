// A second enumerator. Scalar rows, hand-drawn tetrominoes, no deficit,
// no piece-table pruning, no height restriction. May also grant teleportation.
#include "art_impl.h"
int due[8],goal;
bool brute(const Rows& a,char held,int t,int d){
    ++work;
    if(d<due[t])return false;
    if(d==goal)return true;
    for(int j=t+1;j<=7;j++)if(d+j-t<due[j])return false;
    assert(t<7&&d<goal);
    char src=sources[t];
    int h=holes[d]-'0';
    for(char p:{src,held}){
        if(actions(a,h,p,due[t+1]>d,[&](const Rows& b,int y,auto code){
            if(!brute(b,p==src?held:src,t+1,d+(y<0)))return false;
            return !motion||sky::possible(a,h,p,y,code);
        }))return true;
        if(src==held)break;
    }
    return false;
}
int main(int argc,char**){
    add('I',{"####"});add('O',{"##","##"});add('T',{".#.","###"});
    add('J',{"#..","###"});add('L',{"..#","###"});
    add('S',{".##","##."});add('Z',{"##.",".##"});
    ios::sync_with_stdio(false);
    motion=argc>1;sky::init();
    char hold;
    int n;
    while(cin>>holes>>sources>>hold>>n){
        Rows a(n);
        for(int& r:a)cin>>r;
        for(int& v:due)cin>>v;
        goal=due[7];
        assert(cin&&goal>0&&int(holes.size())>=goal);
        work=0;
        bool result=brute(a,hold,0,0);
        cout<<result<<" "<<work<<"\n";
    }
}
