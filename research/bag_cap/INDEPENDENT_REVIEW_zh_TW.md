# Bag-Cap Bound 獨立對抗性審查報告

* **審查對象**：分支 `codex/bag-cap-bound`，固定提交 `aec483eb492ac35bf401b0ac5d348357b112db98`
* **審查範圍**：`README.md`、`PROOF_zh_TW.md`、`bound.rs`、`fragments.rs`、`tests.rs`、`bench.rs`、`case.py` 及核心 `blockfish-engine/src/decision.rs`
* **總體結論**：**未發現阻礙性的數學或實作缺陷（零誤殺安全性成立）**。所有公開基準與獨立對抗性測試均全數通過，**建議將 `Combo` 納入正式 Windows 部署候選**。

> **不可獨立驗證聲明**：1,696 局私人 Jstris 實戰原始日誌未納入本倉庫，因此 `README.md` 與 `local_*.csv` 中關於私人日誌之提前顆數（4.807 顆）、每局額外時間（3.72 ms）與節省比例（3.76%）**無法且未宣稱為已獨立驗證**。本報告僅對公開資料、數學證明、原始碼與獨立對抗性測試結果負責。

---

## 一、七項核心對抗性審查

### 1. 數學證明與合法未來／物理路徑涵蓋性
* **結論：通過。**
* 鬆弛鏈條（物理可達 ⊂ 重力支撐幾何 ⊂ Cap 投影 / Fragments 水平切片，且存在性量詞涵蓋所有合法餘袋展開）構成嚴格超集合；僅在排除所有分支時才輸出 `StrongStop`。
* 垃圾區由 `Observation::validate()` 嚴格限定每列 9 格且相鄰洞位不同，四連通 tetromino 一次至多挖一列且 `O` 塊 `digs[1]` 恆為空。
* 空／滿 Hold 統一為 `(carry, draw)` 二選一模型，對 `b` 鎖精確涵蓋前 `b + 1` 個來源的所有合法使用序列（包含提前完賽的子序列）。

### 2. 鎖數與非 O 餘額（重複扣款／遺漏核對）
* **結論：通過。**
* **鎖數餘額**：`budget - s.depth >= remaining - s.dug` 為不變量。挖洞使兩邊同減 1；準備手僅在嚴格大於時允許（`bound.rs`：`if self.budget - s.depth == self.obs.remaining as usize - s.dug { return Ok(false); }`），且退出條件 `s.dug == garbage_rows` 保證進入迴圈時恆有 `s.depth < self.budget`。
* **非 O 餘額**：`s.spare` 精確維護「剩餘 `b - depth + 1` 來源（含 `carry`）在最樂觀合法未來下可提供的最大非 O 數 − 剩餘未挖垃圾數 `R - dug`」。
  * 挖洞不扣（非 O 供應與未挖垃圾同減 1）。
  * 非 O 準備手扣 1，O 準備手不扣。
  * 未知抽片僅於 `partial = (budget - depth < mask.count_ones())` 且抽到 `O` 時額外扣 1；若整個餘袋都在預算內，該袋內 `O` 已於初始 `non_o()` 扣除，不會重複扣款，亦允許最後留一顆非 O 在 Hold。

### 3. 持續補行、普通行消除、cap 投影與未知上方邊界
* **結論：通過。**
* 因 `g ∈ [1, 9]` 且 `K = 11`，`obs.rows[g..g + 11]` 始終位於 20 列觀測視窗內。挖洞與底部補行皆不改變 cap 相對座標，且 `g` 不超過 9，已追蹤列不會因頂界被捨棄。
* `Cap::put()` 同步清除滿列並等量縮短 `self.len`，絕不將未知上方列視為空列；跨越頂界的消行亦不影響其下方未消列。
* `Cap::prep()` 以 `y + i > self.len` 正確放行「下方支撐格位於未知區」的落點；完全落在 `>= self.len` 的準備手由無變化分支涵蓋；`s.cap.len < 3` 時直接 fail-open 回傳 `Ok(true)`。

### 4. Fragments 延後準備手與水平切片鬆弛安全性
* **結論：通過。**
* **準備手與挖洞塊協同消行**：真實盤面中準備手先填部分格、後續挖洞塊補滿並同步消去該列時，`s.cap` 僅記初始格與挖洞格，該列暫留並於後續由 `cover()` 以對應準備手切片補滿 `gap` 後移除。
* **單顆準備手跨列裂片**：`Cuts::register()` 維護剩餘切片多重集合，允許任意垂直間距、順序或部分不使用，並由 `audit_all_orders` 驗證所有排列。
* **最左缺格索引**：`col = gap.trailing_zeros()` 保證任何滿足 `slice ⊆ gap` 且覆蓋 `col` 的切片必有 `slice.trailing_zeros() == col`，索引無遺漏。
* **無衝突列仍可先移除**：`fit()` 在 `r & m[i] == 0` 分支回傳 `Ok(false)` 後仍會嘗試 `cover()` 跳過該列；`Stock` 滿 8 格或 `i >= s.cap.len` 時皆 fail-open。

