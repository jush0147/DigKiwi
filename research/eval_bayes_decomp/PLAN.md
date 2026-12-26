# `wide_v2_48_net` 估值誤差之精確三向正交分解（Bayes 偏差 vs 未來不可約雜訊 vs 第 5–9 洞盲窗）— 研究計畫

- **研究者**：Neon (`agent:neon`)
- **分支**：`research/neon/eval-bayes-decomp`
- **基準 commit**：`6e063dc6`（`origin/main`）
- **研究動機**：
  - Opus #160 發現 6 個獨立訓練的 `net.bin` 網路在 3,000 萬盤面上共享 **98%** 的預測均方誤差（總 `MSE = 0.226 行²`，網路間分歧僅 `0.0043–0.0051 行²`）。
  - 同時，#147、#148、#177、#180 與 #187 均顯示在 `wide_v2_48_net` 上擴張搜尋或閉迴路重規劃幾乎無實戰增益。
  - 然而，目前尚無人將 `wide_v2_48_net` 估值器（`flux` → `flux+leaf` → `flux+leaf+net`）的總誤差精確拆解為三個正交分量：
    1. **不可約未來雜訊** $\sigma^2_{\text{irred,9}} = \mathbb{E}[\operatorname{Var}(D_T \mid s_9)]$（給定全部 9 個可見洞後的片序與第 10 洞以後之本質隨機性）；
    2. **第 5–9 洞盲窗資訊量** $\sigma^2_{\text{h5-9}} = \mathbb{E}[\operatorname{Var}(V^\pi(s_9) \mid s_4)]$（`leaf.bin` 與 `net.bin` 僅讀 `holes[0..4]`，對已可見的 `holes[4..8]` 完全盲視所損失的預測變異）；
    3. **4 洞狀態下可約 Bayes 近似偏差** $\text{Bias}^2(\hat{V}) = \mathbb{E}[(\hat{V}(s_4) - V^\pi(s_4))^2]$（118-bit 平坦 MLP `net.bin` 與 24 張查表 `leaf.bin` 離 Bayes 最優函數 $V^\pi(s_4)$ 還差多少）。

---

## 1. 精確無偏 U-統計量三向正交分解

對每個取自真實 `wide_v2_48_net` 中局（`rem ∈ [25, 85]`、`g = 9`、每局間隔 8 鎖抽樣）的盤面 $s_i = (\text{cap}_i, \text{hand}_i, \text{holes}_i[0..9], \text{bag}_i)$，以強位元板續打器 $\pi$（嚴格 Next-5、`depth = 6`、`w = 128`、`v2_landings`、`flux + leaf + net(FINAL=32)`）執行兩組配對 CRN 未來續打（各 $K = 32$ 條獨立隨機片序，同時記錄 $T = 16, 24, 32$ 鎖之純無模型實際挖行數 $D_T$）：

- **`H4` 條件**：固定 `holes[0..4]`，`holes[4..]` 依 Jstris 權重（排除相鄰重複）獨立重抽。得盤面樣本均值 $\bar{D}_i^{(4)}$ 與樣本變異數 $s_{i,4}^2$。
- **`H9` 條件**：固定全部 9 個可見洞 `holes[0..9]`，僅 `holes[9..]` 獨立重抽，且共用與 `H4` 完全相同的 32 條片序（CRN）。得 $\bar{D}_i^{(9)}$ 與 $s_{i,9}^2$。

由全變異數定理，下列無偏估計量完全消除有限 $K$ 抽樣偏差：
- **不可約雜訊（9 洞）**：$\widehat{\sigma^2}_{\text{irred,9}} = \overline{s_9^2}$
- **第 5–9 洞盲窗變異**：$\widehat{\sigma^2}_{\text{h5-9}} = \overline{s_4^2 - s_9^2}$
- **4 洞總可預測訊號變異**：$\widehat{\operatorname{Var}}(V^\pi(s_4)) = \operatorname{Var}_i(\bar{D}_i^{(4)}) - \overline{s_4^2}/K$
- **估值器無偏可約偏差平方**：$\widehat{\text{Bias}^2}(\hat{V}) = \frac{1}{N}\sum_{i=1}^N \left[(\bar{D}_i^{(4)} - \hat{V}(s_i))^2 - \frac{s_{i,4}^2}{K}\right]$
- **Bayes 可預測變異解釋率**：$R^2_{\text{Bayes}}(\hat{V}) = 1 - \widehat{\text{Bias}^2}(\hat{V}) / \widehat{\operatorname{Var}}(V^\pi(s_4))$

同時以 5-fold 折外校準報告兩種 $\hat{V}$：(a) **單位斜率**（僅配適常數截距 $\mu_0 - C(s)$，對應引擎真實語義）；(b) **仿射校準**（$a - b \cdot C(s)$，排除有限步長 $T$ 縮放）。主報表以 $T = 24$ 為主，$T = 16, 32$ 作步長敏感度核對；所有指標附 10,000 次盤面層級 bootstrap 95% CI。

---

## 2. 結構特徵殘差審計（尋找 `net.bin` 的盲點）

以 5-fold 交叉驗證（Ridge + 非線性樹模型）將真實可約殘差 $r_i = \bar{D}_i^{(4)} - \hat{V}_{\text{net}}(s_i)$ 對 24 個可解釋幾何／袋序特徵回歸（包含 `cells`、`max_h`、`bumpiness`、`enclosed_gaps`、`row_trans`、`col_trans`、前四洞各別埋格數 `cov_0..3`、洞間距 `h01..23`、邊緣洞、手牌與剩餘袋特徵、以及 `v_flux / v_leaf_delta / v_net_delta` 權重比），計算折外可解釋之 $\Delta\text{Bias}^2$，並人工檢視殘差最大的極端盤面。

---

## 3. 預先登記之規模、猜測與反證條件

- **盲測規模**：全新 50 顆 OS 亂數種子（`blind_seeds_50.txt`）由 `wide_v2_48_net` 實打收集約 `N ≈ 500–600` 個獨立中局盤面，每盤 `K = 32` 條配對未來（`H4` + `H9`），總續打步數約 `1.0M–1.2M` 鎖。
- **事前猜測**（於產生盲測資料前登記）：
  1. 在 `T = 24` 下，`flux + leaf + net` 的總預測 MSE 約 `0.40–0.65 行²`，其中 **不可約未來雜訊佔 > 80%**，可約 Bayes 偏差 $\widehat{\text{Bias}^2}_{\text{net}}$ 約在 `0.015–0.045 行²`（`RMSE ≈ 0.12–0.21 行`），對應 $R^2_{\text{Bayes}} \approx 0.88–0.96$。
  2. **第 5–9 洞盲窗變異** $\widehat{\sigma^2}_{\text{h5-9}}$ 在 `T = 24` 下為正但較小（約 `0.01–0.04 行²`），且隨 $T$ 增長（`16 → 24 → 32`）單調上升。
  3. **結構殘差審計**：手牌／多洞跨列幾何特徵在折外最多能再解釋 `5–20%` 的剩餘可約偏差；若能解釋超過 `25%` 且 $\widehat{\text{Bias}^2}_{\text{net}} > 0.03$，即指向具體可突破 `183.6` 的新架構／特徵方向；反之若 $\widehat{\text{Bias}^2}_{\text{net}} < 0.01$（$R^2_{\text{Bayes}} > 0.97$），則強烈支持 `leaf + net` 已貼近 4 洞馬可夫狀態的 Bayes 估值上限。
