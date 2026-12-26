// Candidate generator. Only straight drops. The full solver verifies all positives.
#include <algorithm>
#include <array>
#include <bit>
#include <cassert>
#include <cstdint>
#include <iostream>
#include <string>
#include <vector>
using namespace std;
using Word=__uint128_t;
constexpr Word limit=(Word(1)<<90)-1;
constexpr int ALL=127;
const string types="IJLOSTZ";
struct Tile {Word mask,sky;};
vector<Tile> prep[7],dig[10][7];
void setup(){
    // Bottom first, low bit at left. Generate translations and rotations.
    string shapes[]={"####","###/#..","###/..#","##/##","##./.##","###/.#.",".##/##."};
    for(int k=0;k<7;k++){
        int i=0,j=0;
        vector<pair<int,int>> cells;
        for(char c:shapes[k]){
            if(c=='/'){i++;j=0;continue;}
            if(c=='#')cells.emplace_back(i,j);
            j++;
        }
        array<int,4> raw{};
        for(int rot=0;rot<4;rot++){
            int w=0,h=0,m=0;
            for(auto [y,x]:cells){w=max(w,x+1);h=max(h,y+1);m|=1<<(4*y+x);}
            if(find(raw.begin(),raw.end(),m)!=raw.end())break;
            raw[rot]=m;
            for(int off=0;off<=10-w;off++){
                Word u=0;
                for(auto [y,x]:cells)u|=Word(1)<<(10*y+x+off);
                Word sky=u;
                for(int r:{10,20,40,80})sky|=sky<<r;
                prep[k].push_back({u,sky&limit});
                unsigned b=u&1023;
                if(has_single_bit(b)){
                    Word a=u>>10;
                    Word s=a;
                    for(int r:{10,20,40,80})s|=s<<r;
                    dig[countr_zero(b)][k].push_back({a,s&limit});
                }
            }
            for(auto& xy:cells)xy={xy.second,h-1-xy.first};
        }
    }
}
Word cleared(Word v,Word piece){
    v|=piece;
    Word lo=0;
    int shift=0;
    while(piece){
        if((v&1023)!=1023){lo|=(v&1023)<<shift;shift+=10;}
        v>>=10;
        piece>>=10;
    }
    return lo|(v<<shift);
}
int holes[7],tape[6],g;
// v is the ordinary block stack. i is number of responses already locked.
// d is number of successful digs. No hidden draws while computing a move.
template<class F> inline void moves(int d,int i,Word v,int p,F f){
    int h=holes[d];
    Word foot=1<<h;
    int left=2-(i-d);
    for(auto [m,sky]:dig[h][p])if(!(sky&v))f(d+1,cleared(v,m));
    if(!left)return;
    Word need=0;
    for(Word b=(limit/1023*foot)&v;b;){
        int a=uint64_t(b)?countr_zero(uint64_t(b)):64+countr_zero(uint64_t(b>>64));
        need|=(Word(1023)<<(a-h))&~v;
        b&=b-1;
    }
    if(popcount(uint64_t(need))+popcount(uint64_t(need>>64))>4*left)return;
    if(left>1)need=0;
    for(auto [m,sky]:prep[p]){
        if(v&sky){
            do{m<<=10;sky<<=10;}while(v&sky);
            if(m>limit)continue;
        }else if((m&1023)==foot)continue;
        if((m&need)==need)f(d,cleared(v,m));
    }
}
// Per d (third response), bits for possible s and t following each r.
struct End {
    uint8_t x[7]={};
    uint8_t y[7][7]={};
};
int last(Word v,int hold){
    int ans=0;
    for(int k=0;k<7;k++)for(auto [m,sky]:dig[holes[g+1]][k])if(!(sky&v)){
        if(k==hold)return ALL;
        ans|=1<<k;break;
    }
    return ans;
}
void finish(End& z,int i,int d,Word v,int hold,int r=7,int s=7){
    if(d>=g+1){
        for(int a=0;a<7;a++)if(r==7||a==r){
            z.x[a]|=s==7?ALL:(1<<s);
            if(d==g+2)for(int b=0;b<7;b++)if(s==7||b==s)z.y[a][b]=ALL;
        }
        if(d==g+2)return;
    }
    if(i==7 && g==4){
        int allowed=last(v,hold);
        for(int b=0;b<7;b++)if(allowed>>b&1)z.y[r][b]=ALL;
        return;
    }
    if(i==8){
        assert(d==6);
        z.y[r][s]|=last(v,hold);
        return;
    }
    auto turn=[&](int p){
        for(int swap=0;swap<=int(p!=hold);swap++){
            moves(d,i,v,swap?hold:p,[&](int e,Word b){
                finish(z,i+1,e,b,swap?p:hold,i==6?p:r,i==7?p:s);
            });
        }
    };
    if(i<6)turn(tape[i]);
    else for(int p=0;p<7;p++)if(p!=r)turn(p);
}
// X-first, Y-first. High byte primary, low byte secondary. No total over 210.
struct Value {
    int x=0,y=0;
    void merge(Value a){x=max(x,a.x);y=max(y,a.y);}
    void add(Value a){x+=a.x;y+=a.y;}
};
Value solve(Word v,int hold){
    Value result;
    for(int u=0;u<=int(tape[0]!=hold);u++){
        int h1=u?tape[0]:hold;
        moves(0,0,v,u?hold:tape[0],[&](int d1,Word v1){
            Value c[7];
            for(int k=0;k<=int(tape[1]!=h1);k++){
                int h2=k?tape[1]:h1;
                moves(d1,1,v1,k?h1:tape[1],[&](int d2,Word v2){
                    if(g==4){
                        End z;
                        finish(z,2,d2,v2,h2);
                        for(int r=0;r<7;r++)if(z.x[r]){
                            int n=0;
                            for(int s=0;s<7;s++)n+=int(s!=r && z.y[r][s]);
                            c[r].merge({6*256+n,n*256+6});
                        }
                        return;
                    }
                    Value m[7][7];
                    for(int l=0;l<=int(tape[2]!=h2);l++){
                        int h3=l?tape[2]:h2;
                        moves(d2,2,v2,l?h2:tape[2],[&](int d3,Word v3){
                            End z;
                            finish(z,3,d3,v3,h3);
                            for(int r=0;r<7;r++)if(z.x[r])for(int s=0;s<7;s++)if(s!=r && (z.x[r]>>s&1)){
                                int n=popcount(unsigned(z.y[r][s]&~((1<<r)|(1<<s))));
                                m[r][s].merge({5*256+n,n*256+5});
                            }
                        });
                    }
                    for(int r=0;r<7;r++){
                        Value row;
                        for(Value a:m[r])row.add(a);
                        c[r].merge(row);
                    }
                });
            }
            Value b;
            for(Value a:c)b.add(a);
            result.merge(b);
        });
    }
    return result;
}
#ifndef MULTI_HOLE
int main(){
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    setup();
    string word,h;
    int id;
    while(cin>>id>>word>>h){
        Word v=0;
        for(int i=0,x;i<9;i++){cin>>x;v|=Word(x)<<(10*i);}
        g=int(h.size())-2;assert(g==4||g==5);
        for(int i=0;i<g+2;i++)holes[i]=h[i]-'0';
        for(int i=0;i<6;i++)tape[i]=types.find(word[i+1]);
        Value z=solve(v,types.find(word[0]));
        cout<<id<<' '<<z.x/256<<' '<<z.x%256<<' '<<z.y%256<<' '<<z.y/256<<'\n';
    }
    return 0;
}
#endif
