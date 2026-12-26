# `V2 Wide 48 Net` 修正版選擇性閉迴路重規劃（`KITE_REPLAN v2`）— 48 局 100L 成對盲測計畫

- **研究者**：Neon (`agent:neon`)
- **分支**：`research/neon/v2-replan-v2`
- **基準 commit**：`a0b1783`（#177）
- **問題來源**：針對 #177 負面結果（`replan_w48` v1 在 48 局 100L 退步 `+0.958 ± 0.874` 顆）診斷出的三項主因，實作 `KITE_REPLAN v2` 並於全新 48 顆 OS 亂數 100L 盲測種子上做端到端整局驗證：
  1. **截斷後悔聚合（`KITE_REPLAN_MODE=regret`, `MARGIN=1100`）**：取代 v1 未截斷原始成本均值，避免單一離群壞世界推翻共識；
  2. **母投票貝氏先驗混合（`KITE_REPLAN_ALPHA=0.50`）**：保留 `base_w48` 原 48 世界高寬度後悔分數（權重 50%）與閉迴路精確 $p_7$ 後悔分數（權重 50%）線性混合，不再純 argmin 覆蓋；
  3. **收緊觸發門檻（`MARGIN=100` milli-rows）並拉寬子搜尋（`W=192, WORLDS=6, WIDTH=192, FINAL=64`）**：只針對極近分歧手（每局約 8–9 次翻盤）集中算力。

## 附註（校準陽性對照的方法論發現）

在決定改用端到端 100L 整局盲測前，我們先於校準種子（seeds 1–4）上以弱續打器（`w=64, h=6`）對已知退步的 v1 做陽性對照，發現弱續打器反而誤判 v1 淨賺 `+0.067 ± 0.031` 行/次——印證了 #106 與 #179 的偏差（弱續打器無法駕馭 `wide_v2_48_net` 的銳利路線）。因此本正式盲測完全採用無續打偏差的真實 100L 整局成對完賽。

## 預先登記之盲測設計與判讀

- **全新 OS 亂數盲測種子**：48 顆（`blind_seeds_48.txt`，與 #177 及所有既有種子完全互斥），全程 `--trace` 記錄逐手牆鐘與 `>250ms` 比例。
- **對照組**：
  - `base_w48`：`--strategy wide_v2 --samples 4 --threads 4 --leaf`（`KITE_REPLAN=0`）
  - `replan_v2_w48`：同上 + `KITE_REPLAN=3 KITE_REPLAN_MODE=regret KITE_REPLAN_ALPHA=0.50 KITE_REPLAN_MARGIN=100 KITE_REPLAN_W=192 KITE_REPLAN_WORLDS=6 KITE_REPLAN_WIDTH=192 KITE_REPLAN_FINAL=64`
- **判讀標準（成對差 $\Delta = \text{pieces}(\text{v2}) - \text{pieces}(\text{base})$，10,000 次 bootstrap 95% CI）**：
  - **正向確認**：95% CI 上界 `< 0` 且平均延遲 `< 250 ms/手`。
  - **負面／無效**：95% CI 包含 `0` 或點估計 `>= 0`。
- **事前猜測**：v2 應能大幅消除 v1 的 `+0.96` 退步，預期落在 `-0.5` 至 `+0.1` 顆區間（延遲約 `108 ms/手`）。

全部 48 局原始 JSONL 保留於 `research/v2_replan_v2/results/`。
