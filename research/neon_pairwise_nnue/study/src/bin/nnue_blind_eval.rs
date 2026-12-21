//! Pre-registered blind 128-seed x 5-mode (= 640 full 100L games) evaluation binary.
//! Reads `research/neon_pairwise_nnue/draw.json`, loads frozen `models/*.bin`,
//! and writes `research/neon_pairwise_nnue/results/blind_128g.csv`.

use neon_pairwise_nnue::{play_100l, EvalMode, Geom, ResidualNnue, SearchMode};
use serde::Deserialize;
use std::fs::{self, File};
use std::io::{BufWriter, Write};
use std::sync::{Arc, Mutex};
use std::thread;
use std::time::Instant;

#[derive(Deserialize)]
struct DrawFile {
    seeds: Vec<u64>,
}

fn main() {
    let t0 = Instant::now();
    let base = "research/neon_pairwise_nnue";
    let draw_txt = fs::read_to_string(format!("{base}/draw.json")).unwrap();
    let draw: DrawFile = serde_json::from_str(&draw_txt).unwrap();
    let n_seeds = draw.seeds.len();
    assert_eq!(n_seeds, 128, "expected 128 blind seeds, got {n_seeds}");

    let geom = Arc::new(Geom::new());
    let m_single = Arc::new(ResidualNnue::load(&format!("{base}/models/nnue_single.bin")).unwrap());
    let m_pair = Arc::new(ResidualNnue::load(&format!("{base}/models/nnue_pair.bin")).unwrap());

    let mode_names = [
        "bag_flux",
        "bag_nnue_single",
        "bag_nnue_pair",
        "pimc_flux",
        "pimc_nnue_pair",
    ];
    let total_games = n_seeds * mode_names.len();
    let jobs: Vec<(usize, u64, usize)> = (0..n_seeds)
        .flat_map(|si| {
            let seed = draw.seeds[si];
            (0..mode_names.len()).map(move |mi| (si, seed, mi))
        })
        .collect();
    let jobs = Arc::new(jobs);
    let next_job = Arc::new(Mutex::new(0usize));
    let done_cnt = Arc::new(Mutex::new(0usize));
    let rows: Arc<Mutex<Vec<(usize, usize, String)>>> = Arc::new(Mutex::new(Vec::with_capacity(total_games)));

    eprintln!("[blind] starting {total_games} games ({n_seeds} seeds x 5 modes) on 4 threads...");
    thread::scope(|scope| {
        for _ in 0..4 {
            let geom = Arc::clone(&geom);
            let m_single = Arc::clone(&m_single);
            let m_pair = Arc::clone(&m_pair);
            let jobs = Arc::clone(&jobs);
            let next_job = Arc::clone(&next_job);
            let done_cnt = Arc::clone(&done_cnt);
            let rows = Arc::clone(&rows);
            scope.spawn(move || loop {
                let ji = {
                    let mut p = next_job.lock().unwrap();
                    if *p >= jobs.len() {
                        break;
                    }
                    let c = *p;
                    *p += 1;
                    c
                };
                let (si, seed, mi) = jobs[ji];
                let (eval, sm) = match mi {
                    0 => (EvalMode::Flux, SearchMode::ExactBag),
                    1 => (EvalMode::Nnue(&m_single), SearchMode::ExactBag),
                    2 => (EvalMode::Nnue(&m_pair), SearchMode::ExactBag),
                    3 => (EvalMode::Flux, SearchMode::PimcH10),
                    4 => (EvalMode::Nnue(&m_pair), SearchMode::PimcH10),
                    _ => unreachable!(),
                };
                let out = play_100l(&geom, seed, eval, sm);
                let line = format!(
                    "{si},{seed},{},{},{},{},{},{},{},{},{},{},{}",
                    mode_names[mi],
                    out.pieces,
                    out.finished as u8,
                    out.top_out as u8,
                    out.o_locks,
                    out.non_o_z,
                    out.max_cap_h,
                    out.cpu_ms,
                    out.p50_us,
                    out.p95_us,
                    out.p99_us
                );
                rows.lock().unwrap().push((si, mi, line));
                let d = {
                    let mut c = done_cnt.lock().unwrap();
                    *c += 1;
                    *c
                };
                if d % 64 == 0 || d == total_games {
                    eprintln!(
                        "[blind] {d}/{total_games} games done ({:.1}s elapsed)",
                        t0.elapsed().as_secs_f64()
                    );
                }
            });
        }
    });

    let mut all = Arc::try_unwrap(rows).unwrap().into_inner().unwrap();
    all.sort_by_key(|x| (x.0, x.1));
    let csv_path = format!("{base}/results/blind_128g.csv");
    fs::create_dir_all(format!("{base}/results")).unwrap();
    let mut w = BufWriter::new(File::create(&csv_path).unwrap());
    writeln!(w, "seed_idx,seed,mode,pieces,finished,top_out,o_locks,non_o_z,max_cap_h,cpu_ms,p50_us,p95_us,p99_us").unwrap();
    for (_, _, line) in all {
        writeln!(w, "{line}").unwrap();
    }
    w.flush().unwrap();
    eprintln!("[blind] saved {csv_path} in {:.1}s", t0.elapsed().as_secs_f64());
}
