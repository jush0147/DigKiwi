//! Prices the locks that rollouts would change, on boards of V2 Wide or of the rollout player.
//! price NET wide|own BOARDS FUTURES LOCKS CANDIDATES WIDTH NARROW_CHECKS WIDE_CHECKS < seeds
//! One line per changed lock, then a line "seed,end,boards,locks,rows,resets".
use blockfish::ai::exit::{price, Net, Plan2};
use std::io::BufRead;

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let n = |i: usize| a[i].parse::<usize>().unwrap();
    let net = Net::new(false);
    net.load(&a[0]);
    let own = match &a[1][..] {
        "wide" => false,
        "own" => true,
        _ => panic!("wide or own"),
    };
    let plan = Plan2 { boards: n(2) as u64, futures: n(3), locks: n(4), candidates: n(5), width: n(6), shallow: false };
    for line in std::io::stdin().lock().lines() {
        let seed: u64 = line.unwrap().trim().parse().unwrap();
        let (v, t) = price(&net, seed, &plan, own, [n(7), n(8)]);
        for x in v {
            let f = |v: [f64; 3]| v.map(|x| format!("{:.5}", x)).join(",");
            println!("{},{},{},{:.5},{},{}", seed, x.board & 0xffffffff, x.rank, x.hoped, f(x.narrow), f(x.wide));
        }
        println!("{},end,{},{},{},{}", seed, plan.boards, t.locks, t.digs, t.resets);
    }
}
