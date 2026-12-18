# v0.3.0 offline CPU study — pre-draw protocol

Base [0bc5b2fd](https://github.com/jush0147/DigKiwi/commit/0bc5b2fd). Keep production defaults, models, client, old experiments and simulator unchanged. Enable only the research Cargo feature `slack-study` and `block-stacker`. Use the unmodified digkiwi-play with reject opening and no early stop, one process per seed and arm. No account, browser, live service or input driver.

## Freeze and draw

The first 40 corrected Neon seeds, v0.3.0 Windows fixtures and Flux 159 are for development only. [Development table](calibration/development.csv). The first Swift wiring trial called Flux and was discarded and fixed before the pilot table. Deep stalled, and pricing every key in root selection cost progress. Advance stock Flux and Kite as controls, fixed Wide, adaptive Sail, contact-aware Dart and the necessary-condition filter Shield. Compare all to Kite, even if none wins. No tuning after the freeze.

Commit the code and protocol before requesting 180 random 64-bit words from the OS with [collect.py](collect.py). Reuse the entire ordered draw in all six arms. No searches for nice openings, replacement, exclusions or sequential stopping. Save every trajectory to lock 161 or terminal, even if deployment would already have stopped. Archive binary digest, freeze revision, draw, decisions, clocks, postprocessing and per-start results. Replay original and modified paths with the pinned independent simulator. Report mismatches and treat invalid runs as failures.

## Endpoints

- Primary outcome per fixed policy is the fraction of **90 consecutive nonoverlapping pairs** with at least one legal 100L finish by 161 within 180 seconds and two starts. Use Gate and Glide with the default [clock model](clock_model.py). Also report unconditional single-game hits. Use exact one-sided 95% limits for zero. Do not pool arms or convert proxies to hit probabilities.
- Secondary outcomes include unconditional lines at 161 (retain last progress on failure), paired differences vs Kite with paired 95% bootstrap intervals, counts at 90 and 95, input counts, exposed long routes, latency percentiles and overflow. Check first Shield divergences with the separate Python implementation. Compare actually completed 90+ line trajectories under the session clock **without** target-specific stopping, separately from the 100L endpoint.
- Examine play-to-cap, original Bound, Gate and voluntary Reserve, the latter abandoning some live positions. Report lost opportunities and selection bias. Include raw paths, 2 PPS, a 30 s setup, a slower CPU, alternative ground margins, and 300 s / 3 starts. Estimate how often a second start with a hypothetical successful duration of 90, 95 or 100 seconds would fit given the previous stop. Do not assume the duration distribution of winners is known.
- Any additional analysis is exploratory. No change in the default strategy or live deployment from a better average, an estimated time saving or a zero-hit study.

## Time and information

The clock runs from setup. Charge 10 seconds per start including the first (5.83 s observed start-to-spawn plus assumed manual overhead). Apply the v0.3.0 confirmed-spawn PPS interval, overlapping computation with it, then charge oversleep, visual read and each input through HD. Use measured mean Windows components and 2.25 times Linux elapsed compute (aggregate field Flux ratio, including compounded scheduling uncertainty), plus a 15 ms allowance for prefix proof work. Conservative abort at 350 ms from first verified contact, estimated by 3 ms dispatch plus 60.1 ms per subsequent non-HD input. Any controller abort ends the time window. Use a static board for physics. Real capture, gravity and guard reliability remain uncertain.

Policy inputs are exactly the public observation, including Current, optional Hold and Next-5, and deterministic deductions. [Gate](gate.py) also remembers whether all spawns have had at most seven cap rows. No decision sees simulator RNG, actual future holes, hidden cells or later frames. [Glide](glide.mjs) is a separate CPU path pass. Session logic sees elapsed time, counters and remaining starts. All variants are offline.
