//! The outlook of V2 Wide 48 Net and of Trial on the same boards of games that Net plays: outlook SEED.. , one line a lock: seed,lock,rows left,Net,Trial
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{decision::{Decision, Engine, Observation, Strategy}, Input, StackerExt};
use std::convert::TryInto;
fn main() {
    let make = |trial| { let mut e = Engine::new(Strategy::WideV2).unwrap(); e.sample(4, 1); e.learn(); e.set_funnel(trial); e.set_selective_v2(trial); e };
    let (mut net, mut trial) = (make(false), make(true));
    for seed in std::env::args().skip(1).map(|x| x.parse::<u64>().unwrap()) {
        let mut st = Stacker::new(Ruleset::jstris_180().into(), Config::jstris_100l(Some(seed)));
        let (mut remaining, mut locked) = (100, 0);
        while remaining > 0 && !st.is_top_out() {
            let mut rows = [0u16; 20];
            for ((i, j), _) in st.matrix() { rows[i as usize] |= 1 << j }
            let o = Observation { current: st.current_piece_type().unwrap(), next: st.next().try_into().unwrap(), hold: st.held(), garbage_rows: st.garbage_rows() as u16, remaining, locked, rows };
            if locked % 6 == 2 && remaining > 14 { trial.decide(&o, None).unwrap(); }
            let Ok(Decision::Play { mut inputs, .. }) = net.decide(&o, None) else { break };
            if locked % 6 == 2 && remaining > 14 { println!("{seed},{locked},{remaining},{},{}", net.outlook().unwrap_or(f64::NAN), trial.outlook().unwrap_or(f64::NAN)) }
            assert_eq!(inputs.pop(), Some(Input::HD));
            st.run(inputs);
            remaining -= st.hard_drop().1 as u16;
            locked += 1;
        }
    }
}
