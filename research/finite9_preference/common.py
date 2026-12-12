from pathlib import Path
import json, sys

HERE=Path(__file__).resolve().parent
DATA=HERE/"data"
IM=HERE.parent/"finite9_imitation"
sys.path.insert(0,str(IM))
from games import audit, checksum, ex
from report import stats

CASES=[(t,start+i) for i in range(20) for t,start in (("fresh9",11914735601),("cap9",11953972401))]
ARMS=("base","uniform","preference")
