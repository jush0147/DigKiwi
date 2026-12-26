// From the independently drawn tetrominoes in frontier5/outer.cpp.
// For each future target in order, count the cells missing in
// the consecutive rows blocking its column. No repeated-hole constraint.
#include "art.h"
#include <bit>
int goals,allowance[12];
bool timeout;
bool test(const Rows& board,char held,int d,int t){
    if(d==goals)return true;
    if(++visited>200000000){timeout=true;return false;}
    auto at=board.begin();
    int gaps=0;
    for(int j=d;j<goals;j++){
        while(at!=board.end() && (*at&(1<<(holes[j]-'0')))){
            // Each future shape touches a row in one contiguous interval.
            unsigned empty=1023u^unsigned(*at);
            int pieces=0;
            while(empty){
                empty>>=countr_zero(empty);
                int width=countr_one(empty);
                pieces+=(width+3)/4;
                empty>>=width;
            }
            if(pieces>allowance[j]-t)return false;
            gaps+=10-popcount(unsigned(*at));
            ++at;
        }
        if(gaps>4*(allowance[j]-t)-(j-d))return false;
    }
    int garbage=1023^(1<<(holes[d]-'0'));
    for(char p:{held,sources[t]}){
        for(const Shape& f:forms[int(p)]){
            for(int x=0;x<=10-f.w;x++){
                int maxY=t==allowance[d]?-1:int(board.size());
                for(int y=-1;y<=maxY;y++){
                    bool supported=y<0,legal=true;
                    for(int j=0;j<f.h;j++){
                        int i=y+j,b=f.row[j]<<x;
                        if(b&(i<0?garbage:i<int(board.size())?board[i]:0)){legal=false;break;}
                        if(i==0?bool(garbage&b):i>0&&i<=int(board.size())&&bool(board[i-1]&b))supported=true;
                    }
                    if(!supported||!legal)continue;
                    Rows next=board;
                    if(y+f.h>int(board.size()))next.resize(y+f.h);
                    for(int j=0;j<f.h;j++)if(y+j>=0)next[y+j]|=f.row[j]<<x;
                    erase(next,1023);
                    if(test(next,p==held?sources[t]:held,d+(y==-1),t+1))return true;
                    if(timeout)return false;
                }
            }
        }
        if(held==sources[t])break;
    }
    return false;
}
int main(){
    add('I',{"####"});add('O',{"##","##"});add('T',{".#.","###"});
    add('J',{"#..","###"});add('L',{"..#","###"});
    add('S',{".##","##."});add('Z',{"##.",".##"});
    int first,k,t,d,g,n;
    char held;
    while(cin>>first>>k>>t>>d>>holes>>sources>>held>>g>>n){
        Rows b(n);
        for(int& r:b)cin>>r;
        goals=holes.size();
        for(int j=0;j<goals;j++){
            allowance[j]=12-goals+j;
            if(j<5)allowance[j]=min(allowance[j],2+j);
            if(j<first)allowance[j]=min(allowance[j],k-first+j);
        }
        timeout=false;
        visited=0;
        bool success=test(b,held,d,t);
        cout<<(success?1:timeout?-1:0)<<" "<<visited<<"\n";
    }
}
