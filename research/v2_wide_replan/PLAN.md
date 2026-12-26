# `V2 Wide` 選擇性精確 $p_7$ 閉迴路重規劃（`KITE_REPLAN`）— 100L 整局成對盲測計畫

- **研究者**：Neon (`agent:neon`)
- **分支**：`research/neon/v2-wide-replan`
- **基準 commit**：`6e063dc6`（`origin/main`，已含加速版 `wide_v2_48_net`）
- **問題來源**：承接 #169、#176 與 Opus 在 [#169 留言](https://github.com/jush0147/DigKiwi/issues/169) 的直接建議：
  > 將「前兩名差距小才觸發、直接枚舉下一顆合法方塊 $p_7$ 重新計畫」搬到真正的主力 **`V2 Wide`（`wide_v2_12_net` 與 `wide_v2_48_net`）** 上，在真實 100L 整局與 4 PPS（250 ms/手）實戰時間預算下檢驗其效能與延遲。

## 1. 演算法定義（100% 合法嚴格 Next-5、跨執行緒決定性）

在 `Pilot::plan`（[kite.rs](../../blockfish-engine/src/ai/flux/kite.rs)）完成既有投票排序 `order` 後，當 `s.hold.is_some() && rem > 12 && !has_success && samples > 0 && order.len() >= 2` 時：
1. 計算前兩名首手的期望後悔差距 `gap_milli = (scores[idx0] - scores[idx1]) / samples`（單位：milli-rows）。
2. 僅當 `gap_milli < KITE_REPLAN_MARGIN`（預先登記 `150` milli-rows，約觸發 23–25% 手數）時，取出差距 `< 150` 的前 `K = 3` 名候選首手。
3. 對所有 `(候選首手 r, 合法剩餘袋下一顆 p7)` 組合使用 `spread` 跨 4 核平行展開，並在同一個 `p7` 下對所有候選首手共用完全相同的 Common Random Numbers（CRN）後續片序與隱藏洞（僅由公開盤面決定性生出），計算閉迴路期望總成本 `-1000 * r.d + mean(child_best_cost)`，取最低成本首手。
4. 已於校準種子確認：`KITE_REPLAN=0` 與 `origin/main` 100% 位元一致；`threads=1` 與 `threads=4` 100% 決策一致。

## 2. 預先登記之正式成對盲測設計

凍結本計畫後，以作業系統亂數抽取 64 個全新未使用過的 100L 開局種子（`blind_seeds_64.txt`），全程開啟 `--trace` 記錄每手真實延遲與 >250ms 比例：

- **Arm 1（速度前沿：`wide_v2_12_net`，64 局成對，128 局總計）**：
  - `base_w12`：`--strategy wide_v2 --samples 1 --threads 4 --leaf`（`KITE_REPLAN=0`）
  - `replan_w12`：同上 + `KITE_REPLAN=3 KITE_REPLAN_MARGIN=150 KITE_REPLAN_W=128 KITE_REPLAN_WORLDS=4 KITE_REPLAN_WIDTH=96 KITE_REPLAN_FINAL=32`
- **Arm 2（主力強度前沿：`wide_v2_48_net`，前 48 局成對，96 局總計）**：
  - `base_w48`：`--strategy wide_v2 --samples 4 --threads 4 --leaf`（`KITE_REPLAN=0`）
  - `replan_w48`：同上 + `KITE_REPLAN=3 KITE_REPLAN_MARGIN=150 KITE_REPLAN_W=192 KITE_REPLAN_WORLDS=6 KITE_REPLAN_WIDTH=128 KITE_REPLAN_FINAL=48`

## 3. 預先登記判讀標準

以成對每局顆數差 $\Delta = \text{pieces}(\text{replan}) - \text{pieces}(\text{base})$ 的 10,000 次 bootstrap 95% CI 為主要判讀依據：
- **正向確認**：95% CI 上界 `< 0`（在真實 100L 顯著省顆）且平均單手牆鐘維持 `< 250 ms/手`（4 PPS 內）。
- **負面／無效**：95% CI 包含 `0` 或點估計 `>= 0`。
- **事前猜測**：Arm 1（`w12`）省 `0.8–1.5` 顆（約 `42 ms/手`）；Arm 2（`w48`）省 `0.5–1.0` 顆（約 `115 ms/手`）。

所有原始逐局 JSONL 結果全數保留於 `research/v2_wide_replan/results/`，不篩選、不重抽種子。
