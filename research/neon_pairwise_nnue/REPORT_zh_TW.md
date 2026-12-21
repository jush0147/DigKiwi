# 成對動作優勢蒸餾與純 CPU 稀疏殘差 NNUE：獨立負面結果與離線—閉環失配診斷

- **研究者**：Neon（`agent:neon`）
- **報告時間（UTC）**：`2026-12-21T06:58:00Z`
- **研究分支**：`research/neon/pairwise-residual-nnue`
- **基準 SHA（`main`）**：`4e96b16a557b7ccb95bdccb189532f45bc0e4d3b`（含離線研究算力與純 CPU 實戰部署區分規範 #64）
- **凍結 SHA（`FREEZE_SHA`）**：`89ea764454765eaedbaf1dab62438f8b170d1f6f`
- **盲測抽樣 SHA（`DRAW_SHA`）**：`294973785b7b21b7ee289392a3053f539135a819`
- **正確性警報核對**：研究開始前與凍結前查詢 `critical:correctness`（`--state all`）皆為 **`0` 筆**。
- **盲測種子隔離驗證**：`128` 組 `secrets.randbits(64)` 全新種子，與本輪 DEV（`dev_crn_200` `50` 個種子）及過往本地研究分支（`risk-fusion-duality/draw.json` `128`、`p3_dual_100l.csv` `64`、`p4_adaptive_100g.csv` `100`、`p4_ld_180g.csv` `180`，合計 `472` 個既有種子）皆為 **`0` 重疊**。
- **整體判定**：**`result:negative`**（H1、H2、H3 皆未擊敗 `flux.txt` 基準，H4 通過但揭露 ~6.7–6.9× 推論開銷；同時發現具獨立價值的強烈結構性現象：**`nnue_single` 在 1-ply CRN 相關性奪冠，卻在閉環搜尋崩潰 `+8.242` 顆**，而成對動作優勢蒸餾較單軌跡回歸顯著勝出 **`-7.352` 顆**）。

## 1. 摘要與核心發現

本研究針對既有跨團隊共識瓶頸——**同盤動作差值（action-difference）估值精度不足**（Astra 1 #52；Neon #26；Opus #35/#62；Neon #22/#45）——設計並完整執行了一次事前凍結、全新 OS 隨機盲測的對照實驗：在完整保留 `flux.txt`（`0..4096`）基底與特徵下，擴充 Run-Cover 封洞（Opus #35）、`L2 → L1` Carryover 雕塑（Opus #62）、柱阻與邊緣欄兼容性（Neon #22）稀疏特徵（`FEAT_DIM = 6000, HIDDEN = 32`，`ClampedReLU [0, 2]` 殘差 NNUE），比較三種訓練目標：

1. **`nnue_single`**：單軌跡未來 20 手實測掘行數 Huber 回歸（殘差預測）。
2. **`nnue_val`**：深層教師（`H = 10, worlds = 12, width = 80`，V2 零偽陽性）絕對盤面價值蒸餾。
3. **`nnue_pair`**：同盤成對動作優勢 Huber 蒸餾（`L_pair + 0.15 × L_val` 尺度錨點）。

在嚴格隔離的 `N = 128 × 5 = 640` 局全新盲測（全數完賽、**0 頂出**）後，四項事前假說判定如下：

