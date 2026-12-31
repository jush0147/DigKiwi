"""Input for the two exact-reply searches at 33 locks in game 56."""
from chase import emit

def jobs():
    for w in ('I','L','IL','LI'):
        yield w,'O',[9,1],[5,7,2,8,0],'LTZJOS'+w

if __name__=='__main__':emit(jobs())
