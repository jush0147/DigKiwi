// Recompute the actual short-cap choices without ever passing the suffix.
#include "plan.cpp"
#include <sstream>
int main(){
    setup();
    int held,answer,depth,work;
    string b,q,h;
    long long count=0;
    while(cin>>b>>held>>q>>h>>answer>>depth>>work){
        U bits=0;
        for(char c:b)bits=bits*16+(c<='9'?c-'0':10+c-'a');
        uint16_t rows[8]={};
        int z=0;
        while(bits){
            assert(z<8);
            rows[z++]=bits&1023;
            bits>>=10;
        }
        uint8_t src[6];
        assert(q.size()==6);
        for(int i=0;i<6;i++)src[i]=pc.find(q[i]);
        vector<uint8_t> holes;
        for(char c:h)holes.push_back(c-'0');
        int out[27]={},g=holes.size();
        plan(rows,z,held,src,holes.data(),g,56,out);
        assert(out[g-1]==answer && out[9+g-1]==depth && out[18+g-1]==work);
        count++;
    }
    assert(cin.eof());
    cout<<count<<" masked matches\n";
}