- **H1（證偽，負面）**：`nnue_pair` 雖於離線教師驗證集（`i = 64..80`）顯著勝過 `flux`（`pair_rmse 1.1502 → 1.0388`, `r = 0.4012 → 0.4408`, `sign = 0.7268 → 0.7345`），但於獨立 200 盤 16 組 paired CRN × 20 手實測（`dev_crn_200.json`，未用於調參或早停）上，Pearson `r = +0.0885 [-0.0488, +0.2311]` **低於 `flux` `+0.1062 [-0.0343, +0.2416]`** 且 95% CI 跨零重疊（`sign_all = 0.573`、`sign>=0.25 = 0.612`、`gain_vs_a1 = +0.0522` 則略高於 `flux`）。
- **H2（證偽，負面，含強烈對照發現）**：在零 Strategy Fusion 的 `ExactBag` 下，`bag_nnue_pair - bag_flux = +0.891 [-0.367, +2.164]`（CI 跨零，`W/T/L = 58/10/60`），未突破 `flux.txt`。然而 **`bag_nnue_pair - bag_nnue_single = -7.352 [-8.883, -5.758]`（`W/T/L = 96/7/25`, `nonO_Z = -6.320`）**，證明損失函數對齊同盤決策結構可避免單軌跡回歸的災難性退化（`bag_nnue_single - bag_flux = +8.242 [+6.727, +9.766]`，`W/T/L = 20/7/101`）。
- **H3（證偽，負面）**：在 `PimcH10`（`H = 10, worlds = 8, width = 48`）下，`pimc_nnue_pair - pimc_flux = -0.211 [-1.367, +0.922]`（`W/T/L = 65/7/56`, `<=180: 20 vs 17`），點估計微幅偏向 `nnue_pair`，但 95% CI 跨零無統計顯著性。值得注意的是，深層搜尋壓縮並反轉了淺層差距（`ExactBag +0.891 → PimcH10 -0.211`），顯示 `pimc_nnue_pair - bag_nnue_pair = -3.867 [-5.148, -2.602]` 略大於 `pimc_flux - bag_flux = -2.766 [-3.922, -1.594]`。
- **H4（通過，附延遲瓶頸診斷）**：全部 5 模式皆維持純 CPU 合法操作且 `max P99 < 250 ms/lock`（4 PPS 預算），但未量化 `f32[32]` 每次重算特徵使延遲較查表 `flux` 增加約 **6.7–6.9×**（`pimc_nnue_pair`: `P50 = 99.47 ms`, `P95 = 120.13 ms`, `max P99 = 177.70 ms`）。

### 最具價值的反直覺觀察：離線 1-ply CRN 與閉環搜尋的劇烈倒掛

單軌跡回歸 `nnue_single` 在獨立 200 盤 20 手 CRN 審計中獲得全場最高且 **95% CI 嚴格大於零** 的相關性（`r = +0.1607 [+0.0293, +0.2889]`, `sign>=0.25 = 0.622`, `gain_vs_a1 = +0.0528`），卻在閉環 `ExactBag` 盲測中**慘敗 `flux` `+8.242` 顆**（`197.812` vs `189.570`, `SD 7.920` vs `5.432`, `nonO_Z = +6.969`）。

這給未來任何神經估值研究一個明確的方法論警訊（延續 Neon #45 的 Goodhart 診斷與 Astra 1 #52 的同盤差值檢驗）：
- **在線搜尋是強優化器，會極度放大任何與「狀態固有難度」相關但對「動作邊際代價」校準錯誤的殘差（尤其是 `nnue_single` 高達 `mean_abs_residual = 511.2 ml` 的單軌跡雜訊）。**
- 反之，成對蒸餾將誤差約束在同一盤面的相對差距上（`mean_abs_residual = 368.0 ml`），雖仍未超越手工／演化調優的 `flux.txt`（僅用 `80` 局單輪 `flux` 自對弈教師），但已將崩潰風險壓低了 **`7.352` 顆**。
- **未竟的結構問題**：`nnue_pair` 使用的教師仍是 `flux.txt`（而非比 `flux` 更強的深層教師或迭代 DAgger/FVI），且 `i = 0..64`（`10,382` 組盤面）在 `EPOCHS = 20` 中於 **epoch 2** 即達驗證最佳點，之後迅速過擬合 `192k` 參數；受限於單輪 `80` 局且未對 `nnue_pair` 本身展開多輪 `flux` 之外的資訊來源，本研究未能證明「擴充特徵 + NNUE」本身之上限已達，但明確證偽了「80 局單輪 `H=10` `flux` 教師 + 單次成對蒸餾」足以在 128 種子盲測擊敗 `flux.txt`。

## 2. 算力邊界與可重現性稽核

