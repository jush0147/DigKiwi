// Second implementation for selected examples. Explicit SRS-matrix rows from
// support/test. Exhaustive recursion, no cache, slice tests or score pruning.
#include <algorithm>
#include <array>
#include <cassert>
#include <iostream>
#include <string>
#include <vector>
using namespace std;
using Board=array<int,24>;
struct Shape { string id; vector<int> rows; };
vector<Shape> shapes[128],tip[128][10];
struct Reach {
    unsigned a=0,b=0,ab=0;
    void merge(Reach r) { a|=r.a; b|=r.b; ab|=r.ab; }
};
string known,holes,tail;
unsigned possible[4][128];
array<string,3> history;

// Board row zero is the exposed garbage row. Deeper rows never change in place.
Reach walk(Board board,int h,int n,int d,int held,unsigned worlds){
    if(d==7) return {0,worlds,0};
    assert(n<=9 && h<20 && d<=6 && n-d<=3);
    int hole=holes[d]-'0';
    board[0]=1023-(1<<hole);
    Reach out;
    for(int i=0;i<(n<6?1:4);i++){
        int source=n<6?known[n+1]:tail[i];
        unsigned w=n<6?worlds:worlds&possible[n-6][source];
        if(!w) continue;
        for(int piece:{source,held}){
            int reserve=piece==source?held:source;
            auto play=[&](const Shape& f,int base){
                bool grounded=base==0;
                int height=int(f.rows.size());
                for(int k=0;k<height;k++){
                    if(f.rows[k]&board[base+k])return;
                    if(base>0 && (f.rows[k]&board[base+k-1]))grounded=true;
                }
                if(!grounded)return;
                if(n<3)history[n]=f.id+","+to_string(base-1);
                Board after=board;
                for(int k=0;k<height;k++)after[base+k]|=f.rows[k];
                int count=0;
                for(int k=1;k<=max(h,base+height-1);k++)
                    if(after[k]!=1023)after[++count]=after[k];
                fill(after.begin()+1+count,after.end(),0);
                int gain=after[0]==1023;
                Reach r=walk(after,count,n+1,d+gain,reserve,w);
                if(d==5 && gain && n<8){r.a=w;r.ab=r.b;}
                if(n==2 && (r.a || r.b))
                    cout<<history[0]<<" "<<history[1]<<" "<<history[2]<<" "<<r.a<<" "<<r.b<<" "<<r.ab<<"\n";
                out.merge(r);
            };
            for(auto &f:tip[piece][hole])play(f,0);
            if(n-d<3)for(auto &f:shapes[piece])
                for(int y=1;y<=h+1;y++)play(f,y);
            if(held==source)break;
        }
    }
    return out;
}
int main(){
    for(int i=0;i<162;i++){
        char p; Shape f; int h;
        cin>>p>>f.id>>h;
        f.rows.resize(h);
        for(int& r:f.rows)cin>>r;
        shapes[int(p)].push_back(f);
        for(int x=0;x<10;x++)if(f.rows[0]==(1<<x))tip[int(p)][x].push_back(f);
    }
    Board board{};
    cin>>known>>holes>>tail;
    int h=0;
    for(int i=1;i<=6;i++){cin>>board[i];if(board[i])h=i;}
    for(int j=0;j<24;j++){
        string word;cin>>word;
        for(int k=0;k<4;k++)possible[k][int(word[k])]|=1u<<j;
    }
    assert(cin);
    walk(board,h,0,0,known[0],(1u<<24)-1);
}
