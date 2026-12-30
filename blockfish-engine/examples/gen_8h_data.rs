//! Generate 8-hole self-play training records (`Rec8H`, 24 bytes/board) for ColNet / DEN8.
//! Usage: gen_8h_data <out.bin> <locks_per_thread> <threads> <width> <seed>
use blockfish::ai::gen8h::{generate_8h_selfplay, Rec8H};
use std::{env, fs, time::Instant};

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 6 {
        eprintln!("Usage: {} <out.bin> <locks_per_thread> <threads> <width> <seed>", args[0]);
        std::process::exit(1);
    }
    let out_path = &args[1];
    let locks_per_thread: usize = args[2].parse().expect("locks_per_thread");
    let threads: usize = args[3].parse().expect("threads");
    let width: usize = args[4].parse().expect("width");
    let seed: u64 = args[5].parse().expect("seed");
    let horizon: usize = args.get(6).and_then(|s| s.parse().ok()).unwrap_or(6);

    assert_eq!(std::mem::size_of::<Rec8H>(), 24);
    let t0 = Instant::now();
    let sum = generate_8h_selfplay(seed, threads, locks_per_thread, width, horizon);
    let secs = t0.elapsed().as_secs_f64();
    let n = sum.recs.len();
    let pace = sum.total_digs as f64 / (locks_per_thread * threads) as f64;
    let pcs100 = 100.0 / pace;

    let bytes = unsafe {
        std::slice::from_raw_parts(
            sum.recs.as_ptr() as *const u8,
            n * std::mem::size_of::<Rec8H>(),
        )
    };
    fs::write(out_path, bytes).expect("write out.bin");
    println!(
        "gen_8h_data: {} boards ({:.2} MB) in {:.2}s ({:.0} boards/s) | pace={:.5} ({:.2} pcs/100L), resets={}",
        n,
        bytes.len() as f64 / (1024.0 * 1024.0),
        secs,
        n as f64 / secs,
        pace,
        pcs100,
        sum.total_resets
    );
}
