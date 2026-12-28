"""Exact code sizes by which of the other two columns the encoder may inspect."""
from cells import *

def main():
    cases=list(read('input'))
    data=list(map(json.loads,open('target/contexts')))
    with open('target/rules','w') as out:
        for j in range(3):
            for scope in ('root','3','2','1','0'):
                for mode in range(4):
                    if mode!=3 and scope not in ('root','0'):continue
                    d={}
                    for i,t,a,c,m,v in data:
                        if t!=j:continue
                        h=cases[i][1]
                        pre=str(i) if scope=='root' else (h[-int(scope):] if scope!='0' else '')
                        for s,b in v.items():
                            key=pre,(-1,int(s)//10,int(s)%10,int(s))[mode]
                            d[key]=d.get(key,ALL)&int(b,16)
                    rules={k:covers(mask) for k,mask in d.items()}
                    width=max(map(len,rules.values()))
                    hardest=[k for k,v in rules.items() if len(v)==width]
                    print('xyz'[j],scope,mode,'max',width,'keys at max',len(hardest),'example',hardest[0],flush=True)
                    for k,v in sorted(rules.items()):
                        print(json.dumps([j,scope,mode,*k,v],separators=(',',':')),file=out)
if __name__=='__main__':main()
