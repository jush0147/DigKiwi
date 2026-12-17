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
| 數學不等式健全性 | 2 層（$Q_{\text{legal}} \le Q_{\text{pimc}}$）：**`769/769`**；完整 3 層（$Q_{\text{blind}} \le Q_{\text{legal}} \le Q_{\text{pimc}}$）：**`148/769`**（僅 `refill==0` 子集） | 已修正初版措辭，完整三層僅涵蓋 `148` 個無補行根動作 |
| 1 步觀測適應價值（$Q_{\text{legal}} - Q_{\text{blind}}$，`n=148`） | **`+0.1088` DS / 12 鎖** | 僅在 `refill==0` 子集上量測 |
| PIMC 預知膨脹（$Q_{\text{pimc}} - Q_{\text{legal}}$，`n=769`） | **`+0.1859` DS / 12 鎖** | 受限於未加權 `bag_bits` 觀測抽樣（見 §5） |
| 策略融合排序翻轉率（1-ply Mean DS 代理指標） | `20 / 128` (`15.6%`) | `11` 正 / `4` 負 / `5` 平 |
| 翻轉狀態之 Fresh-64 1-ply 續局差（條件） | `+0.4570 ± 0.2531` DS / 12 鎖（`t = +1.81`） | 註：Fresh-CV 執行 1-ply BC-4，非實際觀測一致第 2 手策略（見 §5） |
| 全體 128 狀態之 Fresh-64 1-ply 續局差（無條件） | `+0.0714 ± 0.0414` DS / 12 鎖（`t = +1.72`） | 同上，僅為局部代理指標 |
| 嚴格門檻目標 `Pr(ds >= 8 / 12 鎖)` 翻轉數 | `0 / 128`（膨脹 `+0.0007`） | 固定局部代理門檻且 1-ply 弱續局落於地板區 |

### 分區段細目（Mean DS 翻轉）
- `rem_g ~ 60`（`N=32`）：`9` 次翻轉，`6/9` 正，平均 `+0.637` DS
- `rem_g ~ 40`（`N=32`）：`2` 次翻轉，`0/2` 正，平均 `-0.789` DS
- `rem_g ~ 25`（`N=32`）：`2` 次翻轉，`1/2` 正，平均 `+0.914` DS
- `rem_g ~ 15`（`N=32`）：`7` 次翻轉，`4/7` 正，平均 `+0.451` DS

---

## 3. 階段 2B：正式引擎 32-Seed 官方 100L（180°）配對 A/B 結果（Run `47911380642`）

- **實驗程式：** [wp_stage2_obs_d2_ab.rs](file:///home/antigravity/jush0147/DigKiwi/blockfish-engine/examples/wp_stage2_obs_d2_ab.rs)（32 局未見過種子 `390001..=390032`，依奇偶交錯執行順序以排除快取／熱偏差）
- **原始數據：** [obs_d2_ab_32g.csv](file:///home/antigravity/jush0147/DigKiwi/research/wp_stage2_infocut/obs_d2_ab_32g.csv)

| Arm（皆為官方 180° + `#13A` + `noHG`） | 完賽 / Top-out | Mean Pieces | P10 | Median | Min / Max | `<=180` | 平均 `nonO_Z` | 平均耗時 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **`Base` (`obs_d2=0`)** | `32/32` (`0`) | **`185.750`** | `181.0` | `186.0` | `177 / 196` | `3` | `59.53` | `647.1s` |
| `ObsD2` (`obs_d2=3`, `G=4×M=4, K2=5, H=8, B=16`) | `32/32` (`0`) | `187.969` | `182.1` | `187.0` | `179 / 198` | `2` | `61.31` | `838.4s` (`1.296×`) |

- **Paired Delta（`ObsD2 - Base`）：** **`+2.219 ± 1.135` 顆**（`t = +1.96`, 95% CI `[-0.096, +4.533]`, `14W / 16L / 2T`），`nonO_Z = +1.781 ± 0.999`。

---

## 4. 獨立程式碼審查修正與結論降級（2026-12-07）

獨立核對 [wp_stage2_infocut.rs](file:///home/antigravity/jush0147/DigKiwi/blockfish-engine/examples/wp_stage2_infocut.rs) 確認以下 4 項實作限制，**撤回先前「無混淆因子策略融合正面見證」之過度表述**：
1. **觀測分布偏差：** `bag_bits[g % bag_bits.len()]` 依升序片種索引循環取樣、未隨機化亦未加權，當 `bag_bits.len()` 非 `g_obs=8` 因數時會過度加權低索引片種（如 `I, O, T`）。
2. **Fresh-CV 策略不一致：** `eval_fresh` 於 `a_1` 後執行一般 1-ply BC-4 續局，而非實際執行「依觀測 `O` 選擇第 2 手」的策略，因此量到的是 1-ply 代理續局差，非觀測一致 2-ply 策略的真實實現值。
3. **未對準真實 `161` 預算：** `MidgameState` 未記錄真實 `n` 與 `w = 61 - (n - g)`，入口採樣關閉了 `root_pimc`（僅 Stage 1），且門檻固定為 `8 DS / 12 鎖` 局部代理指標。
4. **三層比較覆蓋率：** 769 個根動作中僅 **`148/769`**（`refill == 0`）執行了完整三層（$Q_{\text{blind}} \le Q_{\text{legal}} \le Q_{\text{pimc}}$）比較，其餘 `621/769` 僅檢驗了二層（$Q_{\text{legal}} \le Q_{\text{pimc}}$）。

**修正後結論：**
- Stage 2 僅視為探索性局部代理測試，**不再作為「已證實策略融合主因」之依據**。
- Stage 2B 的 32 局正式引擎配對 A/B（`+2.219` 顆、`1.296×` 耗時）足以維持 **停止／暫緩 `ObsD2` 實作**（預設 `0`，不追加調參實驗），同時不否定觀測一致規劃的數學概念。


