// Independently enumerate D then prep. The observed nondig then D
// supplies only the destination, including final Hold.
#include "art_impl.h"
int cells(const Rows& a){
    int n=0;
    for(int x:a)n+=popcount(unsigned(x));
    return n;
}
int main(){
    add('I',{"####"});add('O',{"##","##"});add('T',{".#.","###"});
    add('J',{"#..","###"});add('L',{"..#","###"});
    add('S',{".##","##."});add('Z',{"##.",".##"});
    ios::sync_with_stdio(false);
    sky::init();
    int g,n,k,r;
    char held,exitHold;
    while(cin>>holes>>sources>>held>>g>>n){
        Rows a(n);
        for(int& x:a)cin>>x;
        cin>>exitHold>>k>>r;
        Rows end(r);
        for(int& x:end)cin>>x;
        assert(cin&&sources.size()==2&&holes.size()==2&&k<=8);
        int mask=0;
        for(char p:{sources[0],held}){
            char saved=p==sources[0]?held:sources[0];
            actions(a,holes[0]-'0',p,true,[&](const Rows& u,int y,auto code){
                assert(y==-1);
                for(char q:{sources[1],saved}){
                    if((q==sources[1]?saved:sources[1])!=exitHold)continue;
                    actions(u,holes[1]-'0',q,false,[&](const Rows& v,int z,auto code2){
                        if(z<0||v!=end)return false;
                        if(!sky::possible(a,holes[0]-'0',p,y,code))return false;
                        if(!sky::possible(u,holes[1]-'0',q,z,code2))return false;
                        int ng=cells(u)+4==cells(v)?9:max(g-1,3);
                        mask|=1<<ng;
                        return false;
                    });
                    if(sources[1]==saved)break;
                }
                return false;
            });
            if(sources[0]==held)break;
        }
        cout<<mask<<"\n";
    }
}
