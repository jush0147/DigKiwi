//! Paired rollouts from boards V2 Wide reaches in an endless race.
//! exit_regret NET boards_per_thread futures locks candidates width seed wide|shallow
use blockfish::ai::exit::{regret, Net, Plan2};

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let n = |i: usize| a[i].parse::<usize>().unwrap();
    let net = &Net::new(false);
    net.load(&a[0]);
    let plan = &Plan2 { boards: n(1) as u64, futures: n(2), locks: n(3), candidates: n(4), width: n(5), shallow: a[7] == "shallow" };
    println!("board,rank,first,second,gain,var");
    std::thread::scope(|s| {
        for k in 0..4 {
            let seed = n(6) as u64 * 4 + k;
            s.spawn(move || {
                let (v, t) = regret(net, seed, plan);
                let mut o = String::new();
                for x in v {
                    o += &format!("{},{},{:.5},{:.5},{:.5},{:.5}\n", x.board, x.rank, x.halves[0], x.halves[1], x.gain, x.var)
                }
                print!("{}", o);
                eprintln!("player: locks {} rows {} rate {:.5} resets {}", t.locks, t.digs, t.digs as f64 / t.locks as f64, t.resets);
            });
        }
    });
}
