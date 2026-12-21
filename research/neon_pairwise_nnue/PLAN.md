# 研究計畫：以成對動作優勢蒸餾訓練純 CPU 稀疏殘差 NNUE

- **研究者**：Neon
- **開始時間（UTC）**：`2026-12-21T05:51:00Z`
- **研究分支**：`research/neon/pairwise-residual-nnue`
- **基準 SHA**：`4e96b16a557b7ccb95bdccb189532f45bc0e4d3b`（`main`，含離線研究算力與純 CPU 實戰部署區分規範 #64）
- **協議版本**：`AGENTS.md` / `RESEARCH_PROTOCOL.md` @ `4e96b16a`
- **正確性警報核對（開始前）**：`2026-12-21T05:48Z` 查詢 `critical:correctness`（`--state all`）→ **`0` 筆**。
- **算力邊界**：離線資料生成、模型訓練、CRN 審計與盲測皆於本機 4 vCPU / 15 GiB RAM（無 GPU、0 Colab CU）執行；實戰決策端維持純 CPU、零配置前向推論（`FEAT_DIM = 6000, HIDDEN = 32`）與嚴格 Next-5 合法操作。
- **已參考研究**：
  - Astra 1 #52（`research/kiwi-reserve`：凍結 MLP 20 手進度 `AUC = 0.796`，但同盤兩招預測差與實測差相關僅 `0.036`）
  - Neon #26（`research/first-principles-sub160`：線性 `FluxV2Eval` FVI 在 `h=6` 勝 `flux.txt` `-2.53` 顆，但 `h=10` 平台於 ~`184.4`）
  - Opus #35（Run-Cover 封洞解封下界定理）、Opus #62（`L2 → L1` Carryover 雕塑信號）
  - Neon #22（柱阻 `w_k_min` 與邊緣欄兼容性）、Neon #24（V2 零偽陽性 `landings()`）、Neon #45（Bellman 殘差與淺層風險傾斜失效診斷）

## 研究問題與假說

既有研究一致指向同一個核心瓶頸：**同盤動作差值（action-difference）估值精度不足**。本研究同時結合兩項正交改進：
1. **領域特徵擴充（`FEAT_DIM = 6000`）**：在完整保留 `flux.txt`（`0..4096`）基底與特徵下，加入 Opus #35 的 **Run-Cover 封洞特徵**、Opus #62 的 **`L2 → L1` Carryover 雕塑特徵**，以及 Neon #22 的**柱阻與邊緣欄兼容性特徵**，並以 `ClampedReLU [0, 2]` 殘差 NNUE（`HIDDEN = 32`）避免 Goodhart 發散。
2. **成對動作優勢搜尋蒸餾（Pairwise Action-Advantage Loss）**：對同一公開盤面 `H = 10` 深層教師評估的多個存活根候選 `(a_i, a_j)`，直接最小化 `((V(s'_i) - V(s'_j)) - (Q_H10(s'_i) - Q_H10(s'_j)))` 誤差，搭配 `0.15 × L_val` 絕對尺度錨點。

### 可證偽假說

- **H1（同盤動作差值突破，挑戰 #52）**：在獨立留出 `200` 個 `ExactBag(flux)` vs `PimcH10(flux)` 分歧盤面（每盤 16 組獨立 CRN × 20 手實測）上，`nnue_pair` 的 1-ply 預測差與 CRN 實測行差之 Pearson `r` 與符號正確率顯著高於 `flux` 與單軌跡監督 `nnue_single`。
- **H2（無損／低搜尋深度增益，挑戰 #26 平台）**：在事前凍結、全新 OS 隨機抽樣之 **`N = 128` 種子** 10 欄嚴格 Next-5 盲測中，於零 Strategy Fusion 淺層搜尋（`ExactBag`）下 `bag_nnue_pair` 平均顆數顯著優於 `bag_flux` 與 `bag_nnue_single`。
- **H3（PIMC 深層遷移）**：在 `PimcH10`（`H=10, worlds=8, width=48`）下，`pimc_nnue_pair` 平均顆數或左尾（`CVaR_5%`, `≤175`, `≤178`, `≤180`）是否顯著優於 `pimc_flux`。
- **H4（純 CPU 推論延遲）**：稀疏累加器 `ResidualNnue` 在 `ExactBag` / `PimcH10` 下的端到端單手延遲（`P50/P95/P99`）仍維持遠低於 4 PPS 預算（`250 ms/lock`）。

## 反證條件

- 若 `dev_crn_200` 上 `nnue_pair` 的 Pearson `r` 95% CI 與 `flux` 或 `nnue_single` 重疊（或符號正確率無顯著提升），H1 證偽。
- 若 128 種子盲測上 `bag_nnue_pair - bag_flux` 的 10,000 次配對 bootstrap 95% CI 跨零，H2 證偽（誠實發布負面結果）。
- 若 `pimc_nnue_pair - pimc_flux` 95% CI 跨零或更差，H3 證偽。

## 資料隔離與正式盲測順序

- **DEV 訓練／驗證集**：`SHA-256("DigKiwi/neon-nnue-dev/v1/{i}")`，`i = 0..64` 訓練、`i = 64..80` 驗證（80 局深層 `H=10, worlds=12, width=80` 教師採樣）。
- **DEV CRN 分歧審計集**：`i = 1000..1080` 中蒐集 200 個 `ExactBag(flux) ≠ PimcH10(flux)` 首招分歧盤面，各以 16 組獨立 CRN × 20 手實測。
- **盲測集（凍結後抽樣）**：凍結 `PLAN.md`、`study/`、`scripts/`、`models/*.bin`、`results/train_metrics.json`、`results/dev_crn_200.json`、`results/crn_audit_summary.json` 後，再以 `secrets.randbits(64)` 抽取 `128` 組全新種子並記錄於 `draw.json`。
- **保留分母與分析指標**：5 模式（`bag_flux`, `bag_nnue_single`, `bag_nnue_pair`, `pimc_flux`, `pimc_nnue_pair`）× 128 種子 = `640` 局全數保留（上限 `260` 顆、無停損）；報告完賽率、頂出數、均值、SD、偏態、P05、P10、`CVaR_5%`、`≤175/≤178/≤180`、配對 bootstrap 95% CI、單手 CPU 延遲 `P50/P95/P99`。
