# Does search breadth change the upper tail?

Commit the engines, learned models, assignments and this protocol before the fresh draw. No change to production, the v0.3.0 simulator, runner, previous studies or their weights. Offline CPU only. The policy sees the public observation and its own hypothetical branches. No live service or account.

## Data separation

- Train leaf corrections on corrected Neon Kite trajectories 0–239. Evaluate the continuation teacher on 240–299 separately. The old CPU study and its first 40 openings are exploratory. Its 17 vs 13 vs 9 observation motivated the test. Never add those seeds to the new denominator.
- [draw.py](draw.py) saves all 480 fresh random 64-bit words from the OS in order before running. No outcome-dependent expansion, exclusions, reordering by score, prefix selection or seed replacement. Use Neon reject openings with digkiwi-play. Retain all moves through 175 or termination even if a stop would already have applied. The host limit is never passed into the policy.
- Paired **Kite vs Wide** on all 480. Include Flux and Crest on indices 0–239. Add Span, Surge, Mean, Lift and Tilt on indices 0–119. Total 2,040 trajectories. Use the common prefix of each comparison. Preserve failures and give no qualifying hit for invalid play. Verify archived paths independently through the 161 endpoint. No retuning or new strategy after draw.

## Primary deployment question

Report unconditional 100L by 161 and paired consecutive two-start sessions with the [previous frozen clock](../cpu_slack/clock_model.py), 180 s, 4 PPS cap, 10 s setup, Glide and Gate. Show raw counts and exact one-sided 95% limits at zero. Compare 2 PPS and a 300 s budget with up to three starts. Include projection and sensitivity of latency on the Windows reference. No claim of a new Windows measurement. For common proxy outcomes also report the no-stop session with enough time to play the corresponding trajectory to 161. Do not count hits after stopping in the session result.

## Upper-tail question

Let D be garbage rows cleared after 161 locks or at an earlier terminal. Use paired seeds as units. Two predeclared diagnostics for Wide vs Kite, distinct from the deployment endpoint:

1. Change in frequency of D ≥ 90. Give relative and absolute differences, both directions of discordance and an exact two-sided paired binomial test (McNemar). Report 95% paired bootstrap intervals. No inference from a comparison of marginal means alone.
2. Excess upper-tail change. Compare each arm's mean of its highest 10% minus its central 80% trimmed mean. Subtract Kite's corresponding gap. A constant translation cancels, including after resampling. Report a paired bootstrap interval. To guard against two chances to claim a positive finding, require p < .025 on the frequency test or a 97.5% two-sided interval excluding zero on the respective diagnostic. A frequency change need not be a shape change.

Resample 10,000 times with replacement and preserve pairing. Show the whole survival curve over 86–100, including 92 and 95. Estimate the change at 90 expected under a pure shift by the difference in trimmed means, linearly interpolating between integer thresholds. Record minimum, lower tail, and raw mean so rare stalls remain visible. Also report real 100L finishes by **175** under the same policy as a secondary check of conversion. It is a relaxed endpoint, never a 161 success. All other comparisons, including Span vs Wide vs Kite on 120 shared seeds and interactions with learned value, are exploratory. The experiment may miss small changes and cannot precisely measure one-in-a-million probabilities.

## Fixed arms

Kite 256/88, Wide 768/256, Span 1152/384 are the known-prefix and sampled-world beam widths, with the same 12 samples and 10 locks in the main game. Endgame overrides are in the frozen code. Mean and Lift re-rank up to 48 final states in each sampled world using the mean and exponential continuation models, respectively. Crest combines Lift with Tilt's favorable-world weighting. Surge applies Crest with Wide breadth. Re-ranking and the extra weighting in Crest and Surge switch off with 18 or fewer rows remaining. Compare the latter to the unchanged Tilt, Kite and Wide controls. Algorithms, pilot labels and the new weights are fixed before the draw.
