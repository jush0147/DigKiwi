"""Make a disposable instrumented engine copy. Never install these probes in the player."""
import shutil,sys
from pathlib import Path
root=Path(sys.argv[1]).resolve()
root.mkdir()
for name in ['blockfish-engine','block-stacker','blockfish-client','support']:
    shutil.copytree(name,root/name)
for name in ['Cargo.toml','Cargo.lock','blockfish.proto']:
    shutil.copy(name,root/name)
b=root/'blockfish-engine/src/ai/beam.rs'
src=b.read_text()
a=src.index('    fn endgame_world_ds(')
z=src.index('    fn solve_endgame_ds(',a)
body=src[a:z]
def inject(key,text):
    global body
    assert body.count(key)==1,key
    body=body.replace(key,text)
inject('        root_fp: FastPlace,','        root_fp: FastPlace,\n        probe: Option<usize>,')
inject('        let z_limit = 3usize;',r'''        let z_limit = 3usize;
        // Trace labels never enter the normal scoring function.
        let mut targets = Vec::new();
        let mut force = 0usize;
        if probe.is_some() {
            let input: serde_json::Value = serde_json::from_str(&std::env::var("P1_TARGETS").unwrap()).unwrap();
            let head = idx_to_color(world_q[8] as usize).as_char().to_string();
            if world_q[6..8] == [0,3] {
                if let Some(seq) = input[&head].as_array() {
                    for t in seq {
                        targets.push((serde_json::from_value::<[u16;20]>(t["rows"].clone()).unwrap(),
                                      t["g"].as_u64().unwrap() as u16,t["held"].as_u64().unwrap() as u8));
                    }
                }
            }
            force=std::env::var("P1_RESCUE").unwrap().parse().unwrap();
        }
        let matches = |n:&BeamNode| {
            let k=n.no_g_moves as usize;
            if k==0 || k>targets.len() || n.q_cursor as usize!=k {return false}
            let (rows,g,h)=&targets[k-1];
            n.rem_garbage==*g && n.held==Some(*h) && n.board.rows<=20 &&
                rows.iter().enumerate().all(|(i,&v)|n.board.row(i)&1023==v)
        };
        let inspect = |pool:&[BeamNode], width:usize, stage:&str, ds:usize, z:usize| {
            let rank_probe = force>=80 && force<=90 && probe.is_some() && stage=="bucket" && ds==2;
            if !rank_probe && (targets.is_empty() || !pool.iter().any(&matches)) {return None}
            let mut seen=std::collections::HashSet::new();
            let mut cutoff=None;
            let mut extra=None;
            for (i,n) in pool.iter().enumerate() {
                if !seen.insert(DedupKey {board:n.board,held:n.held,rem_garbage:n.q_cursor as u16}) {continue}
                if seen.len()==width {cutoff=Some(n.score);}
                if rank_probe && seen.len()==force {
                    extra=Some(*n);
                    eprintln!("TRACE {}",serde_json::json!({"w":probe,"stage":"rank-control","rank":force,
                        "depth":n.no_g_moves,"score":n.score,"match":matches(n)}));
                }
                if matches(n) {
                    eprintln!("TRACE {}",serde_json::json!({"w":probe,"stage":stage,"depth":n.no_g_moves,
                        "d":ds,"z":z,"rank":seen.len(),"raw_rank":i+1,"score":n.score,"cut":cutoff,"width":width}));
                    if seen.len()>width && (force==99 || force==n.no_g_moves as usize) {extra=Some(*n);}
                }
            }
            extra
        };''')
inject('            for ch in bucket {','''            let restore = inspect(&bucket,beam_w,"bucket",ds_cur,0);
            for ch in bucket {''')
inject('            let mut best_next_ds_sc = i64::MAX;', '''            if let Some(n)=restore {self.pimc_beam.push(n);}
            let mut best_next_ds_sc = i64::MAX;''')
inject('                self.pimc_next.clear();','''                if !targets.is_empty() {
                    for n in self.pimc_beam.iter().filter(|n|matches(n)) {
                        eprintln!("TRACE {}",serde_json::json!({"w":probe,"stage":"expand","depth":n.no_g_moves,
                            "d":ds_cur,"z":z_sub,"score":n.score}));
                    }
                }
                self.pimc_next.clear();''')
inject('                for i in 0..self.pimc_next.len() {','''                let restore=inspect(&self.pimc_next,sub_w,"setup",ds_cur,z_sub+1);
                for i in 0..self.pimc_next.len() {''')
inject('                        self.pimc_beam.push(ch);\n                    }\n                }','''                        self.pimc_beam.push(ch);
                    }
                }
                if let Some(n)=restore {self.pimc_beam.push(n);}''')
src=src[:a]+body+src[z:]
key='                    fp,\n                    &world_qs[w][..need_q_len],'
assert src.count(key)==1
b.write_text(src.replace(key,'                    fp,\n                    (ri==40).then_some(w),\n                    &world_qs[w][..need_q_len],'))
p=root/'blockfish-engine/examples/astra_9l.rs'
s=p.read_text()
key='        println!("{}", record);'
assert s.count(key)==1
p.write_text(s.replace(key,key+'\n        if turn==5 {return;}'))
