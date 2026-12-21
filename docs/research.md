# Research and deployment archive

[Research protocol (繁體中文)](../RESEARCH_PROTOCOL.md) · [Published studies, including closed issues](https://github.com/jush0147/DigKiwi/issues?q=is%3Aissue+label%3Astatus%3Apublished) · [Open correctness alerts](https://github.com/jush0147/DigKiwi/issues?q=is%3Aissue+is%3Aopen+label%3Acritical%3Acorrectness)

GitHub branch snapshot for v0.4.0. Each link pins the reviewed branch tip so later work can continue independently. The Windows integration follows c27023df. The bag-cap proof and paired data remain on their source branches. Experimental policies are excluded from the launcher.

| Branch | Snapshot | Latest work |
|---|---|---|
| [audit/windows-jstris-deploy-independent-review](https://github.com/jush0147/DigKiwi/tree/54dc954cea8677c5a167d401cea5d9c4bb1b4452) | `54dc954c` | Add independent adversarial audit report and regression tests for windows-jstris-deploy |
| [codex/bag-cap-bound](https://github.com/jush0147/DigKiwi/tree/5e4c425e140cba7cee259d4569a2a9cd7c4ed8f3) | `5e4c425e` | Add independent adversarial review and soundness audit for bag-cap bound |
| [codex/windows-challenge-session](https://github.com/jush0147/DigKiwi/tree/658aef18a7f8ed178d1a18cdf80d09cc11da9435) | `658aef18` | Keep the game tab between challenges and cancel pending input on stop |
| [codex/windows-jstris-deploy](https://github.com/jush0147/DigKiwi/tree/07085df04625c9586c8ddafdcff37376a7e1f052) | `07085df0` | Verify a full 100L field run, record anonymized playback checks and close engineering play |
| [codex/windows-v2-wide-convert](https://github.com/jush0147/DigKiwi/tree/c27023df2a60ce0b84e0c304029e6bb4c4dc4bed) | `c27023df` | Integrate the reviewed seven-bag Combo stop rule in Windows challenges |
| [record-hunting](https://github.com/jush0147/DigKiwi/tree/a252f41ef874c9ecf444407525a34c3eb13bcd6e) | `a252f41e` | Record hunt: Colab results [skip ci] |
| [record-hunting-colab-vm2](https://github.com/jush0147/DigKiwi/tree/31afd69390ce0dc5b04c4d0c120992a3b71dd155) | `31afd693` | Record hunt: Colab results [skip ci] |
| [record-hunting-colab-vm3](https://github.com/jush0147/DigKiwi/tree/460bd3ec12e682841f4f31777e1f87c046e50917) | `460bd3ec` | Record hunt: Colab results [skip ci] |
| [research/astra-codex-local-experts](https://github.com/jush0147/DigKiwi/tree/b0aa93917f8c569a27b94ac7b24074306968df06) | `b0aa9391` | Archive 24 paired J1 continuations and verify lock transitions and reconvergence |
| [research/bc4-hidden-next5](https://github.com/jush0147/DigKiwi/tree/812f9e4ac4ec1cefb35221af958b8311fb897700) | `812f9e4a` | Select 172-piece BC4 with edits to both hidden layers and verify 151 CPU trials |
| [research/bc4-next5-weight-adjustments](https://github.com/jush0147/DigKiwi/tree/8585e88e0465d49abcd673e8002887ca4b4ffe02) | `8585e88e` | Record the tied 173-piece checks and all eight independently replayed full games |
| [research/bc4-paired-holdout](https://github.com/jush0147/DigKiwi/tree/376595257d25348025396e582378b1b68042b486) | `37659525` | Report 7,168 paired CPU runs and audit low-tail outcomes for five frozen BC4 models |
| [research/bc4-paired-prefix](https://github.com/jush0147/DigKiwi/tree/a58a89b6bbb7adee9c05b892d2ff8f07fa3913b9) | `a58a89b6` | Close paired BC-4 vs Flux study with verified 170-piece replay and full CPU ledger |
| [research/bc4-rebuilt-next5](https://github.com/jush0147/DigKiwi/tree/d6a5931ac5b31967925ac00f2712c596db5a5e73) | `d6a5931a` | Publish 53x23 BC4 and audit all 57 CPU designs against the 161-piece cutoff |
| [research/bounded-4pps-independent-audit](https://github.com/jush0147/DigKiwi/tree/1462a11b915f158e1dcd6ebe337dd9105810854e) | `1462a11b` | Audit kiwi-bounded-4pps, fix simulator/FinesseFinder bugs, add regression tests and re-verify |
| [research/convert-v2-paired-eval-5000](https://github.com/jush0147/DigKiwi/tree/2aacb7658b2fa00a87fa2a012fbad7f2eb87c980) | `2aacb765` | Archive 15,000-game paired blind test shards, summary and report for Original Wide / V2 Wide / Convert |
| [research/first-principles-sub160](https://github.com/jush0147/DigKiwi/tree/c21080becca86f05332d66d6f4574071e1b45ef2) | `c21080be` | First-principles sub-160 study: oracle decomposition, FluxV2Eval FVI, Cramér/Expectimax falsification, 256-seed blind eval and renewal-optimal stopping |
| [research/flux-independent-audit](https://github.com/jush0147/DigKiwi/tree/66f7ff3944a6fa6c4c4cdf67aeb7ff347b11a52a) | `66f7ff39` | Add independent adversarial verification of Flux 159-piece result |
| [research/gemini-roadmap](https://github.com/jush0147/DigKiwi/tree/81a43b9d03791aa7cd37264e6f9e6d5b3558fc7d) | `81a43b9d` | docs(neon): archive 32-seed risk-preference sweep (Run 49542198435, static cvar<=0 falsified) |
| [research/hunt-margin-calibration](https://github.com/jush0147/DigKiwi/tree/673d419780971be774177fe8834d42d95d7f2f4d) | `673d4197` | Report 32 paired unseen seeds and archive all 64 full hunt traces |
| [research/kiwi-bounded-4pps](https://github.com/jush0147/DigKiwi/tree/13032b3bca7cb21aea124cf44dc84d999ab0d776) | `13032b3b` | Report the frozen four-PPS study with all 900 blind games, session accounting and weighted estimates |
| [research/kiwi-convert-v2](https://github.com/jush0147/DigKiwi/tree/bcabc724c33abda2a46e300f18e1de8712286cba) | `bcabc724` | Report 96 V2 pairs, test first-action effects under fixed continuation and archive both input routes |
| [research/kiwi-cpu-slack](https://github.com/jush0147/DigKiwi/tree/acaf5dcb1a0a22b6c49ee6adf9b44446b289e35e) | `acaf5dcb` | Archive all 1,080 blind games and report contact risk, paired progress and time for a second start |
| [research/kiwi-ledge-next5](https://github.com/jush0147/DigKiwi/tree/d131d254b8b61585f678c7fd772444b643baeca2) | `d131d254` | Verify V2 and Ledge on paired openings and trace the effect of action choice through lock 161 |
| [research/kiwi-neon-baseline](https://github.com/jush0147/DigKiwi/tree/0c41d8ca7434d09c481f7bec27d37b92d26cc33f) | `0c41d8ca` | Adopt Neon's audited simulator as the research baseline and isolate paired regression evidence |
| [research/kiwi-next5-flux](https://github.com/jush0147/DigKiwi/tree/323112b4f365830cf68246b3dab551c47a1b972e) | `323112b4` | Introduce the 159-piece Flux run in English with reproduction steps, Neon audit and study limits |
| [research/kiwi-paired-diagnostics](https://github.com/jush0147/DigKiwi/tree/ee89a8e16ce4706a8d1aba3eafc1368e20e7d4a9) | `ee89a8e1` | Audit Neon’s 5,000 paired openings and replay 148 matched positions as development data |
| [research/kiwi-pivotal-search](https://github.com/jush0147/DigKiwi/tree/1c9393d2eb071f273e2f30293c1457a2fc4c70c9) | `1c9393d2` | Archive 810 blind games and report intervention costs, missed opportunities and finite sessions |
| [research/kiwi-prism](https://github.com/jush0147/DigKiwi/tree/8cdcc6be0778ce417b7442c59e8d15275c63e885) | `8cdcc6be` | Report Prism merger reduction, unstable progress gains and timing limits |
| [research/kiwi-reach-value](https://github.com/jush0147/DigKiwi/tree/576db4419e47cefd5f3c0e9b3b940acf88f84384) | `576db441` | Report both blind studies, isolate the kick-order regression and archive the Windows-informed Wide comparison |
| [research/kiwi-relay-v2](https://github.com/jush0147/DigKiwi/tree/f94f021757023220b4c077f378db976f9351942f) | `f94f0217` | Archive unconditional V2 Relay trial and test persistence after isolated changes |
| [research/kiwi-scout](https://github.com/jush0147/DigKiwi/tree/ceddc14f72f30cf041ca6e118ccb5dba8ef85fe3) | `ceddc14f` | Archive Scout triples and test path convergence, conditional gains and serial latency |
| [research/kiwi-sprint-paired](https://github.com/jush0147/DigKiwi/tree/d6cb09248c22f89748ebfa33beb98e18d489b039) | `d6cb0924` | Compare Sprint, Flux and V2 Wide on 120 untouched triples and cross the first disagreement |
| [research/kiwi-strata](https://github.com/jush0147/DigKiwi/tree/6d2a925c7dfbd2e6ae94457d0d0d796164c90971) | `6d2a925c` | Audit residual bag permutations and search budgets across 192 blind games and crossed futures |
| [research/kiwi-sub160](https://github.com/jush0147/DigKiwi/tree/cb9eb5a063cb1cf1bf8decae89f4d98349e8133a) | `cb9eb5a0` | Report the sub-160 blind pairs, isolated choices, model checks and panel audit |
| [research/kiwi-tail-value](https://github.com/jush0147/DigKiwi/tree/b3418ba764d6855361e15b4edf9fc9a33e3f2017) | `b3418ba7` | Report all 2,040 blind trajectories, matched upper tails and finite-session tradeoffs |
| [research/next5-extreme-neon](https://github.com/jush0147/DigKiwi/tree/81bf012396b059ce292179c334d13632c4eff054) | `81bf0123` | Archive 33,554,432 Neon openings, 163-piece replay, reject audit and independent verification |
| [research/paired-eval-4policies-5000](https://github.com/jush0147/DigKiwi/tree/36c561fcd6dcf2dbe5f4b61e632feebed5c14917) | `36c561fc` | Archive 20,000-game paired evaluation raw shards, summary and report for Flux/Kite/Wide/Pivot |
| [research/reach-value-independent-audit](https://github.com/jush0147/DigKiwi/tree/9b3069d431aa3e9c1668c953a44766bc6b810b82) | `9b3069d4` | Audit kiwi-reach-value (576db441), fix horizontal-I y=5 kick-priority blind spot, add regression tests and report |
| [research/sol-codex-local-experts](https://github.com/jush0147/DigKiwi/tree/6cea7403f4575c831d7a6555c72fbf90752b5cd0) | `6cea7403` | Verify BC-4 world pairs and original binary, retain linear path as opt-in |
| [research/wide-v2-fixed-panels](https://github.com/jush0147/DigKiwi/tree/1e1ec6bae82e35f8843e64e802febe4a801a1ef6) | `1e1ec6ba` | Document 164-lock wide_v2 audit result and archive all Runner traces and independent checks |
