// Evaluate reverse motion only, on the same dig in each model of the upper rows.
#include <iostream>
#include <vector>
#include <cassert>
using namespace std;
constexpr unsigned full=1023;
struct Shape {int p,r,x;};
#include "reverse.h"

int main(){
    setup();
    Shape f;
    int h,n;
    while(cin>>f.p>>f.r>>f.x>>h>>n){
        unsigned a[20]{};
        assert(n>=0&&n<=20);
        for(int i=0;i<n;i++)cin>>a[i];
        assert(cin);
        cout<<reachable(a,n,h,f,-1);
        for(int k=1;k<=8;k++){
            cout<<' '<<reachable(a,k,h,f,-1,true)<<' '<<reachable(a,k,h,f,-1,false);
        }
        cout<<'\n';
    }
}
