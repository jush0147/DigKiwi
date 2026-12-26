"""Apply the #205 correction only to isolated snapshots of the historical studies."""
from pathlib import Path
import re
import subprocess,sys
base='62423ca4dade1ba228327e47b0896df25e398c88'
root=Path('target/ref')
root.mkdir(parents=True,exist_ok=True)
folders=['visible_bridges','slot_certificates','double_return','second_hole','prep_timing','sharp_bound','window_code']
p=subprocess.Popen(['git','archive',base,'block-stacker','support',*['research/'+i for i in folders]],cwd='../..',stdout=subprocess.PIPE)
subprocess.run(['tar','-xf','-','-C',root],stdin=p.stdout,check=True)
assert p.wait()==0
root=root/'research'
closure=Path('src/main.rs').read_text().split('// Same collision')[1]
closure=closure[closure.index('fn closure('):closure.index('// A node')]
for name in ('second_hole','double_return','slot_certificates'):
    f=root/name/'src/main.rs'
    old=f.read_text()
    assert old.count('let mut rests = m & 1023 != 1 << h;')==1
    new=old.replace('let mut rests = m & 1023 != 1 << h;', 'let mut rests = m & 1023 != 1 << h || (m >> 10) & v != 0;')
    new=new.replace('Lowest row 1 is grounded unless the only foot fits in the garbage hole.', 'The entire shifted piece must be tested even at height 1.')
    if name!='slot_certificates' and 'original-bfs' not in sys.argv:
        new,n=re.subn(r'self.lib\[&k.p\]\s*.rotations\s*.moves\(&unpack\(k.v\), k.h, 9, k.dig\)\s*.keys\(\)\s*.map\(pack\)\s*.collect\(\)',r'closure(&self.lib[&k.p].rotations,k.v,k.h)[k.dig as usize].iter().copied().collect()',new)
        assert n==1
        new+='\n'+closure
    f.write_text(new)
for name in folders:(root/name/'target').mkdir(exist_ok=True)
