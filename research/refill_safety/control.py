from safety import *

def prev():
    with lzma.open('../refill_reset/evidence/fast.xz','rt') as f:
        for i,row in enumerate(map(json.loads,f)):
            row[1]=i
            yield row
if __name__=='__main__':sweep('control',prev(),(1,2,3))
