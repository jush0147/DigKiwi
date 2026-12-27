use blockfish::ai::v2lite::{bench_v2lite_ladder, V2LiteConfig};

fn main() {
    let n_games: usize = std::env::args()
        .nth(1)
        .and_then(|s| s.parse().ok())
        .unwrap_or(32);

    let seeds: Vec<u64> = (0..n_games)
        .map(|i| 0x517cc1b727220a95u64.wrapping_mul(i as u64 + 1) ^ 0x9e3779b97f4a7c15)
        .collect();

    let configs = vec![
        V2LiteConfig { name: "V2L_w4_b32_h7_f12",  prefix_w: 96,  worlds: 4,  width: 32,  horizon: 7,  final_n: 12 },
        V2LiteConfig { name: "V2L_w4_b48_h8_f16",  prefix_w: 128, worlds: 4,  width: 48,  horizon: 8,  final_n: 16 },
        V2LiteConfig { name: "V2L_w6_b48_h8_f16",  prefix_w: 128, worlds: 6,  width: 48,  horizon: 8,  final_n: 16 },
        V2LiteConfig { name: "V2L_w6_b64_h8_f16",  prefix_w: 192, worlds: 6,  width: 64,  horizon: 8,  final_n: 16 },
        V2LiteConfig { name: "V2L_w8_b64_h8_f16",  prefix_w: 192, worlds: 8,  width: 64,  horizon: 8,  final_n: 16 },
        V2LiteConfig { name: "V2L_w8_b64_h9_f16",  prefix_w: 192, worlds: 8,  width: 64,  horizon: 9,  final_n: 16 },
        V2LiteConfig { name: "V2L_w8_b96_h9_f24",  prefix_w: 256, worlds: 8,  width: 96,  horizon: 9,  final_n: 24 },
        V2LiteConfig { name: "V2L_w12_b96_h9_f24", prefix_w: 256, worlds: 12, width: 96,  horizon: 9,  final_n: 24 },
        V2LiteConfig { name: "V2L_w12_b128_h10",   prefix_w: 384, worlds: 12, width: 128, horizon: 10, final_n: 32 },
    ];

    println!("Running V2-Lite Pareto Ladder ({} games, inf-100L, strict Next-5 + 4-hole)...", n_games);
    let results = bench_v2lite_ladder(&seeds, &configs);
    println!("{:<20} {:>6} {:>9} {:>12} {:>14}", "Config", "Games", "Overflows", "Pieces/100L", "ms/step(1core)");
    println!("{}", "-".repeat(66));
    for r in &results {
        println!(
            "{:<20} {:>6} {:>9} {:>12.2} {:>14.2}",
            r.name, r.games, r.overflows, r.mean_pieces_per_100l, r.ms_per_step_1core
        );
    }
}
