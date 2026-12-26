import json
from score import readlines
with open('target/checks','w') as f:
    for a in readlines('short'):
        if a['idx'] in [208,415,480,507,1087,92]:print(json.dumps(a),file=f)
