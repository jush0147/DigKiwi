#![allow(dead_code, unused_imports)]
// Allow two rows only when fewer than three remain in the race.
include!(concat!(env!("OUT_DIR"), "/closure.rs"));
fn main() {
    let lib = library();
    let x = std::env::args().nth(2).unwrap().parse().unwrap();
    for line in io::stdin().lock().lines() {
        let (v, g, p): (Vec<u16>, usize, char) = serde_json::from_str(&line.unwrap()).unwrap();
        assert!((2..=9).contains(&g) && v.len() <= 10 && v.iter().all(|&r| r < FULL));
        let (_, l) = lib[&p].scalar(&cap(&v), g, x, false);
        let rows: Vec<_> = l
            .iter()
            .map(|(z, path)| (z.0, small(&z.1), path, false))
            .collect();
        println!("{}", serde_json::json!(rows));
    }
}
