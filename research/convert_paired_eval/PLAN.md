# 事前凍結計畫：原版 Wide vs V2 Wide vs Convert 5,000 局配對盲測（15,000 局）

## 1. 實驗目的與三大核心假設

本實驗在完全一致、離線、純 CPU、嚴格 Next-5 的共同修正版模擬環境（`block-stacker` Jstris 100L Cheese Race 規則，`jstris_first_bag = true`，`bound = None` 無停損）下，使用 5,000 個全新隨機種子進行三策略無條件配對測試（共 15,000 局完整完賽），回答三個事前凍結的核心問題：

1. **V2 修正的實戰淨效應（`wide_v2` vs `wide_v0`）**：確認 Neon V2（修正六行壓縮盤面高於視窗踢牆順位與水平 `I` 方塊 `y = 5` 盲區）對整體平均表現、完整分布與極端左尾（低顆數）成績的實際影響。
2. **Convert 的尾端形狀假設（`convert` vs `wide_v2` 與 `wide_v0`）**：檢驗 Convert 是否在平均完賽顆數近似不變的前提下，**真正改善右尾／左尾形狀**（而非僅僅是整體分布平移或小樣本雜訊）。
3. **有限實戰場次之極端成績潛力**：量化各策略在有限實戰場次（例如 100、500、1,000、5,000 場）內命中 `≤175 / ≤170 / ≤165 / ≤161` 顆的機率與預期最佳成績。

## 2. 凍結策略版本

| 策略代碼 | 來源分支與提交 | 實作定義 |
| :--- | :--- | :--- |
| `wide_v0` | `research/kiwi-tail-value` (`b3418ba7`) | 原版 Wide（`legacy-v0-landings`，與 `b3418ba7` 逐手位元一致） |
| `wide_v2` | `research/reach-value-independent-audit` (`9b3069d`) | 套用 Neon V2 零偽陽性 `landings()` 修正之 Wide |
| `convert` | `research/kiwi-convert-v2` (`bcabc724`) | 基於 V2 Wide 之 Convert 雙續局門檻換手策略（未啟用 Ledge） |

## 3. 抽樣與排除規範

- 使用 `secrets.token_hex(32)` 產生 256-bit OS 隨機金鑰，以 `SHAKE256("digkiwi-paired-3p-convert-v1/" || key)` 展開 5,000 個不重複 `u64` 種子，拆分為 20 個分片（每片 250 種子 × 3 策略 = 750 局）。
- **嚴格排除全儲存庫既有開發與測試種子**：執行 `research/paired_diagnostics/corpus.py::check_fresh`（排除 `paired_eval` 5,000 種子、`bounded`、`release_02`、`cpu_slack`、`tail_value`、`pivotal`、`flux` 3,355 萬搜尋種子），並額外排除 `reach` (144)、`reach/wide` (48)、`ledge` (60)、`convert` (96)。
- **事前凍結順序**：先提交本計畫、runner、分析腳本與 GHA workflow；再於獨立 commit 提交 `draw.json` 觸發 GitHub Actions 平行運算。

## 4. 事前凍結統計與解讀原則

1. **主要指標**：
   - 平均完賽顆數、標準差、偏度、完整分位數（P01, P05, P10, P25, P50, P75, P90, P95, P99）、最佳成績（最少顆數）、完賽率。
   - 第 161 顆時挖掘進度（`digs_at_161`，若 ≤161 顆完賽則計 100）之均值與 `≥90 / ≥92 / ≥94 / ≥96` 行頻率。
   - 完賽顆數 `≤161 / ≤165 / ≤170 / ≤175` 命中率（含 0 命中時單側 95% Clopper-Pearson 上限 `1 - 0.05^(1/N)`）。
   - CPU 成本（每局 CPU 秒數均值與比值、單步延遲 P50/P95/P99/Max）與 Convert 換手統計。
2. **配對統計檢定與 95% 信賴區間**：
   - 連續配對差（顆數、`digs_at_161`）：配對 t 檢定、Wilcoxon signed-rank 檢定、10,000 次配對整局 bootstrap 95% CI。
   - 二元門檻配對差（`≤175`, `≤170`, `≤165`, `≤161`, `digs_at_161 ≥ 90/92/94/96`）：精確雙尾 McNemar 檢定與配對 bootstrap 95% CI。
3. **區分「整體分布平移」與「真正尾端形狀改善」**：
   - 計算各分位數差（Quantile Treatment Effect, QTE：`P01, P05, P10, P25, P50, P75, P90, P95, P99`），檢視尾端改善是否顯著大於中位數/均值平移（例如 `(Q_05(B) - Q_05(A)) - (Q_50(B) - Q_50(A))` 及其配對 bootstrap 95% CI）。
   - 計算**位置校正後尾端檢定（Location-Shifted Tail Test）**：將策略 B 的分布扣除其相對於策略 A 的均值差（`pieces_B - mean(pieces_B - pieces_A)`）後，比較極端左尾命中率與條件尾端超額（Expected Shortfall / CVaR at 1%, 5%, 10%），以區分純平移 vs 真正變肥/變長的好尾端。
   - **明確禁止不當推論**：絕不將代理指標（如 `digs_at_161 ≥ 90` 或 `≤175`）的提升直接解讀為 `≤161` 顆完賽成功率的提升。
4. **有限實戰場次極端潛力**：
   - 依實測經驗分布，計算在 `K ∈ {50, 100, 500, 1000, 5000}` 場獨立開局內至少命中一次 `≤175 / ≤170 / ≤165 / ≤161` 之機率 `1 - (1 - p)^K` 與預期最佳成績 `E[min_{1..K} X_i]`。
