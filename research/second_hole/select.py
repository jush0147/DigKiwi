import json
from collections import Counter
c=Counter()
with open('target/short','w') as out:
    for row in open('target/options'):
        a=json.loads(row)
        if len(a['holes'])==3 or a['idx']==92:
            c[a['idx']]+=1
            out.write(row)
print('g=3',len(c)-1,sum(c.values())-c[92],'index 92',c[92])
