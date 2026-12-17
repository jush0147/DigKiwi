# v0.2 integration check

Freeze the policy code, models and protocol in Git before generating the draw.
Draw ten independent 64-bit seeds with the OS CSPRNG, retaining order and any
duplicates. Use every draw for every strategy. No prefix selection, replacement,
best-seed search or early exit on a hit. Keep known replays separate.

Run one fresh process per game with the same release binary (Linux x86-64,
Rust 1.100.1, target-cpu=native, up to four workers). Use the Neon 100L
simulator with first-bag rejection, independent streams, Jstris 180 kicks,
five previews and Hold. BC-4 uses H8/B28 with the original spatial network,
exact MLP pruning and the per-decision landing cache. Flux, Kite and Tilt
use their frozen policies. Disable Bound and play until finish, top-out,
no move or 300 locks. Keep failures. A process error requires investigating
and rerunning the same seed, never drawing a replacement.

Report paired cleared rows at lock 161 (last value for earlier terminations),
finishes at or below 161, full completion counts, finish lengths, and
per-decision latency. Replay the first 161 decisions under the existing
4 PPS model with Bound off/on, two consecutive groups of five starts and
180 s each. Charge 3 s per start and max(250 ms, measured decision time
+ 40 ms + 5 ms per input). The clock measures the policy call, excluding
I/O, setup and simulator transitions. Concurrent jobs can inflate it.
Validate the first 161 locks against the independent replay model.

This is a small release regression, inadequate to estimate rare-event rates
or to justify changing the default. No strategy tuning follows this draw.
