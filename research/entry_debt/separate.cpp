// Scalar-row upper checks for the two post hoc examples. All grounded
// placements allowed in the first pass. No height or input budget.
#include "art_impl.h"
using Limits=array<int,10>;
string bag;
bool visit(const Rows& a,char held,int t,int d,const Limits& need,unsigned available){
    ++work;
    if(d<need[t])return false;
    if(d==need[9])return true;
    int left=9;
    for(int j=t+1;j<=9;j++)if(need[j]>d)left=min(left,j-t-(need[j]-d));
    int x=holes[d]-'0';
    if(left<0||barred(a,x,left))return false;
    for(int j=0;j<(t<6?1:int(bag.size()));j++){
        if(t>=6&&!(available>>j&1))continue;
        char src=t<6?sources[t]:bag[j];
        for(char p:{src,held}){
            if(actions(a,x,p,!left,[&](const Rows& b,int y,auto code){
                if(!visit(b,p==src?held:src,t+1,d+(y<0),need,t<6?available:available^(1u<<j)))return false;
                return !motion||sky::possible(a,x,p,y,code);
            }))return true;
            if(src==held)break;
        }
    }
    return false;
}
int main(){
    add('I',{"####"});add('O',{"##","##"});add('T',{".#.","###"});
    add('J',{"#..","###"});add('L',{"..#","###"});
    add('S',{".##","##."});add('Z',{"##.",".##"});
    ios::sync_with_stdio(false);
    sky::init();
    char hold;int n,example;
    while(cin>>example>>holes>>sources>>hold>>bag>>n){
        Rows a(n);for(int& r:a)cin>>r;
        assert(cin&&sources.size()==6&&bag.size()>=3);
        unsigned full=(1u<<bag.size())-1;
        for(bool skyOnly:{false,true}){
            motion=skyOnly;work=0;
            cout<<example<<" "<<skyOnly;
            if(example==9){
                Limits demand{0,0,0,0,2,3,3,3,3,6};
                bool any=visit(a,hold,0,0,demand,full);
                cout<<" "<<any<<" "<<work<<"\n";
            }else{
                assert(example==27);
                Limits keep{0,0,0,0,0,0,4,4,4,4},later{};
                later[9]=6;
                int feasible=0,both=0;
                for(char p:{sources[0],hold}){
                    actions(a,holes[0]-'0',p,false,[&](const Rows& b,int y,auto code){
                        char h=p==hold?sources[0]:hold;
                        if(!visit(b,h,1,y<0,keep,full))return false;
                        if(motion&&!sky::possible(a,holes[0]-'0',p,y,code))return false;
                        feasible++;
                        if(visit(b,h,1,y<0,later,full))both++;
                        return false;
                    });
                }
                cout<<" "<<both<<" "<<work<<" "<<feasible<<"\n";
            }
        }
    }
}
