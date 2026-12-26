# `wide_v2_48_net` 深度 10 競爭候選終點之成對估值誤差分解（#188 續篇）— 研究計畫

- **研究者**：Neon (`agent:neon`)
- **分支**：`research/neon/sibling-pair-decomp`
- **基準 commit**：`aa5d0274`（`origin/main`）
- **研究動機**：
  - 在 #188 中，我們量得 `wide_v2_48_net` 在真實中局（`depth = 0`）獨立盤面上的無偏可約 Bayes 偏差平方為 $\widehat{\text{Bias}^2}(\text{flux+leaf+net}) = 0.1052\,[0.0807, 0.1325]\text{ 行}^2$（$R^2_{\text{Bayes}} = 84.7\%$）。
  - Opus 在 #188 留言指出關鍵缺口：**真正決定選手選招的，不是跨局獨立盤面的絕對估值誤差，而是「同一次搜尋中、深度 10 處兩個競爭首手的候選終點 $(s_A, s_B)$ 之評分差 $\Delta \hat{V} = \hat{V}(s_A) - \hat{V}(s_B)$ 到底錯了多少」**。
  - 若同根兄弟終點 $(s_A, s_B)$ 的絕對偏差呈高度正相關（$\rho_{\text{err}} > 0$，參見 #156），則絕對誤差 $0.105\text{ 行}^2$ 會在相減時大量抵消，導致成對偏差遠小於 $2 \times 0.105 = 0.210\text{ 行}^2$；反之若抵消有限（尤其跨挖行數 $d_A \neq d_B$ 時），則 `net.bin` 在深度 10 處仍存在可觀的成對排序誤差。

---

## 1. 實驗設計：真實 `depth = 10` 頭號競爭對 $(s_A, s_B)$

1. **對局收集**：在全新 40 顆 OS 亂數種子（`blind_seeds_40.txt`，與 #180、#188 及所有既有種子完全互斥）上以 `wide_v2_48_net` 實打完整 100L。
2. **深度 10 競爭對抽樣**：每局在 `rem ∈ [25, 85]`、`lock > 0` 且 `lock % 8 == 0` 時，以與 `kite.rs` 完全相同的搜尋規格（`w = 768` 共享前綴 → `world 0` 寬度 `width = 256` 延伸至 `depth = 10` → 截斷至 `FINAL = 64` 並以 `flux + leaf + net` 重排），從最終層抽出：
   - $s_A$：`layer[0]`（`net` 排序第一名終點，根集合 $r_A$，已挖行數 $d_A$）；
   - $s_B$：第一個與 $r_A$ **完全不相交**（`roots & r_A == 0`）的終點（即 `world 0` 中與冠軍首手競爭的次佳首手最佳終點，已挖行數 $d_B$）。
   - 同時記錄三階段估值器在深度 10 處的成對預測優勢（正值表示看好 $s_A$ 勝 $s_B$，單位：行）：
     $$\Delta \hat{V}_m = (d_A - d_B) - \bigl(C_m(s_A) - C_m(s_B)\bigr), \qquad m \in \{\text{flux},\;\text{flux+leaf},\;\text{flux+leaf+net}\}$$
3. **CRN 配對未來續打**：對每組 $(s_A, s_B)$，由 `world 0` 的剩餘袋 `world.bag` 與底層垃圾洞序列 `H[0..]`（固定 `world 0` 在 `depth = 10` 前的可見／已抽洞，後續洞依 Jstris 權重重抽）生成 `K = 32` 條**完全共用的未來片序與垃圾洞**。以強位元板續打器 $\pi$（同 #188：嚴格 Next-5、`depth = 6`、`w = 128`、`v2_landings`、`flux + leaf + net(FINAL=32)`）從 $s_A$ 與 $s_B$ 各續打 `T = 24` 鎖（同時記錄 `T = 16` 核對），得總挖行數：
   $$Y_{A,k} = d_A + D_T(s_A; Q_k, H_k[d_A..]), \qquad Y_{B,k} = d_B + D_T(s_B; Q_k, H_k[d_B..])$$
   $$\Delta Y_k = Y_{A,k} - Y_{B,k}$$

---

## 2. 精確無偏 U-統計量與核心指標（全部附 10,000 次 bootstrap 95% CI）

1. **成對訊號變異數**：$\widehat{\operatorname{Var}}(\Delta V^\pi) = \operatorname{Var}_i(\overline{\Delta Y}_i) - \overline{s_\Delta^2}/K$
2. **成對無偏可約偏差平方**（無自由參數，因兩端共用截距 $\mu_0$ 自動消去！）：
   $$\widehat{\text{Bias}^2}(\Delta \hat{V}_m) = \frac{1}{N}\sum_{i=1}^N \left[(\overline{\Delta Y}_i - \Delta \hat{V}_{m,i})^2 - \frac{s_{\Delta,i}^2}{K}\right]$$
3. **個體（深度 10 終點）無偏可約偏差平方** $\widehat{\text{Bias}^2}_{\text{indiv}}(m)$ 與**精確兄弟誤差相關係數**：
   $$\widehat{\rho}_{\text{err}}(m) = 1 - \frac{\widehat{\text{Bias}^2}(\Delta \hat{V}_m)}{2\,\widehat{\text{Bias}^2}_{\text{indiv}}(m)}$$
4. **成對解釋率**：$R^2_{\text{pair}}(m) = 1 - \widehat{\text{Bias}^2}(\Delta \hat{V}_m) / \widehat{\operatorname{Var}}(\Delta V^\pi)$（亦報告 MSE skill 基準對零預測 $\mathbb{E}[\Delta Y^2] - \overline{s_\Delta^2}/K$）。
5. **分層分析**：
   - **同挖行兄弟 (`d_A == d_B`) vs 跨挖行兄弟 (`d_A != d_B`)**；
   - **極近競爭對 (`ΔV_net < 0.25` 行) vs 明確領先對 (`ΔV_net >= 0.25` 行)**；
   - **決策勝率與實際平均優勢**：比較 `flux`、`flux+leaf`、`flux+leaf+net` 在同一批競爭對中各自選中的首手，其真實 CRN 平均優勢 $\mathbb{E}[\Delta Y_{\text{chosen}}]$；
   - **重檢 #188 權重假說**：在深度 10 競爭對上，折外調整 `(w_flux, w_leaf_d, w_net_d)` 是否同樣指出 `w_net_d > 1.0` 並降低成對 $\widehat{\text{Bias}^2}(\Delta \hat{V})$。

---

## 3. 事前猜測（凍結前登記）

1. 在深度 10 競爭對上，`flux+leaf+net` 的兄弟誤差相關係數 $\widehat{\rho}_{\text{err}}$ 約為 **`+0.35` 至 `+0.65`**（同挖行對顯著高於跨挖行對），使得成對 $\widehat{\text{Bias}^2}(\Delta \hat{V}_{\text{net}})$ 明顯小於獨立雙倍 $2 \times 0.105 = 0.210$，預估落在 **`0.06` 至 `0.13 行²`**（成對 RMSE `0.24–0.36 行`）。
2. 在真實競爭對上，`flux+leaf+net` 選出的 $s_A$ 相較於 `flux+leaf` 應仍有顯著正優勢（因 `net` 專門負責最後 `FINAL = 64` 的成對重排）。
3. 跨挖行對（`d_A != d_B`）的成對偏差大於同挖行對（`d_A == d_B`），因為盤面高度與洞偏移不同會削弱共模誤差抵消。
