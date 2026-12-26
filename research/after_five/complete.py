"""Check or regenerate the larger archive without stopping at a perfect pair."""
from measure8 import *
def audit(build,src,regenerate):
    path=src/'untruncated.gz'
    raw=gzip.decompress(path.read_bytes()).decode()
    assert 'perfect' not in raw
    if regenerate:
        data=encode([*rules(),*(r for x in cases() for r in x[3])])
        complete=subprocess.check_output([build/'rescue','complete'],text=True,input=data)
        assert raw==complete
    out=analyse(raw,build/'untruncated' if regenerate else None)
    assert len(out)==43
    assert list(csv.DictReader((src/'values.csv').open()))==[{k:str(v) for k,v in r.items()} for r in out]
if __name__=='__main__':audit(Path(sys.argv[1]),Path(sys.argv[2]),'--complete' in sys.argv)
