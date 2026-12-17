use blockfish::ai::BeamConfig;

pub fn configure(cfg: &mut BeamConfig) {
    cfg.rollout_top_k = 0;
    cfg.beam_width = 80;
    cfg.max_per_root = 16;
    cfg.bag_det_extend = true;
    cfg.simulate_cheese_spawn = true;
    cfg.jstris_official_rules = true;
    cfg.root_pimc_prescreen_worlds = 0;
    cfg.root_pimc_roots = 32;
    cfg.root_pimc_fine_roots = 10;
    cfg.root_pimc_worlds = 16;
    cfg.root_pimc_horizon = 10;
    cfg.root_pimc_width = 36;
    cfg.root_pimc_margin = 500;
    cfg.root_pimc_weight_pct = 100;
    cfg.root_pimc_cvar_pct = 25;
    cfg.exact_mlp_bound = true;
    cfg.no_hallucinated_goal = true;
    cfg.endgame_solver = true;
}
