// Reader for the original #78 eight-arm archive.
struct Task {Input a;int d,cmd,bak,work,read,event;};
vector<vector<Task>> data;
void load_trials(int count){
    string tag,arm,src,holes,board,line;
    while(int(::data.size())<count && cin>>tag>>arm>>src>>holes){
        assert(tag=="S");
        vector<Task> game;
        for(int i=0;i<8;i++){
            int n,d;
            cin>>tag>>arm>>n>>d;
            assert(tag=="A");getline(cin,line);
            if(arm!="A"){for(int j=0;j<n;j++)getline(cin,line);continue;}
            int pos=0,prior=9;
            for(int j=0;j<n;j++){
                Task q{};
                auto& a=q.a;
                int v[25],lines,dig;
                cin>>a.g>>a.hold>>board;
                for(int& z:v)cin>>z;
                cin>>lines>>dig;
                q.cmd=v[0];q.bak=v[1];q.work=v[2];q.read=v[3];q.d=pos;
                for(char c:board)a.board=a.board*16+(c<='9'?c-'0':10+c-'a');
                for(U b=a.board;b;b>>=10)a.z++;
                for(int k=0;k<6;k++)a.q[k]=pc.find(src[j+(a.hold!=7)+k]);
                for(int k=0;k<a.g;k++)a.holes[k]=holes[pos+k]-'0';
                q.event=prior<9 && a.g==9;
                prior=a.g;pos+=dig;
                game.push_back(q);
            }
        }
        ::data.push_back(game);
    }
}
