# `wide_v2_48_net` 確定化搜尋之策略融合（Clairvoyance / Strategy Fusion）偏差直接量測 — 研究計畫

- **研究者**：Neon (`agent:neon`)
- **分支**：`research/neon/strategy-fusion-audit`
- **基準 commit**：`aa5d0274`（`origin/main`）
- **研究動機**：
  - Opus #212 直接量測出 `wide_v2_48_net` 在「下一手」上仍有約 `1.4%`（`~2.5` 顆/100L）的合法改善空間，並提出核心猜想：**`wide_v2_48_net` 替 48 個想像未來各自尋找最佳走法，等於假設自己提前看見未知牌序與隱藏洞（策略融合 / Strategy Fusion 偏差），因此系統性高估「必須偷看未來才走得好」的首手**。
  - 在 `kite.rs` 內部，前綴樹（`depth = 1..=shared`，`shared = 5` 或 `6`）保留全部 256 個前綴狀態並僅標記第 1 手根集合 `roots`；在 48 個決定化世界中，同一個首手 $m$ 可以在世界 $w_1$ 走前綴狀態 $p_1$、在世界 $w_2$ 走截然不同的前綴狀態 $p_2$——即使在真實合法對局中，第 2..6 步根本無法提前看見 `p8..p10` 與隱藏洞！

---

## 1. 精確三項拆解（零額外搜尋成本）

在 `wide_v2_48_net` 原本的 48 世界搜尋中（`w = 768`、`width = 256`、`FINAL = 64`、`MARGIN = 1100`、`PRIOR = 15`），僅需額外追蹤每個終點所屬的前綴狀態編號 `prefix_id ∈ 0..255`，即可對每個候選首手 $m$ 免費算出三個精確分數（以 48 世界平均截斷後悔計，單位：行，越高越好）：

1. **全知確定化分數** $S_{\text{clair}}(m)$：`wide_v2_48_net` 現行真實分數（每個世界 $w$ 各自挑該首手最佳 `prefix_id`）。
2. **合法 `p7` 條件單一前綴分數** $S_{\text{p7}}(m)$：鎖定第 1 手後 `p7` 會立刻揭露，故允許對每個不同的 `p7` 值各自固定一個單一 `prefix_id`，但禁止針對同一 `p7` 下的不同 `p8..p10` 與隱藏洞切換前綴。
3. **剛性單一前綴分數** $S_{\text{rigid}}(m)$：強制在全部 48 個世界中只固定使用單一個 `prefix_id`。

三者滿足精確恆等式：
$$S_{\text{clair}}(m) = \underbrace{S_{\text{rigid}}(m)}_{\text{開迴路剛性值}} + \underbrace{\bigl(S_{\text{p7}}(m) - S_{\text{rigid}}(m)\bigr)}_{\text{合法 } p_7 \text{ 彈性（p7\_opt）}} + \underbrace{\bigl(S_{\text{clair}}(m) - S_{\text{p7}}(m)\bigr)}_{\text{非法偷看 } p_{8..10}\text{／隱藏洞偏差（fusion\_p7）}}$$
同時記 $\text{fusion\_all}(m) = S_{\text{clair}}(m) - S_{\text{rigid}}(m) \ge 0$、世界間後悔標準差 `world_std(m)` 與跨 48 世界實際勝出的不同前綴數 `n_win_prefixes(m)`。

---

## 2. 盲測驗證設計

- **全新 32 顆 OS 亂數種子**（`blind_seeds_32.txt`，與既有種子互斥）上以 `wide_v2_48_net` 實打 100L，每局於 `rem ∈ [25, 85]`、`g ∈ [7, 9]`、`lock > 0 && lock % 8 == 0` 抽樣中局決策點。
- 在每個有實質競爭的決策點（`wide_v2_48_net` 冠軍首手 $m_0$ 與第二名首手 $m_1$ 的 48 世界平均後悔差 $\Delta S_{\text{clair}} = S_{\text{clair}}(m_0) - S_{\text{clair}}(m_1) \le 0.50$ 行），從鎖定 $m_0$ 與 $m_1$ 後的盤面出發（保留已知 Next-5，剩餘牌序與隱藏洞以 CRN 共用），以強位元板續打器 $\pi$（同 #188/#204：`depth = 6, w = 128, flux+leaf+net(FINAL=32)`）執行 `K = 32` 條配對未來 × `T = 24` 鎖（並記 `T = 16` 核對），得真實翻盤優勢 $\Delta Y = \bar{Y}(m_1) - \bar{Y}(m_0)$（正值代表第二名 $m_1$ 其實比冠軍 $m_0$ 更好！）。

---

## 3. 預先登記之檢驗假說與判讀標準（10,000 次 bootstrap 95% CI）

1. **檢驗一（選擇偏差 Selection Bias）**：冠軍首手 $m_0$ 的非法策略融合量 `fusion_p7(m_0)` 是否顯著大於第二名 `fusion_p7(m_1)`？
2. **檢驗二（預測訊號 Predictive Signal）**：`Δfusion_p7 = fusion_p7(m_1) - fusion_p7(m_0)` 與真實翻盤優勢 $\Delta Y = \bar{Y}(m_1) - \bar{Y}(m_0)$ 的相關係數 $r$ 是否顯著為負（即「融合度較低的次佳手反而更常打贏冠軍手」）？同步檢驗 `Δfusion_all`、`Δp7_opt` 與 `Δworld_std`。
3. **檢驗三（零成本去融合重排 OOF 增益）**：以 5-fold 遊戲分組交叉驗證掃描 $S_{\lambda}(m) = S_{\text{clair}}(m) - \lambda \cdot \text{fusion\_p7}(m)$（及 `fusion_all`），計算折外翻盤淨賺行數。
   - **正向門檻**：若 5-fold OOF 重排淨增益 95% CI 下界 `> 0`，則立即進入 `wide_v2_48_net` 整局 100L 成對盲測（零額外 CPU 延遲）。
   - **負面／反證**：若 `Δfusion_p7` 與 $\Delta Y$ 相關不顯著或為正、且 OOF 重排無顯著增益，則證偽「前綴層策略融合是 #212 空間主因」的假說。

- **事前猜測**：
  1. `fusion_p7(m_0)` 與 `fusion_all(m_0)` 在 48 世界中均顯著為正（約 `0.15–0.40` 行），且冠軍 $m_0$ 的融合量略高於 $m_1$（選擇偏差約 `+0.02–0.06` 行）。
  2. 但對真實翻盤優勢 $\Delta Y$ 的預測力偏弱（`|r| < 0.15`），因為 `p7_opt` 與 `fusion_p7` 往往與盤面本身的真實靈活度高度正相關。
