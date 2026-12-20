// Test c21080b in a scratch build. Both "private" suffixes are invented.
// No game seed, real future piece or real unrevealed row enters this process.
use blockfish::{
    ai::{kite::fp::{FpConfig, FpPilot}, FastAI, BeamConfig, GameContext, LandingCache},
    decision::Observation,
};
use std::io::{self, BufRead};

fn main() {
    for line in io::stdin().lock().lines() {
        let o: Observation = serde_json::from_str(&line.unwrap()).unwrap();
        let s=o.snapshot().unwrap();
        let mask=o.bag_mask().unwrap();
        let ctx=GameContext {garbage_rows:Some(o.garbage_rows), remaining_garbage:Some(o.remaining), next_bag_mask:Some(mask)};
        let mut pieces=vec![];
        let mut left=mask;
        for _ in 0..30 {
            if left==0 { left=127 }
            pieces.push(left.trailing_zeros() as u8);
            left &= left-1;
        }
        let last=(1023 ^ o.rows[0]).trailing_zeros() as usize;
        let mut out=vec![];
        for step in [1usize, 7, 0] {
            let holes:Vec<u64>=(1..=40).map(|i| if step==0 {0} else {1<<((last+i*step)%10)}).collect();
            let mut ai=FastAI::new(BeamConfig {jstris_official_rules:true,..Default::default()});
            ai.set_landing_cache(LandingCache::On);
            let mut cfg=FpConfig::default();
            cfg.horizon=16;
            let mut pilot=FpPilot::new(cfg);
            let (_,keys,cost,nodes)=pilot.decide_oracle(&mut ai,&s,ctx,&pieces,&holes,2).unwrap();
            out.push(serde_json::json!([keys,cost,nodes]));
        }
        println!("{}",serde_json::to_string(&out).unwrap());
    }
}
