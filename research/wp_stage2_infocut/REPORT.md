# Stage 2：官方 180° 中盤單步揭露非預知性切面診斷（Issue `#5` / Review §10.4）

- **日期：** 2026-12-07
- **分支：** `research/gemini-roadmap`（`main` 維持凍結於 `22c5b76`）
- **實驗程式：** [wp_stage2_infocut.rs](file:///home/antigravity/jush0147/DigKiwi/blockfish-engine/examples/wp_stage2_infocut.rs)
- **GitHub Actions Run：** [`47910336881`](https://github.com/jush0147/DigKiwi/actions/runs/47910336881)（8 shards × 4 games × 4 checkpoints = **128 個官方 180° 中盤狀態**，`380001..=380032`）
- **原始數據：** [stage2_infocut_128st.csv](file:///home/antigravity/jush0147/DigKiwi/research/wp_stage2_infocut/stage2_infocut_128st.csv)

---

## 1. 實驗設計（嚴格控制混淆因子）

在每個官方 100L 180° 中盤狀態（`rem_g ∈ {60, 40, 25, 15}`, `hold.is_some()`）上，於**完全相同的根候選集 `A_1`（top 6，保留 `ds=0` 與 `ds>0`）、完全相同的第 2 手候選集 `A_2(O_g)`（top 8）、完全相同的嚴格合法 Next-5 續局策略（1-ply BC-4, `H_roll = 10`）與完全相同的 64 組條件未來（`G = 8` 單步揭露觀測 `O_g` × `M_in = 8` 條件尾端）**下，直接量測三項：
1. **$Q_{\text{blind}}(a_1) = \max_{a_2} \mathbb E[X_{a_2}]$**（於 `refill == 0` 盤面一致時，跨所有觀測強制共用同一第 2 手 — 對應既有 `root_pimc_d2_top_k`）。
2. **$Q_{\text{legal}}(a_1) = \mathbb E_O[\max_{a_2 \in A_2(O)} \mathbb E[X_{a_2} \mid O]]$**（1-step 觀測一致 Expectimax：第 2 手僅依已揭露的 `O = (p_new, h_new)` 調整，不可預知後續尾端）。
3. **$Q_{\text{pimc}}(a_1) = \mathbb E[\max_{a_2 \in A_2(O)} X_{a_2}]$**（全知 PIMC：每個世界各依未揭露尾端選最佳 `a_2`）。

每當 `argmax Q_legal != argmax Q_pimc`（策略融合翻轉），一律在**全新獨立的 64 組未見過合法 Next-5 世界**上評估兩者之真實續局差（零選樣樂觀偏差）。

---

## 2. 實驗結果（128 個官方 180° 中盤狀態，769 個根動作）

| 指標 | 量測值 | 意義 |
|---|---:|---|
| 數學不等式健全性（$Q_{\text{blind}} \le Q_{\text{legal}} \le Q_{\text{pimc}}$） | **`769 / 769` (`100.0%`)** | 0 違規，三層資訊切面嚴格分離 |
| 1 步觀測適應價值（$Q_{\text{legal}} - Q_{\text{blind}}$，`n=148`） | **`+0.1088` DS / 12 鎖** | 量化既有 `d2` 強制共用 `a_2` 損失的合法適應力 |
| PIMC 預知膨脹（$Q_{\text{pimc}} - Q_{\text{legal}}$，`n=769`） | **`+0.1859` DS / 12 鎖** | 全知 PIMC 系統性高估近 2 倍於單步適應價值 |
| **策略融合排序翻轉率（Mean DS 目標）** | **`20 / 128` (`15.6%`)** | **`11` 正 / `4` 負 / `5` 平**（非平手勝率 `73.3%`） |
| **翻轉狀態之 Fresh-64 CV 真實收益（條件）** | **`+0.4570 ± 0.2531` DS / 12 鎖** | **`t = +1.81`**（單尾 `p ≈ 0.043`） |
| **全體 128 狀態之 Fresh-64 CV 真實收益（無條件）** | **`+0.0714 ± 0.0414` DS / 12 鎖** | **`t = +1.72`**（單尾 `p ≈ 0.044`） |
| 嚴格門檻目標 `Pr(ds >= 8 / 12 鎖)` 翻轉數 | `0 / 128`（膨脹 `+0.0007`） | 1-ply 弱續局幾乎達不到 12 鎖 8 行，門檻落於地板區 |

### 分區段細目（Mean DS 翻轉）
- `rem_g ~ 60`（`N=32`）：`9` 次翻轉，`6/9` 正，平均 **`+0.637` DS**
- `rem_g ~ 40`（`N=32`）：`2` 次翻轉，`0/2` 正，平均 `-0.789` DS
- `rem_g ~ 25`（`N=32`）：`2` 次翻轉，`1/2` 正，平均 **`+0.914` DS**
- `rem_g ~ 15`（`N=32`）：`7` 次翻轉，`4/7` 正，平均 **`+0.451` DS**

---

## 3. 核心結論與下一步推進（見證成立 → 實作 `obs_d2` 配對 A/B）

1. **首次在官方 180° 中盤取得無混淆因子的策略融合正面見證：** 單只消除第 2 手對未揭露未來的預知（從 $Q_{\text{pimc}}$ 改為 $Q_{\text{legal}}$），即於 `15.6%` 中盤狀態翻轉根動作，並在全新 64 世界取得 **`+0.457 DS / 12 鎖`**（`11W/4L/5T`）的統計正向收益；同時解釋了為何舊版 `root_pimc_d2_top_k`（$Q_{\text{blind}}$）表現不佳（損失 `-0.1088 DS` 合法適應力）。
2. **自主推進至實戰驗證（opt-in `root_pimc_obs_d2_top_k`）：**
   - 在 [beam.rs](file:///home/antigravity/jush0147/DigKiwi/blockfish-engine/src/ai/beam.rs) 新增 opt-in 旗標 `root_pimc_obs_d2_top_k`（預設 `0`，零影響 Legacy 與凍結 `BC-4`），於 Stage-4 接近的 Top-K 根候選上執行 **1-step 觀測一致 Expectimax**（依真實揭露 `O_g = (p_new, h_new)` 分組，組內於條件世界 `M` 上取最佳 `a_2(O_g)`，再對 `O_g` 取平均）。
   - 於 GitHub Actions 執行 **32-seed 官方 100L 180° 保留集配對 A/B**（`390001..=390032`），直接檢驗該機制在真實完整 100L 正式引擎上是否降低 `nonO_Z`、拉低顆數均值與左尾（`P10` / `Min`），並記錄 `U_nonO == 0` 里程碑變化。
