// legal_same.cpp TABLES SAMPLES     The copy in legal.h against the engine's answers from print.patch.
#include "legal.h"
int main(int,char**v){ Legal g; if(!g.load(v[1]))return puts("tables?"),1; FILE*f=fopen(v[2],"r"); uint64_t a,h,o[4],s; int p; long n=0,bad=0; while(fscanf(f,"%lu%lu%d%lu%lu%lu%lu%lu",&a,&h,&p,o,o+1,o+2,o+3,&s)==8){ uint64_t q[4]; g.landings(p,a,h,q); n++; for(int r=0;r<4;r++)bad+=q[r]!=o[r]; } printf("%ld samples, %ld differ from the engine\n",n,bad); return bad!=0; }
