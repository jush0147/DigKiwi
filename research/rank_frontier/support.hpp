// Included in namespace front. Lanes are placements sharing an orientation,
// ordered by the x coordinate of the leftmost cell. All amounts are bytes.
struct Outline {
    int w,z,first;
    unsigned mask;
    int lo[4];
    __m128i fixed[10];
};
static Outline shape[7][4];
static int rotations[7];
static __m128i missing_lane[1024];
static inline __m128i num(int v){return _mm_set1_epi8(char(v));}
static void prepare(){
    graph::prepare();
    for(int m=0;m<1024;m++){
        unsigned char a[16];
        for(int i=0;i<16;i++)a[i]=(m>>i&1)?0:255;
        missing_lane[m]=_mm_loadu_si128((const __m128i*)a);
    }
    for(int p=0;p<7;p++){
        for(int i=0;i<int(anypos[p].size());){
            const auto& t=anypos[p][i];
            auto& o=shape[p][rotations[p]++];
            o.first=i;
            int hi[4]{};
            fill_n(o.lo,4,4);
            for(int z=0;z<4;z++)for(int x=0;x<4;x++)if((t.m>>(z*10+x))&1){
                o.w=max(o.w,x+1);o.z=max(o.z,z+1);
                o.lo[x]=min(o.lo[x],z);hi[x]=z+1;
            }
            assert(t.x==0);
            int positions=11-o.w;
            for(int x=0;x<positions;x++)assert(anypos[p][i+x].m==(t.m<<x));
            o.mask=(1u<<positions)-1;
            for(int h=0;h<10;++h){
                unsigned char a[16]{};
                for(int x=0;x<positions;x++){
                    int j=h-x;
                    int nh=j>=0 && j<o.w?hi[j]-o.lo[j]:0;
                    int wall=(x==0?hi[0]-o.lo[0]:0)
                            +(x==positions-1?hi[o.w-1]-o.lo[o.w-1]:0);
                    int bump=24*nh+5*wall+10*(envelope[p]-gain(t.m));
                    assert(bump>=0 && bump+50*(o.w-1)+7*o.z<255);
                    a[x]=bump;
                }
                o.fixed[h]=_mm_loadu_si128((const __m128i*)a);
            }
            i+=positions;
        }
    }
}
static inline __m128i skyline(U b){
    __m128i top=num(4);
    for(int z=1;b;++z,b>>=10)
        top=_mm_blendv_epi8(num(4+z),top,missing_lane[b&ROW]);
    return top;
}
static inline __m128i penalties(__m128i top,const Outline& o,int h,int z){
    __m128i a=_mm_sub_epi8(top,num(o.lo[0]));
    __m128i b=_mm_sub_epi8(_mm_srli_si128(top,1),num(o.lo[1]));
    __m128i c=_mm_sub_epi8(_mm_srli_si128(top,2),num(o.lo[2]));
    __m128i d=_mm_sub_epi8(_mm_srli_si128(top,3),num(o.lo[3]));
    __m128i y=a;
    if(o.w>1)y=_mm_max_epu8(y,b);
    if(o.w>2)y=_mm_max_epu8(y,c);
    if(o.w>3)y=_mm_max_epu8(y,d);
    __m128i u=_mm_andnot_si128(_mm_cmpeq_epi8(a,y),num(50));
    if(o.w>1)u=_mm_add_epi8(u,_mm_andnot_si128(_mm_cmpeq_epi8(b,y),num(50)));
    if(o.w>2)u=_mm_add_epi8(u,_mm_andnot_si128(_mm_cmpeq_epi8(c,y),num(50)));
    if(o.w>3)u=_mm_add_epi8(u,_mm_andnot_si128(_mm_cmpeq_epi8(d,y),num(50)));
    __m128i dz=_mm_subs_epu8(y,num(z+4-o.z));
    __m128i growth=_mm_sub_epi8(_mm_slli_epi16(dz,3),dz);
    return _mm_add_epi8(_mm_add_epi8(u,growth),o.fixed[h]);
}
static inline int least(__m128i a){
    auto h=_mm_minpos_epu16(_mm_min_epu16(_mm_and_si128(a,_mm_set1_epi16(255)),_mm_srli_epi16(a,8)));
    return _mm_extract_epi16(h,0);
}
#ifdef VERIFY
static long long verified,legal,sharp;
#endif
static inline void refine(Node& x,const Position& s,const Key& k,int end,Result& result){
    auto top=skyline(x.board);
    int pending=INF;
    Position parent{k.board,s.height,k.hold,0,-1,0};
    auto& r=result.r;
    for(int sw=0;sw<=1;sw++){
        uint64_t need=x.todo[sw];
        if(!need)continue;
        int p=sw?(k.hold==7?k.extra:k.hold):k.cur;
        int held=sw?k.cur:k.hold;
        int base=s.score+holdcost[held]-holdcost[s.held]-4-10*envelope[p];
        if(base>end){pending=min(pending,base);continue;}
        int cutoff=min(254,end-base);
        __m128i unseen=num(255);
        uint64_t take=0;
        for(int j=0;j<rotations[p];++j){
            const auto& o=shape[p][j];
            unsigned active=(need>>o.first)&o.mask;
            if(!active)continue;
            auto v=penalties(top,o,k.h,s.height);
            auto good=_mm_cmpeq_epi8(_mm_subs_epu8(v,num(cutoff)),num(0));
            unsigned chosen=unsigned(_mm_movemask_epi8(good))&active;
            take|=uint64_t(chosen)<<o.first;
            unseen=_mm_min_epu8(unseen,_mm_or_si128(v,missing_lane[active^chosen]));
#ifdef VERIFY
            unsigned char costs[16];_mm_storeu_si128((__m128i*)costs,v);
            for(unsigned y=active;y;y&=y-1){
                int l=__builtin_ctz(y);
                const auto& tile=anypos[p][o.first+l];
                ++verified;
                Position child;
                if(!add(parent,k.h,held,0,tile,child))continue;
                ++legal;
                assert(!child.digs);
                auto under=[](U board){
                    int u=0,below=ROW;
                    for(;board;board>>=10){
                        u+=__builtin_popcount((int(board)&ROW)&~below);
                        below=int(board)&ROW;
                    }
                    return u;
                };
                int delta=50*(under(child.board)-under(s.board))+7*(child.height-s.height);
                int nh=0,wall=0;
                for(Mask m=tile.m;m;m>>=10){nh+=(m>>k.h)&1;wall+=(m&1)+((m>>9)&1);}
                assert(costs[l]==delta+24*nh+5*wall+10*(envelope[p]-gain(tile.m)));
                int real=child.score+blocked(child,k.h)-86*s.digs;
                assert(real>=base+costs[l]);
                sharp+=real==base+costs[l];
            }
#endif
        }
        x.todo[sw]^=take;
        int v=least(unseen);
        if(x.todo[sw]){assert(v>cutoff && v<255);pending=min(pending,base+v);}
        int count=__builtin_popcountll(take);
        r.actual+=count;
        if(x.born<now)r.later+=count;else r.same+=count;
        for(;take;take&=take-1)insert(x,parent,k.h,held,sw,anypos[p][__builtin_ctzll(take)],INF);
    }
    x.pending=pending==INF?INF:pending+86*s.digs;
#ifdef VERIFY
    assert(pending>end);
#endif
}