### 5. 搜尋限額、快取、去重與 Bag／Fragments 組合
* **結論：通過。**
* `bound.rs` 與 `fragments.rs` 無置換表／失敗快取，不存在快取鍵遺漏或 `Limit` 污染風險。
* 節點超限在兩處皆以 `Err(())` 透過 `?` 立即向上冒泡為 `ResultKind::Limit`，絕不轉為負證明。
* `Combo` 獨立依序執行 `Fragments` 與 `Bag`，兩者不共享任何可變狀態或快取；`cover()` 內對同 `id` 未使用槽位及 `pair()` 內 `carry == draw` 之去重皆嚴格等價。

### 6. 不同動態目標顆數下的正確性
* **結論：通過。**
* `Tables::check()` 為無狀態純函數。當 `target <= obs.locked` 時 `Bound::upper()` 回傳 `0 < obs.remaining`，直接回傳 `BaseStop`，不進入 `extra()`，無減法下溢；`target = u16::MAX` 亦無溢位。
* **非阻礙性 API 硬化建議**：`Tables::extra()` 目前為 `pub` 且假設呼叫端已先保證 `upper >= obs.remaining`（否則 `upper - obs.remaining` 會下溢）。未來整合至正式 crate 時建議收斂可見性或改為防禦檢查。

### 7. 公開資料、成功軌跡與獨立反例測試重現結果
* **既有測試與分離案例**：
  * `python3 research/bag_cap/case.py`：精確重現 `bag` 226,375 快取狀態無解、`wild` 11 鎖 9 洞路徑。
  * `cargo test --locked --release -p blockfish --features decision --example bag_cap`：6/6 全數通過。
* **公開基準重現（非時間欄位與倉庫 CSV 全數 0 差異）**：
  * `archive`（900 局，`archive_summary.csv` / `archive_identity.csv`）：0 差異。目標 159 `Combo` 平均提前 `4.82444` 顆，條件身分增量 `0.15556` 顆。
  * `public`（128 局配對面板 + 132 條成功軌跡，`public_summary.csv` / `public_identity.csv`）：0 差異。目標 159 / 161 / 166 `Combo` 平均提前 `4.625` / `4.94531` / `4.78906` 顆；132 條成功軌跡共 24,248 筆觀測全數零誤殺。
* **獨立對抗性驗證腳本（[adversarial_audit.py](adversarial_audit.py)）**：
  * 5 組經 25 列完整模擬驗證可行之構造邊界案例（26 筆觀測）：準備手+挖洞協同消行、單顆準備手跨雙消裂片、第 20 列隱藏格支撐、尾段不完整袋抽 O 作準備手、空 Hold 第 0 手交換。
  * 動態目標掃描：`target ∈ {0, 1, locked-1, locked, locked+1, finish-1, finish, finish+1, finish+2, 159, 166, 65535}` 全數通過。
  * 獨立 25 列滿盤面隨機可行軌跡（含持續補行、密集近滿列、牆邊洞、第 20–24 列隱藏格、緊預算）：350 局已驗證完賽軌跡連同上述 5 組構造邊界案例共檢查 **879 筆可行觀測**，**0 筆誤停**。

---

## 二、正式 Windows 部署整合評估

**評估結論：適合整合。**

1. **低風險與低耦合**：`Tables` 建表後完全唯讀，可於 `Engine::new()` 常駐一次；`Engine::decide()` 既有入口已先做 `Bound::upper()`，可直接串接 `Combo` 而不更動選招策略。
2. **延遲極低**：在 Linux VM Release 實測公開面板中，`Combo`（8,192 節點）每局總額外耗時約 6.2–6.7 ms、單次最慢呼叫 P99 約 3.1–4.1 ms（僅在 `upper - remaining <= 2` 時啟動，平均每局觸發 5–6 次），對 4 PPS（250 ms／手）實戰幾乎無感。若需更低尾延遲，單獨 `Fragments` 每局僅約 0.38 ms（P99 約 0.14–0.25 ms）即可取得約 85% 的提前顆數收益。
3. **整合前建議**：
   * 收斂 `Tables::extra()` 可見性或加入 `upper >= obs.remaining` 防禦檢查。
   * 確認 Windows 端統計與日誌審計腳本是否需區分 `BaseStop` 與 `StrongStop`（因 `StrongStop` 時 `upper >= obs.remaining`）。
   * 上線前於 Windows 實機進行小規模對照確認重開與殘餘輸入取消流程。

## 三、重現獨立對抗性審查

完成任一 `python3 research/bag_cap/run.py archive` 或 `public`（以編譯 `bag_cap` 執行檔）後，於倉庫根目錄執行：

```bash
python3 research/bag_cap/adversarial_audit.py
```
