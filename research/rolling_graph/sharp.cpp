#include "graph.hpp"
int main(){
    setup();graph::prepare();
    for(int p=0;p<7;p++){
        int seen=0;
        for(const Tile& tile:anypos[p]){
            int x=10;
            for(Mask m=tile.m;m;m>>=10)x=min(x,__builtin_ctz(m&ROW));
            if(x!=2)continue;
            // Place at row zero. Fill every cell below the outline
            // and every side column except column nine. Hole is zero.
            ++seen;
            int z=0;
            U board=0;
            unsigned sky=0;
            for(Mask m=tile.m;m;m>>=10){
                sky|=m&ROW;
                board|=U(511&~sky)<<(10*z++);
            }
            Position start{board,z,7,0,0,0},b;
            // Recompute both endpoints from raw masks.
            auto cost=[](U u){
                int result=0;
                unsigned below=ROW;
                for(;u;u>>=10){
                    int r=u&ROW;
                    int cells=__builtin_popcount(r),edges=0;
                    for(int j=0;j<9;j++)edges+=((r>>j)^(r>>(j+1)))&1;
                    result+=7+5*edges+3*cells+50*__builtin_popcount(r&~below);
                    if(r&1)result+=16+4*(10-cells);
                    below=r;
                }
                return result;
            };
            assert(add(start,0,7,0,tile,b));
            assert(!b.digs && b.board==(board|tile.m) && b.height==z);
            assert(b.score+blocked(b,0)==cost(b.board));
            int delta=cost(b.board)-cost(board);
            assert(delta==-4-10*graph::gain(tile.m));
            cout<<pc[p]<<" r "<<tile.r<<" board "<<uint64_t(board)<<" after "<<uint64_t(b.board)
                <<" delta "<<delta<<" worst "<<-4-10*graph::envelope[p]<<endl;
        }
        assert(seen>0);
    }
}
