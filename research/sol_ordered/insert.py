"""Instrument an archival copy only. Time original and ordered calls on identical inputs."""
from pathlib import Path
import sys

path=Path(sys.argv[1])/'blockfish-engine/src/ai/beam.rs'
s=path.read_text()
pos=s.index('                for (ai, &(ci, _)) in fine_roots.iter().enumerate() {',s.index('let width_fine = cfg.root_pimc_width.max(4);'))
start=s.index('                        let (w_sc, evals) = self.root_pimc_eval_world(',pos)
end=s.index('                        nodes_evaluated += evals;',start)
call=s[start:end]
assert call.count('cfg,')==1 and 'width_fine,' in call
s=s[:pos]+'''
                use super::spatial_val::Ordered;
                use super::search_profile::cpu_ns;
                let phase:usize = std::env::var("SOL_TIMING_PHASE").unwrap().parse().unwrap();
                let mut fast=cfg.clone();
                let mut sm=(**fast.spatial_model.as_ref().unwrap()).clone();
                assert_eq!(sm.ordered,Ordered::Off);
                sm.ordered=Ordered::Linear;
                fast.spatial_model=Some(std::sync::Arc::new(sm));
'''+s[pos:start]+'''
                        let first=(phase+ai+w)%2;
                        let mut ids=[(0i64,0usize);2];
                        let mut elapsed=[0u64;2];
                        for idx in [first,1-first] {
                            let cfg=if idx==0 {cfg} else {&fast};
                            let start=cpu_ns();
'''+call+'''
                            elapsed[idx]=cpu_ns()-start;
                            ids[idx]=(w_sc,evals);
                        }
                        assert_eq!(ids[0],ids[1]);
                        let (w_sc,evals)=ids[0];
                        eprintln!("cell {} {} {} {} {} {} {}",ai,w,first,w_sc,evals,elapsed[0],elapsed[1]);
'''+s[end:]
path.write_text(s)
