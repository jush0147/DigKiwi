#include "ten.h"
struct Tail:Ten{
 void test(){
  int mask,k,g,n;
  string holes,src;
  char hold;
  while(cin>>goal>>holes>>src>>hold>>mask>>k>>g>>n){
    Pos root{{},0,0,int(types.find(hold))};
    root.c.n=n;for(int j=0;j<n;j++)cin>>root.c.b[j];
    for(int j=0;j<goal;j++){
     spare[j]=10-goal;h[j]=kernel[j].hole[6]=holes[j]-'0';kernel[j].reverse=false;
    }
    for(int j=0;j<6;j++)q[j]=types.find(src[j]);
    setup(mask);
    assert(k>=4&&g>=goal&&k<=6&&goal>0&&10-k-goal<=5);
    emit=true;
    auto start=clock();
    side=0;nodes=work=0;stopped=false;
    Mask found;
    cout<<words.size();
    for(level=2;level>=1;level--){
     auto hits=visit(root,g,k,0,all);
     assert(hits.legal==hits.unionOfPaths);
     if(level==2)found=hits.legal;
     write(hits.unionOfPaths);
    }
    cout<<" "<<nodes<<" "<<clock()-start<<"\n";
    for(int i=0;i<int(words.size());i++)if(found[i]){
        cout<<"W "<<words[i];
        for(int j=k;j<length[k][i];j++)cout<<" "<<token(path[k][i][j]);
        cout<<"\n";
    }
    cout<<".\n";
  }
 }
};
int main(){readRules();static Tail v;v.test();}
