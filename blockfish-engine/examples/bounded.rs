//! Offline, single-start evaluation. Always continue to 161 locks for
//! diagnostics, even when a live session would already have stopped.
//! In "step" mode expose only the public stopping decision before each move.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::{fast::idx_to_color, zero_profile::cpu_us, BagTracker, GameContext},
    Input, StackerExt,
};
use serde_json::json;
use std::{
    io::{self, Write},
    time::Instant,
};
#[path = "support/contest.rs"]
mod contest;

// At most one dig per lock. An O cannot fill a single garbage hole.
// Allow the player to discard one source piece using Hold.
fn supply(locks: usize, held: Option<char>, queue: &[char], mask: u8) -> usize {
    let known: Vec<_> = held
        .into_iter()
        .chain(queue.iter().copied())
        .take(locks + 1)
        .collect();
    let unknown = locks + 1 - known.len();
    let residual = mask.count_ones() as usize;
    let later = unknown.saturating_sub(residual);
    locks.min(
        known.iter().filter(|&&c| c != 'O').count()
            + unknown.min(residual - usize::from(mask & 2 != 0))
            + later / 7 * 6
            + (later % 7).min(6),
    )
}
fn main() {
    let args: Vec<_> = std::env::args().skip(1).collect();
    assert!(
        args.len() == 2 || args.len() == 3 && args[2] == "step",
        "SEED flux|kite|tilt [step]"
    );
    let step = args.len() == 3;
    let mut player = contest::Player::new(&args[1]);
    let mut st = Stacker::new(
        Ruleset::jstris_180().into(),
        Config::jstris_100l(Some(args[0].parse().unwrap())),
    );
    let mut tracker = BagTracker::new();
    let mut p = 0usize;
    let mut d = 0usize;
    let mut draws = 6;
    let status = loop {
        if st.is_top_out() {
            break "topout";
        }
        if d == 100 {
            break "finish";
        }
        if p == 161 {
            break "limit";
        }
        let s = st.snapshot().unwrap();
        assert_eq!(s.queue.len(), 6);
        let mask = tracker.observe(s.hold, &s.queue);
        assert_eq!(mask.count_ones() as usize, 7 - draws % 7);
        let g = st.garbage_rows();
        let q: Vec<_> = s.queue.iter().map(|c| c.as_char()).collect();
        let upper = supply(161 - p, st.held(), &q, mask);
        if step {
            println!("{}", json!({"turn":p,"cleared":d,"upper":upper}));
            io::stdout().flush().unwrap();
            let mut token = String::new();
            io::stdin().read_line(&mut token).unwrap();
            if token.trim() != "go" {
                return;
            }
        }
        let mut rows = [0u16; 20];
        for ((i, j), _) in st.matrix() {
            rows[i as usize] |= 1 << j;
        }
        let mut rec = json!({"turn":p,"cur":q[0],"hold":st.held(),"q":&q[1..],"draws":draws,"mask":mask,"remaining":100-d,"g":g,"rows":rows,"non_o_upper":upper,"deadline":st.deadline(),"spawned":st.garbage_spawned()});
        let start = Instant::now();
        let cpu = cpu_us();
        let ctx = GameContext {
            garbage_rows: Some(g as u16),
            remaining_garbage: Some((100 - d) as u16),
            next_bag_mask: Some(mask),
        };
        let Some((m, mut keys, rating, nodes)) = player.decide(&s, ctx, p) else {
            break "unknown";
        };
        assert_eq!(keys.pop(), Some(Input::HD));
        assert_eq!(keys.first() == Some(&Input::Hold), m.did_hold);
        assert_eq!(
            keys.iter().filter(|&&k| k == Input::Hold).count(),
            m.did_hold as usize
        );
        draws += 1 + usize::from(m.did_hold && s.hold.is_none());
        st.run(keys.iter().copied());
        let dug = st.hard_drop().1;
        let process = cpu_us() - cpu;
        let elapsed = start.elapsed().as_micros() as u64;
        assert!(dug <= 1);
        rec["selected"] = json!([
            idx_to_color(m.color_idx as usize).as_char(),
            m.norm_i,
            m.norm_j,
            m.tf.2 as u8,
            m.did_hold,
            rating
        ]);
        rec["path"] = json!(format!("{:?}", keys));
        rec["nodes"] = json!(nodes);
        rec["cpu_us"] = json!(process);
        rec["wall_us"] = json!(elapsed);
        rec["inputs"] = json!(keys.len() + 1);
        println!("{}", rec);
        p += 1;
        d += dug;
    };
    println!(
        "{}",
        json!({"seed":args[0],"arm":args[1],"status":status,"pieces":p,"cleared":d})
    );
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn visible_source_bound() {
        let q = ['I', 'O', 'J', 'L', 'O', 'T'];
        assert_eq!(supply(2, Some('O'), &q, 127), 1);
        assert_eq!(supply(2, None, &q, 127), 2);
        assert_eq!(supply(7, Some('T'), &q, 2), 5);
        assert_eq!(supply(7, None, &q, 2), 5);
    }
    #[test]
    fn reverse_order_keeps_identical_decisions() {
        for arm in ["kite", "tilt"] {
            let mut player = contest::Player::new(arm);
            let mut st = Stacker::new(
                Ruleset::jstris_180().into(),
                Config::jstris_100l(Some(8177)),
            );
            let mut bag = BagTracker::new();
            let mut d = 0;
            let mut history = vec![];
            for p in 0..14 {
                let s = st.snapshot().unwrap();
                let ctx = GameContext {
                    garbage_rows: Some(st.garbage_rows() as u16),
                    remaining_garbage: Some(100 - d),
                    next_bag_mask: Some(bag.observe(s.hold, &s.queue)),
                };
                let (_, mut keys, rating, nodes) = player.decide(&s, ctx, p).unwrap();
                history.push((s, ctx, p, keys.clone(), rating, nodes));
                assert_eq!(keys.pop(), Some(Input::HD));
                st.run(keys);
                d += st.hard_drop().1 as u16;
            }
            for (s, ctx, p, keys, rating, nodes) in history.into_iter().rev() {
                for engine in [&mut player, &mut contest::Player::new(arm)] {
                    let (_, got, value, visited) = engine.decide(&s, ctx, p).unwrap();
                    assert_eq!((&got, value, visited), (&keys, rating, nodes));
                }
            }
        }
    }
}
