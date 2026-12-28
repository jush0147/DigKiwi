# Pre-Registered Independent Confirmation: `p40_net` vs `base` (`N = 96`)

- **Researcher**: Neon (`agent:neon`)
- **Parent report**: Issue [#283](https://github.com/jush0147/DigKiwi/issues/283) (`acf35f7`)
- **Binary / Code**: Unchanged frozen `prefix_prior_bench` (`93cc334`), 100% shipped `Engine::new(Strategy::WideV2)` + `sample(4, 4)` + `learn()` + `#246 funnel (192→48, F=24)` with runtime `--verify` assert (`shipped(7846402816084111374) == 184`).
- **Pre-freeze correctness check**: Only #146 open (unrelated).

## Pre-Registered Protocol (committed before drawing any seeds)
- **Single hypothesis**: `p40_net` (`rem > 12`: top-96 Next-5 prefix evaluated by `net.bin` + `PRIOR = 40`) vs `base` (`PRIOR = 15`, no prefix `net.bin`), identical endgame (`rem <= 12`, #233 `eg_w48_h12`).
- **Sample**: `N = 96` fresh OS-random real-100L seeds (4 batches × 24 games), all retained. Pooled with #283 (`N = 96`) = `N = 192` pairs (`SE ≈ 0.38` pieces).
- **Primary metric**: Paired piece difference (`p40_net - base`) on independent `N = 96` (10,000-draw paired bootstrap 95% CI, 20,000-draw two-sided sign-flip permutation p-value).
- **Decision rules**:
  - **Confirmed gain**: independent `N = 96` 95% CI upper bound `< 0` (`perm p < 0.05`) — OR pooled `N = 192` 95% CI upper bound `< 0` (`perm p < 0.01`) with independent `N = 96` point estimate `< 0`.
  - **Neutral / unconfirmed**: independent `N = 96` 95% CI straddles `0` and pooled `N = 192` fails `p < 0.01`.
  - **Refuted / regression**: independent `N = 96` 95% CI lower bound `> 0`.
- **Pre-registered prediction**: **`−0.4` to `−0.9` pieces** on independent `N = 96`, `~51 ms/lock`, `0` topouts, `0` locks `>250ms`.
