//! headroom_check NET WORLDS SEED EVERY BOARDS FUTURES LOCKS     `headroom` for a weaker player, V2 Wide of 12 x WORLDS futures without a net,
//! where the room is known to be there. The lines are those of `headroom`, then a bar, the place of the lock that V2 Wide 48 Net takes, and its cost
//! in every future (nothing if both take the same lock).
use blockfish::ai::exit::{limit::{headroom_check, Trial2}, Net};
use std::{sync::Arc, time::Instant};

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let n: Vec<usize> = a[1..].iter().map(|x| x.parse().unwrap()).collect();
    let x = Trial2 { worlds: 4, lean: 1, value: (64, 32), most: n[4], locks: n[5], fan: 6, gap: 1., trust: 0., sure: 2.5 };
    let mut t0 = Instant::now();
    headroom_check(&Arc::new(Net::open(&a[0])), &x, n[0], n[1] as u64, n[2] as u64, n[3] as u64, |t, r, at, best| {
        let milli = |c: &[f64]| c.iter().map(|c| format!(",{:.0}", 1000. * c)).collect::<String>();
        let v: Vec<String> = r.iter().map(|(s, c)| format!("{s:.3}{}", milli(c))).collect();
        println!("{},{t},{:.0},{};{}|{at}{}", n[1], t0.elapsed().as_secs_f64(), r.len(), v.join(";"), milli(&best));
        t0 = Instant::now()
    })
}
