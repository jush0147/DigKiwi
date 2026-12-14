"""Deterministic edits to the two hidden layers of the 64 x 32 BC-4 model."""
from hashlib import sha256
from pathlib import Path
import sys

PARENT = 'ef417ca6fbf97816e62168ad5f9b7c9e9bdc8089a8148ddbb8d7a0baf6d265c3'
# Sparse IDs are the ones in extract_spatial_features_ex at 7945702.
# A condition consists of required bits, veto bits and a change to the raw
# residual before saturation, assuming the receiving unit stays in range.
GATES = {
    'triple': [
        ([333,289], [], -.22), ([332,289], [334], -.12),
        ([185,289,293], [], -.16), ([330], [333], .14),
        ([298], [361], .15), ([334], [361], .09)],
    'fork': [
        ([333,305], [365], -.18), ([331,333], [], -.15),
        ([330], [166,173], .26), ([309,298], [], .15),
        ([332,289], [328], -.13), ([297,361], [], -.10)],
    'uncover': [
        ([300,285], [], -.29), ([303,285], [], -.25),
        ([301,312], [], -.16), ([306], [361], .23),
        ([307,365], [], .15), ([297,361], [], -.18)],
    'stair': [
        ([249,285], [], -.18), ([250,289], [], -.13),
        ([253,289], [], -.13), ([265,333], [], -.18),
        ([264], [166,173], .30), ([280], [166,173], .16)],
    'well': [
        ([330,166], [], -.21), ([310,285], [], -.16),
        ([335], [166,173], .22), ([336], [], .28),
        ([311], [], .22), ([312,303], [], -.25)],
    'surface': [
        ([293,327,185], [], -.22), ([366,333], [], -.13),
        ([368,365], [], .13), ([369], [361], .19),
        ([296], [361], .17), ([328,298], [], .20)],
    'race': [
        ([185,289], [334], -.26), ([333,293], [], -.21),
        ([305,361], [], -.11), ([332,327], [], -.18),
        ([330,309], [], .11), ([307], [361], .16)],
    'clutch': [
        ([330,333], [], -.31), ([334], [173], .22),
        ([333,289], [304], -.17), ([335,309], [], .18),
        ([310], [], -.13), ([300,361], [], -.14)]
}
FAMILIES = list(GATES) + ['cascade','opportunity','deny','complement',
                         'contrast','center','bottleneck','cross']
SLOTS = (23,48,56,55,8,17,42,13)
GAINS = (.35,.80,1.45,2.15)

# Perturb the inputs of four influential H1 units separately from
# strengthening their links into H2. Each group targets different inputs.
INPUTS = {
    'refit': [1+j for j in (330,331,332,333,334,335,336,337)],
    'mass': [1+j for j in (327,328,329,365,366,367,368,369)],
    'peaks': [375+j for j in (18,20,21,23,25,47,48,63,65,88)],
    'buried': [375+j for j in (28,36,42,43,44,45,46,72,73)],
    'neighbor': [1+j for j in range(120,160)],
    'contours': [1+j for j in range(249,281)],
}
def make(parent, family, gain):
    assert sha256(parent).hexdigest() == PARENT
    lines = parent.decode().splitlines()
    assert lines[0] == 'SPATIAL_VAL_V5 374 90 64 32'
    w = [list(map(float,row.split())) for row in lines[6:471]]
    u = [list(map(float,row.split())) for row in lines[471:536]]
    v = list(map(float,lines[537].split()))
    def detector(i, need, avoid):
        # ReLU(1 - missing - vetoes) is exactly zero or one.
        for row in w: row[i] = 0.
        w[0][i] = 1-len(need)
        for k in need: w[k+1][i] = 1.
        for k in avoid: w[k+1][i] = -1.
        u[i+1] = [0.]*32
    if family in GATES:
        for i,(need,avoid,change) in zip(SLOTS,GATES[family]):
            detector(i,need,avoid)
            j = 14 if change < 0 else 4
            u[i+1][j] = gain * change / v[j]
    elif family in ('cascade','opportunity','deny','complement'):
        # Two distinct tests at the first layer. The second layer combines
        # their results with another threshold, preserving all output weights.
        tests = {
            'cascade': [([333],[]),([289],[]),([293],[]),([332],[])],
            'opportunity': [([300],[]),([303],[]),([285],[]),([361],[])],
            'deny': [([185],[334]),([289],[]),([327],[]),([305],[])],
            'complement': [([333],[]),([305],[]),([366],[]),([289],[])],
        }[family]
        for i, (need,avoid) in zip(SLOTS,tests): detector(i,need,avoid)
        for j,inputs in [(2,(0,1,2,3)), (13,(0,2)), (6,(1,3))]:
            for row in u: row[j]=0.
            u[0][j] = -gain * 2 * (len(inputs)//2)
            for m in inputs: u[1+SLOTS[m]][j]=gain*2
    elif family == 'contrast' or family in INPUTS:
        # Compared with contrast-0.80, only incoming H1 weights vary.
        strength = gain if family == 'contrast' else .80
        for i in (22,36,43,60):
            for j in (4,14,19,22,25,29):
                u[i+1][j] *= 1+.65*strength
            w[0][i] -= .09*strength
            for pos in INPUTS.get(family, ()):
                w[pos][i] *= gain
    elif family == 'center':
        # Depend less on absolute cells and more on the windows around holes.
        for k in [*range(80),*range(120,160)]:
            for i in range(64): w[k+1][i] *= 1+gain*(-.24 if k<80 else .39)
        for i in (22,36,43):
            u[i+1] = [a*(1+.18*gain) for a in u[i+1]]
    elif family == 'bottleneck':
        for i,sign in [(43,1),(22,1),(36,-1)]:
            for k in (332,333,289,305): w[k+1][i] += .19*gain*sign
            for k in (307,334,335): w[k+1][i] -= .17*gain*sign
            u[i+1][14] -= .14*gain*sign
    elif family == 'cross':
        for i,(need,avoid,delta) in zip(SLOTS,GATES['fork']):
            detector(i,need,avoid)
            for j in (4,14,19,22,25,29):
                u[i+1][j] = gain*delta/(6*v[j])
        for j in (4,14,19):
            u[0][j] -= .07*gain
    else: raise ValueError(family)
    for n,row in enumerate(w+u,6):
        lines[n]=' '.join(f'{a:.7f}' for a in row)
    return ('\n'.join(lines)+'\n').encode()

if __name__ == '__main__':
    src, name, multiplier, out = sys.argv[1:]
    Path(out).write_bytes(make(Path(src).read_bytes(),name,float(multiplier)))
