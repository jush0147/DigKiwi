// Necessary equality screen in the straight-drop model. Evaluate all x,y in one walk.
#define MULTI_HOLE
#include "screen.cpp"
struct Reach {
    int strong=0;
    int possible[10]={};
    int pair[10][7]={};
    void suffix(int i,int d,Word v,int h,int xs){
        if(!xs)return;
        if(d==4){
            for(unsigned bits=xs;bits;bits&=bits-1){
                int x=countr_zero(bits);
                for(auto t:dig[x][h])if(!(v&t.sky)){strong|=1<<x;break;}
                if(i<6){
                    for(auto t:dig[x][tape[i]])if(!(v&t.sky)){strong|=1<<x;break;}
                    holes[4]=x;
                    for(int s=0;s<=int(tape[i]!=h);s++){
                        moves(4,i,v,s?h:tape[i],[&](int e,Word w){
                            if(e==4)suffix(i+1,e,w,s?tape[i]:h,1<<x);
                        });
                    }
                }else if(!(strong>>x&1)){
                    for(int r=0;r<7;r++)if(r!=3 && r!=h){
                        for(auto t:dig[x][r])if(!(v&t.sky)){
                            possible[x]|=1<<r;
                            Word z=cleared(v,t.mask);
                            for(int y=0;y<10;y++)if(y!=x)for(auto u:dig[y][h]){
                                if(!(z&u.sky)){pair[x][r]|=1<<y;break;}
                            }
                        }
                    }
                }
            }
            return;
        }
        for(int s=0;s<=int(tape[i]!=h);s++){
            moves(d,i,v,s?h:tape[i],[&](int e,Word w){suffix(i+1,e,w,s?tape[i]:h,xs);});
        }
    }
};
int main(){
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    setup();g=4;
    string word,h;
    int id;
    while(cin>>id>>word>>h){
        Word v=0;
        for(int i=0,x;i<9;i++){cin>>x;v|=Word(x)<<(10*i);}
        for(int i=0;i<4;i++)holes[i]=h[i]-'0';
        for(int i=0;i<6;i++)tape[i]=types.find(word[i+1]);
        int hold=types.find(word[0]);
        int strong=0;
        int cnt[10][10]={};
        for(int u=0;u<=int(tape[0]!=hold);u++){
            moves(0,0,v,u?hold:tape[0],[&](int d,Word w){
                Reach a;
                a.suffix(1,d,w,u?tape[0]:hold,1023^(1<<holes[3]));
                strong|=a.strong;
                for(int x=0;x<10;x++)if(!(a.strong>>x&1) && a.possible[x]==119){
                    for(int y=0;y<10;y++)if(y!=x){
                        int n=0;
                        for(int r=0;r<7;r++)n+=a.pair[x][r]>>y&1;
                        cnt[x][y]=max(cnt[x][y],n);
                    }
                }
            });
        }
        for(int x=0;x<10;x++)for(int y=0;y<10;y++)if(cnt[x][y]>=5)
            cout<<id<<' '<<word<<' '<<h<<x<<y<<' '<<(strong>>x&1)<<' '<<cnt[x][y]<<'\n';
    }
}
