//! Offline synthetic continuation labels. No game identifier enters the planner.
use blockfish::{ai::kite::tail::Teacher, decision::Observation};
use std::io::{self, BufRead};
fn main() {
    let encode = std::env::args().nth(1).as_deref() == Some("encode");
    let mut teacher = Teacher::new();
    for row in io::stdin().lock().lines() {
        if encode {
            let (cap, hand, mask, h): (u64, u8, u8, [u64; 6]) =
                serde_json::from_str(&row.unwrap()).unwrap();
            println!(
                "{}",
                serde_json::to_string(&teacher.encode(cap, hand, mask, &h)).unwrap()
            );
            continue;
        }
        let (id, n, observation): (u64, usize, Observation) =
            serde_json::from_str(&row.unwrap()).unwrap();
        teacher.run(id, n, observation);
    }
}
