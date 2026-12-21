// Extra audit after the trial. No include of the new search implementation.
#include "../overlap/plan.cpp"
int main(){
    setup();
    int hold,want,work;
    string board,holes,queue;
    int n=0;
    while(cin>>hold>>board>>holes>>queue>>want>>work){
        U digits=0;
        for(char c:board)digits=digits*16+(c<='9'?c-'0':c-'a'+10);
        uint16_t row[8]{};
        int z=0;
        while(digits){assert(z<8);row[z++]=digits&1023;digits>>=10;}
        uint8_t q[6],slots[9];
        int g=holes.size();
        assert(1<=g && g<=9 && queue.size()==6);
        for(int i=0;i<6;i++)q[i]=pc.find(queue[i]);
        for(int i=0;i<g;i++)slots[i]=holes[i]-'0';
        int out[27]{};
        plan(row,z,hold,q,slots,g,56,out);
        assert(out[g-1]==want && out[18+g-1]==work);
        n++;
    }
    assert(cin.eof());
    cout<<n<<'\n';
}
