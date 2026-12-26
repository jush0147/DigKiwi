// Standalone impossibility check. No code, reachability, pruning tables,
// board encoding or generation of tetrominoes from the main solver.
#include <algorithm>
#include <array>
#include <cassert>
#include <iostream>
#include <string>
#include <vector>
using namespace std;
struct Shape {
    int w=0,h=0;
    array<int,4> row{};
    bool operator==(const Shape&)const=default;
};
vector<Shape> forms[128];
void add(char name,vector<string> art){
    auto& options=forms[int(name)];
    for(int rotation=0;rotation<4;rotation++){
        Shape s;
        s.h=art.size();
        s.w=art[0].size();
        vector<string> turn(s.w,string(s.h,'.'));
        int cells=0;
        for(int j=0;j<s.h;j++)for(int k=0;k<s.w;k++)if(art[j][k]=='#'){
            s.row[s.h-1-j]|=1<<k;
            turn[k][s.h-1-j]='#';
            ++cells;
        }
        assert(cells==4);
        if(find(options.begin(),options.end(),s)==options.end())options.push_back(s);
        art=turn;
    }
}
using Rows=vector<int>;
string holes,sources;
long long visited;
int need[5];
bool existsPath(const Rows& top,char hold,int d,int t){
    ++visited;
    int garbage=1023^(1<<(holes[d]-'0'));
    for(char p:{hold,sources[t]}){
        for(const Shape& f:forms[int(p)]){
            for(int x=0;x<=10-f.w;x++){
                int maxY=need[t]>d?-1:int(top.size());
                for(int y=-1;y<=maxY;y++){
                    bool legal=true,supported=y<0;
                    for(int j=0;j<f.h;j++){
                        int i=y+j,b=f.row[j]<<x;
                        if((i<0?garbage:i<int(top.size())?top[i]:0)&b){
                            legal=false;
                            break;
                        }
                        if(i==0?bool(garbage&b):i>0&&i<=int(top.size())&&bool(top[i-1]&b))supported=true;
                    }
                    if(!supported||!legal)continue;
                    int next=d+(y==-1);
                    if(next>=need[4])return true;
                    if(t==4)continue;
                    Rows b=top;
                    if(y+f.h>int(b.size()))b.resize(y+f.h);
                    for(int j=0;j<f.h;j++)if(y+j>=0)b[y+j]|=f.row[j]<<x;
                    erase(b,1023);
                    if(existsPath(b,p==hold?sources[t]:hold,next,t+1))return true;
                }
            }
        }
        if(hold==sources[t])break;
    }
    return false;
}
int main(){
    ios::sync_with_stdio(false);
    add('I',{"####"}); add('O',{"##","##"}); add('T',{".#.","###"});
    add('J',{"#..","###"}); add('L',{"..#","###"});
    add('S',{".##","##."}); add('Z',{"##.",".##"});
    char hold;
    int n;
    string target;
    while(cin>>target>>holes>>sources>>hold>>n){
        Rows top(n);
        for(int& v:top)cin>>v;
        assert(target.size()==5&&sources.size()==5);
        for(int t=0;t<5;t++)need[t]=(t?need[t-1]:0)+(target[t]=='1');
        assert(need[4]>0 && need[4]<=int(holes.size()));
        visited=0;
        bool yes=existsPath(top,hold,0,0);
        cout<<yes<<" "<<visited<<"\n";
    }
}
