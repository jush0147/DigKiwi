// Hand-drawn shapes and scalar rows from frontier5. Grant any grounded
// placement, no movement or height limit. Only the last hole varies.
#include "art.h"
#include <bit>
#include <map>
#include "sky.h"
bool motion;
long long work;
using Labels=map<string,unsigned>;
int limit;
int digColumn[4];

bool barred(const Rows& a,int x,int left) {
    int gaps=0;
    for(int row:a){
        if(!(row>>x&1))break;
        int parts=0;
        for(int j=0;j<10;){
            if((row>>j)&1){j++;continue;}
            int l=j;
            while(j<10 && !(row>>j&1))j++;
            parts+=(j-l+3)/4;
        }
        if(parts>left)return true;
        gaps+=10-popcount(unsigned(row));
        if(gaps>4*left)return true;
    }
    return false;
}

template<class Func>
bool actions(const Rows& a,int hole,char p,bool onlyDig,Func fn){
    for(const Shape& f:forms[int(p)])for(int x=0;x<=10-f.w;x++){
        int last=onlyDig?-1:int(a.size());
        for(int y=-1;y<=last;y++){
            int floor=1023^(1<<hole);
            bool ground=y==-1,ok=true;
            unsigned long long code=0;
            for(int j=0;j<f.h;j++){
                int u=y+j,b=f.row[j]<<x;
                if(b&(u<0?floor:u<int(a.size())?a[u]:0)){ok=false;break;}
                if(u==0?bool(b&floor):u>0&&u<=int(a.size())&&bool(b&a[u-1]))ground=true;
                code|=(unsigned long long)b<<(10*j);
            }
            if(!ok||!ground)continue;
            Rows next=a;
            if(y+f.h>int(a.size()))next.resize(y+f.h);
            for(int j=0;j<f.h;j++)if(y+j>=0)next[y+j]|=f.row[j]<<x;
            erase(next,1023);
            if(fn(next,y,code))return true;
        }
    }
    return false;
}
bool wins(const Rows& a,char held,int t,int d){
    if(d==4)return true;
    work++;
    int left=limit-4+d-t;
    if(left<0||barred(a,digColumn[d],left))return false;
    char src=sources[t];
    for(char p:{src,held}){
        if(actions(a,digColumn[d],p,!left,[&](const Rows& next,int y,auto code){
            return wins(next,p==src?held:src,t+1,d+(y==-1))&&(!motion||sky::possible(a,digColumn[d],p,y,code));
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
    while(cin>>holes>>sources){
        assert(holes.size()==3&&sources.size()==6);
        for(int j=0;j<3;j++)digColumn[j]=holes[j]-'0';
        for(limit=4;limit<=6;limit++){
            Labels masks;
            work=0;
            for(char p:{sources[0],'I'}){
                actions({100},1,p,limit==4,[&](const Rows& b,int y,auto code){
                    string token=p+string("/")+to_string(y)+"/"+to_string(code);
                    for(int x=0;x<10;x++)if(x!=digColumn[2]){
                        digColumn[3]=x;
                        if((!motion||sky::possible({100},1,p,y,code))&&wins(b,p=='I'?sources[0]:'I',1,y<0))masks[token]|=1u<<x;
                    }
                    return false;
                });
            }
            cout<<holes<<" "<<sources<<" "<<limit<<" "<<work;
            for(auto& [m,w]:masks)cout<<" "<<m<<"="<<w;
            cout<<"\n";
        }
    }
}
