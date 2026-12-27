import json
from solve import read

for i,(x,s) in enumerate(zip(read('probe'), read('psolutions'), strict=True)):
    if s and s[1][0] < s[1][2]:
        print(json.dumps(dict(x, probe_id=i), separators=(',',':')))
