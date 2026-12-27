use blockfish::ai::rollout::{bench_policy_ladder, FastPolicyConfig};

fn main() {
    let n_games: usize = std::env::args()
        .nth(1)
        .and_then(|s| s.parse().ok())
        .unwrap_or(32);

    let seeds: Vec<u64> = (0..n_games)
        .map(|i| 0x517cc1b727220a95u64.wrapping_mul(i as u64 + 1) ^ 0x9e3779b97f4a7c15)
        .collect();

    let configs = vec![
        FastPolicyConfig { name: "L4_w32_flux_only",  depth: 4, width: 32,  net_top: 0,  use_leaf: false, fill_holes: false, diag_10_holes: false },
        FastPolicyConfig { name: "L4_w32_leaf_h4",    depth: 4, width: 32,  net_top: 0,  use_leaf: true,  fill_holes: false, diag_10_holes: false },
        FastPolicyConfig { name: "L4_w32_net16_h4",   depth: 4, width: 32,  net_top: 16, use_leaf: true,  fill_holes: false, diag_10_holes: false },
        FastPolicyConfig { name: "L4_w32_net16_h10",  depth: 4, width: 32,  net_top: 16, use_leaf: true,  fill_holes: false, diag_10_holes: true  },
        FastPolicyConfig { name: "L6_w128_flux_h10",  depth: 6, width: 128, net_top: 0,  use_leaf: false, fill_holes: false, diag_10_holes: true  },
        FastPolicyConfig { name: "L6_w128_leaf_h10",  depth: 6, width: 128, net_top: 0,  use_leaf: true,  fill_holes: false, diag_10_holes: true  },
        FastPolicyConfig { name: "L6_w128_net32_h4",  depth: 6, width: 128, net_top: 32, use_leaf: true,  fill_holes: false, diag_10_holes: false },
        FastPolicyConfig { name: "L6_w128_net32_h10", depth: 6, width: 128, net_top: 32, use_leaf: true,  fill_holes: false, diag_10_holes: true  },
    ];

    println!("Diagnostic comparison ({} games, inf-100L)...", n_games);
    let results = bench_policy_ladder(&seeds, &configs, false);
    println!("{:<20} {:>6} {:>9} {:>12} {:>12}", "Policy", "Games", "Overflows", "Pieces/100L", "us/step");
    println!("{}", "-".repeat(64));
    for r in &results {
        println!(
            "{:<20} {:>6} {:>9} {:>12.2} {:>12.1}",
            r.name, r.games, r.overflows, r.mean_pieces_per_100l, r.mean_us_per_step
        );
    }
}
