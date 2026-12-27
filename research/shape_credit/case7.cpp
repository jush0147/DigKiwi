// Complete six-lock geometry census for the selected pair. Output each
// route and first edge excluded even by arbitrary unit descent from sky.
#include "art_paths.h"
int total,allowed;
struct Landing{char piece;int y;unsigned long long code;};
array<Landing,6> p;
int mass(const Rows& a){
    int s=0;
    for(int x:a)s+=popcount(unsigned(x));
    return s;
}
void allRoutes(const Rows& a,char held,int t,int d,int stop){
    if((t==3||t==6)&&(d!=t/3*2||mass(a)!=mass(Rows{815,775,516,6,4,4})))return;
    if(t==6){
        total++;allowed+=!stop;
        cout<<stop;
        for(auto z:p)cout<<" "<<z.piece<<","<<z.y<<","<<z.code;
        cout<<"\n";return;
    }
    int l=t%3,dug=d-2*(t/3);
    char src=sources[t];
    for(char piece:{src,held}){
        actions(a,holes[d]-'0',piece,l-dug==1,[&](const Rows& b,int y,auto code){
            int dig=y==-1;
            if(dug+dig>2)return false;
            p[t]={piece,y,code};
            int st=stop;
            if(!st&&!sky::possible(a,holes[d]-'0',piece,y,code))st=t+1;
            allRoutes(b,src==piece?held:src,t+1,d+dig,st);
            return false;
        });
        if(src==held)break;
    }
}
int main(){
    add('I',{"####"});add('O',{"##","##"});add('T',{".#.","###"});
    add('J',{"#..","###"});add('L',{"..#","###"});
    add('S',{".##","##."});add('Z',{"##.",".##"});
    sky::init();
    holes="46713";
    for(bool high:{false,true})for(char next:{'S','Z'}){
        sources=string("OJILT")+next;
        total=allowed=0;
        allRoutes(high?Rows{815,775,516,768,512,512}:Rows{815,775,516,6,4,4},'L',0,0,0);
        cout<<"@ "<<high<<" "<<next<<" "<<total<<" "<<allowed<<"\n";
    }
}
