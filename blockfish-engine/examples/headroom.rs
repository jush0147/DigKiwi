//! headroom NET SEED EVERY BOARDS FUTURES LOCKS     What V2 Wide 48 Net loses by its next lock alone, on its own boards (endless garbage).
//! One line a board: seed, lock number, seconds, how many first locks were tried, then for each one V2 Wide's word (rows behind its best) and
//! its cost in thousandths of a row in every future, twelve of them only for a hopeless lock. Locks are parted by semicolons; the first is V2 Wide's own.
use blockfish::ai::exit::{limit::{headroom, Trial2}, Net};
use std::{sync::Arc, time::Instant};

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let n: Vec<usize> = a[1..].iter().map(|x| x.parse().unwrap()).collect();
    let x = Trial2 { worlds: 4, lean: 1, value: (64, 32), most: n[3], locks: n[4], fan: 6, gap: 1., trust: 0., sure: 2.5 };
    let mut t0 = Instant::now();
    headroom(&Arc::new(Net::open(&a[0])), &x, n[0] as u64, n[1] as u64, n[2] as u64, |t, r| {
        let v: Vec<String> = r.iter().map(|(s, c)| format!("{s:.3}{}", c.iter().map(|c| format!(",{:.0}", 1000. * c)).collect::<String>())).collect();
        println!("{},{t},{:.0},{};{}", n[0], t0.elapsed().as_secs_f64(), r.len(), v.join(";"));
        t0 = Instant::now()
    })
}