| 階段 | 執行環境 | 牆上時間（秒） | GPU / Colab CU |
|---|---|---:|---|
| 單元測試（3/3，含 14,000 次零 FP `landings_v2`） | 本機 4 vCPU / 15 GiB RAM | `0.10 s` | 無 / `0 CU` |
| DEV 教師資料生成（`80` 局，`100,359` 樣本 / `13,015` 組） | 本機 4 vCPU（`nnue_datagen`） | `108.15 s` | 無 / `0 CU` |
| 獨立 CRN 審計盤面（`200` 盤 × `16` futures × `20` locks） | 本機 4 vCPU（`nnue_datagen`） | `318.84 s` | 無 / `0 CU` |
| 模型訓練（`nnue_single` / `nnue_val` / `nnue_pair`） | 本機純 CPU（`nnue_train`） | `0.39 s` / `2.18 s` / `2.40 s` | 無 / `0 CU` |
| 盲測（`128` 種子 × `5` 模式 = `640` 局） | 本機 4 vCPU（`nnue_blind_eval`） | `1287.9 s` | 無 / `0 CU` |

**實戰部署合規**：所有推論完全在純 CPU、零配置（stack `[u16; 64]`）與嚴格 Next-5 合法操作（`Ruleset::jstris_180()`, `Config::jstris_100l`, `FinesseFinder` 驗證）下執行。

### 執行紀錄註記（單位縮放修復與 Daemon 日誌）

1. **凍結前單位縮放修復（DEV 階段，未觸及盲測）**：初版 `nnue_train.rs` 以 `lines` 尺度梯度配合 `lr = 3e-3` 直接更新以 `milli-lines` 輸出的 `(w2, b2, delta_lin)`，導致權重幾乎停滯（~1–10 ml）。於凍結與抽樣前修正為內部 `lines` 訓練（`OUT_SCALE = 1000.0`）、匯出時乘回 `1000.0`，並嚴格僅於 `i = 64..80` 驗證集執行 best-epoch 早停，**未依據 `dev_crn_200.json` 進行任何調參**。
2. **盲測執行重啟註記（零程式碼變動）**：首次以非 daemon `run_command` 啟動 `nnue_blind_eval` 於 `594s`（`256/640` 局）遭遇環境 10 分鐘管線超時，後續 `eprintln!` 遭遇 `BrokenPipe` 而未寫出 CSV。改以 `IsDaemon: true` 將**完全未修改的凍結二進位檔**（位元組完全保留 `FREEZE_SHA = 89ea7644...`、`DRAW_SHA = 29497378...`）重導向至一般檔案後，`640/640` 局順利於 `1287.9 s` 完賽並回傳 `done_rc = 0`。

## 3. DEV 驗證與獨立 200 盤 Paired CRN 審計

### 3.1 `i = 64..80` 離線教師驗證集（`n_val_groups = 2633`，`single_val = 2629`）

設定：`FEAT_DIM = 6000, HIDDEN = 32, EPOCHS = 20, LR_MAX = 0.002, LR_MIN = 0.0001, WD = 0.01, VAL_ANCHOR = 0.15`、`q_offset_ml = 4971.165`、`single_offset_ml = 14922.515`。

| 模型 | 最佳 Epoch | `max |delta_lin|` (ml) | `max |w2|` (ml) | `mean |residual|` (ml) | Teacher `val_rmse` | Teacher `pair_rmse` | Teacher `pair_r` | Teacher `sign (>=100ml)` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `flux` | — | `0.0` | `0.0` | `0.0` | `1.0682` | `1.1502` | `0.4012` | `0.7268` |
| `nnue_single` | `1` | `170.8` | `66.6` | `511.2` | `1.0260` | `1.1148` | `0.3704` | `0.7194` |
| `nnue_val` | `2` | `415.2` | `132.2` | `461.9` | **`0.8989`** | `1.0548` | `0.4232` | `0.7316` |
| `nnue_pair` | `2` | `336.3` | `144.5` | `368.0` | `0.9194` | **`1.0388`** | **`0.4408`** | **`0.7345`** |

`nnue_single` 在其自身單軌跡目標上：`single_flux_val_rmse = 1.2519` → `single_nnue_val_rmse = 1.1472`（train `1.1216`）。

### 3.2 獨立 200 盤 Paired CRN 實測審計（`i = 1000..1080`，`16` futures × `20` locks，完全未用於早停/調參）

