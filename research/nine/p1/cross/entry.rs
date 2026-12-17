// Offline diagnostic only, one finite decision. No environment RNG or seed input.
#[path="support/formal.rs"]
mod formal;
use blockfish::{ai::{BeamConfig, FastAI, GameContext, nine::Nine},StackerExt};
use block_stacker::{Ruleset, Stacker};
use serde_json::{json,Value};
fn main(){
    let o: Value=serde_json::from_reader(std::io::stdin()).unwrap();
    let mut cells=Vec::new();
    for (y,r) in o["board_bottom_up"].as_array().unwrap().iter().enumerate(){
        for (x,c) in r.as_str().unwrap().chars().enumerate(){
            if c!='.' {cells.push(((y as u16,x as u16),c));}
        }
    }
    let q:Vec<char>=o["current_and_next_five"].as_str().unwrap().chars().collect();
    assert_eq!(q.len(),6);
    let st=Stacker::from_jstris_state(Ruleset::jstris_180().into(),&cells,&[],q[0],
        Some(serde_json::from_value(o["hold"].clone()).unwrap()),&q[1..]);
    let g=st.garbage_rows() as u16;
    assert_eq!(o["garbage"],g);
    let snap=st.snapshot().unwrap();
    assert_eq!(snap.queue.len(),6);
    let mut cfg=BeamConfig::default();
    let mut net:Nine=serde_json::from_slice(&std::fs::read("research/nine/nine.json").unwrap()).unwrap();
    net.extra_worlds=2;
    cfg.nine=Some(std::sync::Arc::new(net));
    formal::configure(&mut cfg);
    let mv=FastAI::new(cfg).search_with_ctx(&snap,GameContext{garbage_rows:Some(g),
        remaining_garbage:Some(g),next_bag_mask:Some(o["bag_mask"].as_u64().unwrap() as u8)}).unwrap();
    println!("{}",json!({"path":format!("{:?}",mv.inputs),"nodes":mv.nodes_evaluated}));
}
