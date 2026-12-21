// Offline counterfactual: restrict only the first layer to the proved
// common prefix. All deeper layers still have budget 56. No future draws.
static int rerank(const Input& a,const Profile& prof,int prefix){
    assert(prefix>0 && prefix<=prof.n[0]);
    Position beam[56];
    static Position tmp[56*68];
    memcpy(beam,prof.kept[0],prefix*sizeof(Position));
    int n=prefix;
    for(int t=1;t<5;t++){
        int k=0;bool goal=false;Position win{};
        for(int i=0;i<n;i++){
            const auto& s=beam[i];
            Cert group;
            generate(group,context(s,a,t),INF);
            for(int j=0;j<group.n;j++){
                auto& e=group.edge[j];
                int pair=t==1?100*(s.first/100)+e.cmd:s.first;
                Position v{e.board,e.z,e.held,s.digs+e.dig,pair,e.cost};
                if(v.digs==a.g){
                    if(!goal || v<win)win=v;
                    goal=true;
                }else{
                    v.score-=86*s.digs;tmp[k++]=v;
                }
            }
        }
        if(goal)return win.first/100;
        if(!k)break;
        n=select_beam(tmp,k,beam,t==4);
    }
    return beam[0].first/100;
}