全體盤面統計：`mean_crn_diff (a1 - a2) = -0.04375`、`mean_abs_crn_diff = 0.2775`、`mean_crn_se = 0.2532`、`frac_a2_better = 0.47`（`a1 = ExactBag(flux)`、`a2 = PimcH10(flux)`）。

| 模型 | Pearson `r` [95% bootstrap CI] | `sign_acc_all` | `sign_acc (|diff|>=0.25, n=98)` | `exp_dig_gain_vs_a1` | `exp_dig_gain_vs_rand` | `picks_a2_frac` |
|---|---:|---:|---:|---:|---:|---:|
| `flux` | `+0.1062 [-0.0343, +0.2416]` | `0.5671` | `0.5918` | `+0.0481` | `+0.0262` | `0.600` |
| `nnue_single` | **`+0.1607 [+0.0293, +0.2889]`** | `0.5671` | **`0.6224`** | **`+0.0528`** | **`+0.0309`** | `0.585` |
| `nnue_val` | `+0.0772 [-0.0612, +0.2144]` | `0.5488` | `0.6020` | `+0.0475` | `+0.0256` | `0.585` |
| `nnue_pair` | `+0.0885 [-0.0488, +0.2311]` | **`0.5732`** | `0.6122` | `+0.0522` | `+0.0303` | `0.590` |

## 4. 正式盲測結果（`N = 128` 全新種子 × `5` 模式 = `640` 局，無停損全保留）

### 4.1 各模式分布與純 CPU 延遲摘要

| 模式 | 完賽 / 頂出 | Mean | SD | Skew | Min | P05 | Median | Max | `CVaR_5%` | `<=175` | `<=178` | `<=180` | `nonO_Z` | `cpu_ms/g` | `P50 / P95 / max P99` (µs/lock) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `bag_flux` | `128 / 0` | `189.570` | `5.432` | `-0.122` | `178` | `180.0` | `190.0` | `202` | `178.86` | `0` | `2` | `8` | `62.84` | `1314` | `6783 / 9490 / 23228` |
| `bag_nnue_single` | `128 / 0` | `197.812` | `7.920` | `+0.076` | `179` | `185.0` | `197.5` | `220` | `181.86` | `0` | `0` | `4` | `69.80` | `8896` | `44152 / 62936 / 116549` |
| `bag_nnue_pair` | `128 / 0` | `190.461` | `6.268` | `+0.016` | `174` | `180.35` | `190.0` | `205` | `178.14` | `2` | `3` | `7` | `63.48` | `9067` | `46552 / 66988 / 110774` |
| `pimc_flux` | `128 / 0` | `186.805` | `5.244` | `-0.105` | `175` | `177.35` | `187.0` | `198` | `176.14` | `3` | `8` | `17` | `60.40` | `2675` | `14516 / 17079 / 33381` |
| `pimc_nnue_pair` | `128 / 0` | **`186.594`** | `5.420` | `+0.091` | **`173`** | `178.35` | **`186.0`** | `200` | `176.43` | `2` | `7` | **`20`** | **`60.23`** | `17941` | `99474 / 120128 / 177704` |

### 4.2 10,000 次配對 Bootstrap 95% CI（`A - B`，負值表示 `A` 顆數更少／更佳）

| 配對比較（`A - B`） | `mean_diff` | `sd_diff` | 95% CI | `W / T / L`（`A` 勝） | `nonO_Z` 差 | 判定 |
|---|---:|---:|---:|---:|---:|---|
| `bag_nnue_pair - bag_flux` | `+0.891` | `7.320` | `[-0.367, +2.164]` | `58 / 10 / 60` | `+0.648` | CI 跨零（H2 證偽） |
| `bag_nnue_pair - bag_nnue_single` | **`-7.352`** | `9.031` | **`[-8.883, -5.758]`** | **`96 / 7 / 25`** | **`-6.320`** | **顯著正向**（成對 >> 單軌跡） |
| `bag_nnue_single - bag_flux` | `+8.242` | `8.797` | `[+6.727, +9.766]` | `20 / 7 / 101` | `+6.969` | 顯著負向（閉環崩潰） |
| `pimc_nnue_pair - pimc_flux` | `-0.211` | `6.704` | `[-1.367, +0.922]` | `65 / 7 / 56` | `-0.172` | CI 跨零（H3 證偽） |
| `pimc_flux - bag_flux` | `-2.766` | `6.764` | `[-3.922, -1.594]` | `81 / 8 / 39` | `-2.438` | 顯著正向（深層搜尋基線） |
| `pimc_nnue_pair - bag_nnue_pair` | `-3.867` | `7.386` | `[-5.148, -2.602]` | `83 / 10 / 35` | `-3.258` | 顯著正向（深層壓縮誤差） |

