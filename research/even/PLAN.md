# Plan (Opus): the same number of imagined futures, spread evenly

2026-12-30T23:45Z, before any whole game was compared.

Found on short games (research/ties/strict, branch research/opus/strict-front): a player that averages the fewest locks over drawn futures needs four times fewer futures when they are spread evenly over all orders of the unseen pieces instead of drawn one by one (16 evenly spread are as good as 64 drawn, 1000 games of six holes).

V2 Wide Net draws 48 futures a lock and already deals the first unseen piece evenly. `EVEN_FUTURES=1` also spreads the pieces after it and the first two hidden holes. Nothing else changes: same number of futures, same time.

Test: 16,800 fresh seeds (sha256 of "even futures 1 i"), both ways on each, offline, `--strategy wide_v2`, one thread. All games kept.
Prediction: 0.1 locks fewer over 100 holes (four times the futures give 0.63, #107, and the first piece is even already). Two-sided 95% interval by pairs. Better only if the interval is below zero; otherwise reported as no gain found.
