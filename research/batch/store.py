"""Store what earlier runs kept when their own last step did not do it. Usage: store.py RUN.. > jobs.json"""
import json, sys
print(json.dumps([dict(name=f'store-{r}', commit='26dfaceba621267211d91d8cea56a7373ffdd8ed', data=r, pattern='out-*', build='true',
                       run='ls "$DATA_IN" | tee "$OUT/kept.txt"; cp -r "$DATA_IN"/. "$OUT/.."') for r in sys.argv[1:]], indent=1))
