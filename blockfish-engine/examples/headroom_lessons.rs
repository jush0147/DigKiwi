//! headroom_lessons NET SEED EVERY BOARDS WORLDS FUTURES EYE:BEAM:FAN:LOCKS:OTHER     Lessons about what V2 Wide overrates because it plans as if it
//! saw ahead. One line a board with at least two locks: lock number, Hold Current and Next, the unseen bag as a mask, hole columns from the lowest
//! garbage row up, then the locks, parted by semicolons: ordinary board, Hold, dig, V2 Wide's word, the mean of its plans, and for every future of
//! legal play its cost after 2, 4, .. more locks with colons between. All costs in thousandths of a row.
use blockfish::ai::exit::{limit::{lessons, Priced}, Net};
use std::{io::Write, sync::Arc};

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let n = |i: usize| a[i].parse::<u64>().unwrap();
    let v: Vec<usize> = a[6].split(':').map(|x| x.parse().unwrap()).collect();
    let net = Arc::new(Net::open(&a[0]));
    let mut play = Priced::new(v[0], v[1], v[2], v[3], v[4], 0.);
    let out = std::io::stdout();
    lessons(&net, n(1), n(2), n(3), (0.6, 5), n(4) as usize, n(5), &mut play, |t, q, bag, holes, locks| {
        let line: Vec<String> = locks.iter().map(|x| {
            let c: Vec<String> = x.cost.iter().map(|c| c.iter().map(|c| format!("{:.0}", 1000. * c)).collect::<Vec<_>>().join(":")).collect();
            format!("{},{},{},{:.0},{:.0},{}", x.cap, x.hand, x.dig as u8, 1000. * x.said, 1000. * x.apart, c.join(","))
        }).collect();
        let digits = |v: Vec<u32>| v.iter().map(|x| x.to_string()).collect::<String>();
        let mut out = out.lock();
        writeln!(out, "{t}\t{}\t{bag}\t{}\t{}", digits(q.iter().map(|&x| x as u32).collect()), digits(holes.iter().map(|h| h.trailing_zeros()).collect()), line.join(";")).unwrap();
        out.flush().unwrap()
    })
}
