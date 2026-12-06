# BC-4 Mass Legal 100L Cheese Race Simulation Summary

> **Record Type**: Local Legal Simulation (`block-stacker` Guideline SRS, `p=5`, 100L Cheese `min_h=4, max_h=9`). Distinct from Jstris official leaderboard records.

## Pinned Version
- **Baseline Commit**: `939cb506a2e5fb9e86f289b86a51162d05afbf2d`
- **Model**: `models/spatial_bc4.txt`
- **Model SHA-256**: `d99ae1f07e629e95e115f30fb3e46fecee20eb3d14c5b9e2a94dc52da1238412`
- **Search**: `beam.rs` REAL FULL-MLP (`w=16, h=8, b=28, roots=32, fine=10, cvar=25, p=5`)
- **Input Files Processed**: 225 | **Raw Records**: 5005 | **Duplicates Removed**: 0 | **Invalid Excluded**: 0

## Overall Statistics
| Metric | Value |
|---|---:|
| Total Valid Unique Seeds | 5005 |
| Completed 100L | 5005 |
| Top Outs | 0 (0.00%) |
| Mean Pieces (Completed) | 187.1019 |
| Min Pieces (PB) | 168 |
| Max Pieces | 208 |
| Median (P50) | 187.0 |
| P1 / P5 | 175.0 / 178.0 |
| P95 / P99 | 196.0 / 200.0 |
| <=161 / <=170 / <=175 / <=180 | 0 / 3 / 65 / 556 |

## Top 10 Best Seeds
| Rank | Seed | Pieces | Lines | DS | Time (s) | Batch | Shard |
|---:|---:|---:|---:|---:|---:|---|---:|
| 1 | `102015` | **168** | 156 | 100 | 547.41 | `batch-006` | 0 |
| 2 | `101833` | **169** | 157 | 100 | 769.3 | `batch-005` | 13 |
| 3 | `104985` | **170** | 157 | 100 | 741.14 | `batch-011` | 19 |
| 4 | `101148` | **171** | 157 | 100 | 672.73 | `batch-004` | 5 |
| 5 | `100066` | **172** | 157 | 100 | 809.84 | `batch-001` | 6 |
| 6 | `100086` | **172** | 157 | 100 | 858.85 | `batch-001` | 8 |
| 7 | `101862` | **172** | 158 | 100 | 799.23 | `batch-005` | 14 |
| 8 | `102275` | **172** | 158 | 100 | 336.04 | `batch-006` | 10 |
| 9 | `102298` | **172** | 158 | 100 | 619.82 | `batch-006` | 11 |
| 10 | `102396` | **172** | 158 | 100 | 511.77 | `batch-006` | 15 |

## Cumulative PB Progression (by Seed Order)
| Games Seen | Seed | New PB (Pieces) | Batch |
|---:|---:|---:|---|
| 1 | `101` | **180** | `smoke-calib-5` |
| 3 | `103` | **176** | `smoke-calib-5` |
| 71 | `100066` | **172** | `batch-001` |
| 1153 | `101148` | **171** | `batch-004` |
| 1838 | `101833` | **169** | `batch-005` |
| 2020 | `102015` | **168** | `batch-006` |

## Per-Batch Distribution
| Batch ID | Total | Completed | Top Outs | Mean | Min | Median | Max |
|---|---:|---:|---:|---:|---:|---:|---:|
| `batch-001` | 200 | 200 | 0 | 186.82 | 172 | 187.0 | 202 |
| `batch-002` | 400 | 400 | 0 | 187.125 | 173 | 187.0 | 204 |
| `batch-003` | 400 | 400 | 0 | 187.1 | 175 | 187.0 | 201 |
| `batch-004` | 500 | 500 | 0 | 187.05 | 171 | 187.0 | 204 |
| `batch-005` | 500 | 500 | 0 | 187.104 | 169 | 187.0 | 202 |
| `batch-006` | 500 | 500 | 0 | 186.546 | 168 | 186.0 | 204 |
| `batch-007` | 500 | 500 | 0 | 187.278 | 174 | 187.0 | 203 |
| `batch-008` | 500 | 500 | 0 | 187.58 | 173 | 187.0 | 203 |
| `batch-009` | 500 | 500 | 0 | 187.308 | 173 | 187.0 | 208 |
| `batch-010` | 500 | 500 | 0 | 187.218 | 173 | 187.0 | 207 |
| `batch-011` | 500 | 500 | 0 | 186.856 | 170 | 187.0 | 205 |
| `smoke-calib-5` | 5 | 5 | 0 | 184.2 | 176 | 184.0 | 193 |
