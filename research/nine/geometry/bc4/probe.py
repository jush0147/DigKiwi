"""Only for replay cross-checks. Expose the original panel, without resampling."""
import runpy,sys
from pathlib import Path
root=Path(sys.argv[1])/'blockfish-engine'
sys.argv[2]='cache'
runpy.run_path(str(Path(__file__).resolve().parent.parent/'full/prepare.py'))
p=root/'examples/zero_local.rs'
s=p.read_text()
def replace(a,b):
    global s
    assert s.count(a)==1,a
    s=s.replace(a,b)
replace('        let mut inputs = Vec::new();','''        assert!(probe && arm=="A" && !reactive && batch.is_none());
        let audit = env::var("GEO_MODE").unwrap();
        let sampled=matches!(turn,0|60|120) ||
            (terminal && turn==reference.iter().position(|r| r["terminal"]==true).unwrap());
        let mut inputs = Vec::new();''')
replace('blockfish::ai::fast::geo_begin();','''if audit!="off" { blockfish::ai::fast::geo_begin(); }
            blockfish::ai::numeric_probe::start_batch(0);''')
replace('record["geo"]=blockfish::ai::fast::geo_finish();','''if audit!="off" { record["geo"]=blockfish::ai::fast::geo_finish(); }
            record["draw"]=blockfish::ai::numeric_probe::end_batch();
            record["top"]=json!(ai.last_top_candidates());''')
p.write_text(s)
