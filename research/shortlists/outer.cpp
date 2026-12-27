// Distinct representation. Tests a single sequence with scalar rows.
// No pruning on column deficits or first-placement coverage.
#include "art_impl.h"
using Word=unsigned long long;
using Answer=map<string,vector<string>>;
string nameOf(char p,int y,Word shape){
    return string(1,p)+"/"+to_string(y)+"/"+to_string(shape);
}
string played[6];
bool brute(const Rows& a,char held,int t,int d){
    if(d==4)return true;
    ++work;
    int slack=2-t+d;
    assert(slack>=0&&t<6);
    char src=sources[t];
    int h=holes[d]-'0';
    for(char p:{src,held}){
        if(actions(a,h,p,!slack,[&](const Rows& b,int y,Word code){
            if(!brute(b,p==src?held:src,t+1,d+(y<0)))return false;
            if(motion&&!sky::possible(a,h,p,y,code))return false;
            played[t]=nameOf(p,y,code);
            if(d+(y<0)==4)for(int j=t+1;j<6;j++)played[j]="";
            return true;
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
        assert(cin&&sources.size()==6&&holes.size()==4);
        work=0;
        Answer result;
        for(char p:{sources[0],hold}){
            actions(a,holes[0]-'0',p,false,[&](const Rows& b,int y,Word code){
                if(brute(b,p==sources[0]?hold:sources[0],1,y<0) &&
                   (!motion||sky::possible(a,holes[0]-'0',p,y,code))){
                    result[nameOf(p,y,code)]=vector<string>(played+1,played+6);
                }
                return false;
            });
            if(sources[0]==hold)break;
        }
        cout<<sources<<" "<<work;
        for(auto& [m,v]:result){
            cout<<" | "<<m;
            for(auto& z:v)if(z.size())cout<<" "<<z;
        }
        cout<<"\n";
    }
}
