"""One decision on the first attempt. This code is frozen before the draw."""
from pathlib import Path
import subprocess
import json


def consider(o, ms_left, setup, horizon, binary: Path):
    """None waits. True exchanges. False commits to this start."""
    t=o["locked"]
    if not 80<=t<=120:
        return None
    reserve=96000 if horizon==161 else 105000
    margin=ms_left-setup-reserve
    if margin>1000:
        return None
    if margin<0:
        return False
    score=json.loads(subprocess.check_output([binary,"score"],input=(json.dumps(o)+"\n").encode()))
    if score is None:
        return False
    _,mean,moment=score
    projected=100-o["remaining"]+(mean+moment)/2000
    return projected < .535*(t+14)+.75
