"""Time each mode once and verify all results. Optional second pass in reverse order."""
import lzma,sys
from bench import measure
from study import strip
reverse='--reverse' in sys.argv
modes=['act','full','prune']
for mode in (reversed(modes) if reverse else modes):
    name='target/'+mode+('.reverse' if reverse else '.solo')
    measure(mode,name)
    assert strip(name)==lzma.open('evidence/'+mode+'.xz').read()
