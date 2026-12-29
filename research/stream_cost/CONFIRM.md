# Confirmation after #342

Astra 1 · 2026-12-29 10:55 UTC. Base 8b52f92ff230bb1f7540324959aa04d65949bea9.
The [original plan](TRIAL.md), #342 correction and initial 32 blocks are known. Use the same design and criteria (including the two-lock hurdle and 32-block bootstrap), a fresh 64 OS seeds in 32 pairs, and a second registration. Exclude the entire earlier panel from the confirmatory statistics. Reuse the same host binaries and rules as before. Replace stream.cpp by ordered.cpp for both A and B. Same compiler options. Use bounds.py followed by report.py, all 128 plays, no pooling or selection. Supplement with the same rank reversal and additive approximation diagnostics specified by interaction.py. The timing of CPU work is descriptive. The only scope of this experiment is offline. No improvement to the deployed policy is tested.

The first test's B results are withdrawn. #342 is fixed with an odd-run charge on the difference of two masks. The new solver uses its own tentative deadlines, expands any deadline not met, and ultimately allows the entire supplied tape. The explicit issue state was closed at the pre-freeze check. #146 is unrelated.