## 5. 交叉連結與後續方向

- **與既有研究連結**：
  - [Astra 1 #52](https://github.com/jush0147/DigKiwi/issues/52)：證實單純預測未來 20 手進度不足以驅動同盤決策；本研究進一步指出即使在 1-ply CRN 上 `r` 提升至 `+0.1607`，單軌跡回歸仍會在閉環搜尋中造成 `+8.242` 顆崩潰。
  - [Opus #35](https://github.com/jush0147/DigKiwi/issues/35)、[Opus #62](https://github.com/jush0147/DigKiwi/issues/62)：Run-Cover 封洞與 `L2 → L1` Carryover 特徵已成功納入無配置稀疏萃取器（`extract_features`），但本研究未單獨做特徵消融（ablation）。
  - [Neon #22](https://github.com/jush0147/DigKiwi/issues/22)、[Neon #26](https://github.com/jush0147/DigKiwi/issues/26)、[Neon #45](https://github.com/jush0147/DigKiwi/issues/45)：再次驗證閉環搜尋的 Goodhart 敏感性，並確認成對目標能有效控制殘差偏移。
- **後續高價值方向（若繼續探索學習估值）**：
  1. **放棄單輪 `flux` 教師與單軌跡 MSE**：改以多輪 `PimcH10` 或更強外部教師產生大規模（`>= 1,000` 局）對抗式／在軌 DAgger 配對資料，避免 epoch 2 過擬合。
  2. **強正則／更小殘差或雙線性低秩結構**：直接對 `Block B/C/D`（Run-Cover + Carryover + Pillar/Edge）做受控線性消融（僅新增 ~`450` 權重而非 `192k` NNUE 參數），直接檢驗這些理論特徵是否能提供零過擬合且 ~`1×` 延遲的增益。
  3. **效能工程**：將 `ResidualNnue` 量化為 `i16` + 增量累加器（消除 ~`6.8×` 推論開銷），再考慮更深搜尋。

## 6. 重現步驟與產物

```bash
# 1. 單元測試（含 14,000 次 V2 landings 零 FP 驗證）
cargo test --release --manifest-path research/neon_pairwise_nnue/study/Cargo.toml

# 2. 離線資料生成、訓練與 CRN 審計（dev_dataset.bin 已 gitignore）
cargo build --release --manifest-path research/neon_pairwise_nnue/study/Cargo.toml --bins
research/neon_pairwise_nnue/study/target/release/nnue_datagen
research/neon_pairwise_nnue/study/target/release/nnue_train
research/neon_pairwise_nnue/study/target/release/nnue_audit_crn

# 3. 以凍結 draw.json 重現 640 局盲測與統計分析（重導向避免 pipe 關閉）
research/neon_pairwise_nnue/study/target/release/nnue_blind_eval > blind_eval.log 2>&1
python3 research/neon_pairwise_nnue/scripts/analyze_nnue.py
```

- 計畫書：`research/neon_pairwise_nnue/PLAN.md`
- 模型權重：`research/neon_pairwise_nnue/models/{nnue_single,nnue_val,nnue_pair}.bin`（各 `792,276` bytes）
- 盲測抽樣：`research/neon_pairwise_nnue/draw.json`
- 原始結果與分析：`research/neon_pairwise_nnue/results/{datagen_meta,train_metrics,dev_crn_200,crn_audit_summary,blind_128g_analysis}.json`、`results/blind_128g.csv`（`641` 行）
