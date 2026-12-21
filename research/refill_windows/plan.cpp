#include "reuse.hpp"
#include <ctime>
extern "C" int64_t tick(){
    timespec t;
    assert(clock_gettime(CLOCK_THREAD_CPUTIME_ID,&t)==0);
    return int64_t(t.tv_sec)*1000000000+t.tv_nsec;
}
extern "C" void fresh(){generation+=2;}
extern "C" void decide(const uint16_t* rows,int z,int hold,const uint8_t* q,
                        const uint8_t* holes,int g,int mode,int* out){
    Input a{};
    a.hold=hold;a.g=g;a.z=z;
    assert(z<=8 && g<=9 && g>0);
    for(int i=0;i<z;i++)a.board|=U(rows[i])<<(10*i);
    memcpy(a.q,q,6);memcpy(a.holes,holes,g);
    auto r=mode==2?solve<2>(a,5,g):mode==1?solve<1>(a,5,g):solve<0>(a,5,g);
    out[0]=r.first;out[1]=r.second;out[2]=r.work;out[3]=r.hit;out[4]=r.prev;out[5]=r.read;
}
