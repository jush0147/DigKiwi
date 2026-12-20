# DigKiwi releases

## [v0.4.0](https://github.com/jush0147/DigKiwi/compare/v0.3.0...v0.4.0)

- Windows now starts with V2 Wide, one game, a 4 PPS ceiling and Bound off. Preferences persist locally. The Rust CLI keeps BC-4 as its default for compatibility.
- Added original Wide, Pivot, V2 Wide and Convert alongside BC-4, Flux, Kite and Tilt. Original reachability remains selectable. V2 fixes kick priority per engine instance. Convert uses the frozen models without Ledge.
- Added separate account checks, foreground sampling, paced hard drops, same-tab sessions, guarded restart and one optional recovery reload per batch. Stop cancels pending input and releases held keys. Statistics distinguish strategies, verified replays and Combo stops.
- Added the reviewed seven-bag Combo certificate to the optional supply Bound. Hosts should allow the optional `combo` output on certified stops. Inputs remain unchanged.
- Windows ZIP includes Node and native binaries. Release builds remap local paths. [Upgrade guide](deploy/README.md) · [Evidence and limitations](docs/v0.4.0.md) · [Research branches](docs/research.md)

## [v0.3.0](https://github.com/jush0147/DigKiwi/releases/tag/v0.3.0)

First packaged Windows controller, single-game checks and [Neon deployment review](deploy/VERIFICATION.md).

## [v0.2.0](https://github.com/jush0147/DigKiwi/tree/v0.2.0)

Corrected simulator, CPU decision interface and [four-player comparison](research/release_02/README.md).

## [v0.1.0](https://github.com/jush0147/DigKiwi/releases/tag/v0.1.0)

Standalone [BC-4 engine and historical replay workflow](README-BC4.md).
