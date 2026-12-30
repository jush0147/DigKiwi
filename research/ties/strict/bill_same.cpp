// bill_same.cpp     The fast sum of order.cpp against the first one on random rows and random sets of rows gone.
#define main order_main
#include "../order.cpp"
#undef main
#include <random>
int main(){ mt19937_64 g(1); long bad=0,n=20000000; for(long i=0;i<n;i++){ A r; r.fill(0); int h=g()%12,p=g()%4; for(int y=0;y<h;y++){ int a=g()&FULL,b=g()&FULL,c=g()&FULL; r[y]=p==0?a:p==1?a|b:p==2?a|b|c:a&b; } uint32_t gone=g()&g()%4096; if(i%3==0)gone=(1u<<g()%13)-1; Bill x=bill(r,gone),y=slow_bill(r,gone); bad+=x.locks!=y.locks||x.odd!=y.odd; } printf("%ld of %ld differ\n",bad,n); }
