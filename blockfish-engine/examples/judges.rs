//! judges PLAYER_NET width STRETCHES SPAN TRIES SEED JUDGE...
//! A judge is NET:width:chance, where NET is a file or flux. Prints rows dug and each reading per stretch.
use blockfish::ai::exit::{luck, Net};

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let n = |i: usize| a[i].parse::<usize>().unwrap();
    let open = |name: &str| {
        let net = Net::new(false);
        if name != "flux" {
            net.load(name)
        }
        net
    };
    let player = open(&a[0]);
    let nets: Vec<_> = a[6..]
        .iter()
        .map(|x| {
            let v: Vec<_> = x.split(':').collect();
            (open(v[0]), v[1].parse().unwrap(), v[2].parse().unwrap())
        })
        .collect();
    let judges: Vec<_> = nets.iter().map(|x| (&x.0, x.1, x.2)).collect();
    for (dug, r) in luck((&player, n(1)), &judges, n(5) as u64, n(2), n(3), n(4)) {
        let v: Vec<_> = r.iter().map(|x| format!("{:.4},{:.4},{:.4}", x.drift, x.pieces, x.garbage)).collect();
        println!("{},{}", dug, v.join(","));
    }
}
