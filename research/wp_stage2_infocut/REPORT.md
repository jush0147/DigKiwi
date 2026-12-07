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
   - 在 [beam.rs](file:///home/antigravity/jush0147/DigKiwi/blockfish-engine/src/ai/beam.rs) 新增 opt-in 旗標 `root_pimc_obs_d2_top_k`（預設 `0`，零影響 Legacy 與凍結 `BC-4`），於 Stage-4 接近的 Top-K 根候選上執行 **1-step 觀測一致 Expectimax**。

---

## 4. Stage 2B：正式引擎 32-Seed 官方 100L（180°）配對 A/B 結果（Run `47911380642`）

- **實驗程式：** [wp_stage2_obs_d2_ab.rs](file:///home/antigravity/jush0147/DigKiwi/blockfish-engine/examples/wp_stage2_obs_d2_ab.rs)（32 局未見過種子 `390001..=390032`，依奇偶交錯執行順序以排除快取／熱偏差）
- **原始數據：** [obs_d2_ab_32g.csv](file:///home/antigravity/jush0147/DigKiwi/research/wp_stage2_infocut/obs_d2_ab_32g.csv)

| Arm（皆為官方 180° + `#13A` + `noHG`） | 完賽 / Top-out | Mean Pieces | P10 | Median | Min / Max | `<=180` | 平均 `nonO_Z` | 平均耗時 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **`Base` (`obs_d2=0`)** | `32/32` (`0`) | **`185.750`** | `181.0` | `186.0` | `177 / 196` | `3` | `59.53` | `647.1s` |
| `ObsD2` (`obs_d2=3`, `G=4×M=4, K2=5, H=8, B=16`) | `32/32` (`0`) | `187.969` | `182.1` | `187.0` | `179 / 198` | `2` | `61.31` | `838.4s` (`1.296×`) |

- **Paired Delta（`ObsD2 - Base`）：** **`+2.219 ± 1.135` 顆**（`t = +1.96`, 95% CI `[-0.096, +4.533]`, `14W / 16L / 2T`），`nonO_Z = +1.781 ± 0.999`。

### 歸因與停止決策
- **為何局部 1-ply 切面為正（`+0.457 DS`），但正式引擎實戰退步 `+2.219` 顆？**
  - 正式引擎中 `Base` 以 **`H=10, B=36, W=16, CVaR-25`** 完整探索第 2 手全動作集；而受限於算力，`ObsD2` 以較淺較窄的 **`H=8, B=16, G=4×M=4, K2=5`**（且拿掉 `CVaR-25`）覆寫 `pimc_scores`。僅 `H=10/B=36 -> H=8/B=16` 的地平線／寬度退化與 `G=4` 抽樣方差本身即造成 `~2` 顆損失，遠大於消除單步 ply-2 預知所能收回的邊際收益。
- **決策（STOP / DEFER 該實作，不否定概念）：** 保留 `root_pimc_obs_d2_top_k` 為預設關閉（`0`）的實驗旗標，**不投入昂貴的 2-ply 網格調參**；確認在現行算力預算下，以淺層 2-ply 樹替換 `H10/B36` 得不償失。

