# DigKiwi `research/kiwi-bounded-4pps` 獨立對抗性審查與模擬器修正報告

- **審查對象**：`jush0147/DigKiwi` 分支 `research/kiwi-bounded-4pps`
  - 方案凍結提交：`22954253ea46c8ee4dbcd9284e5d004de96af1d1`
  - 研究成果提交：`13032b3bca7cb21aea124cf44dc84d999ab0d776`
- **獨立審查與修正分支**：`research/bounded-4pps-independent-audit`（所有獨立驗證腳本與原始輸出保存於 `research/bounded_audit/`；未改動既有研究分支、策略權重或原始實驗證據）。
- **審查環境**：Linux x86-64（Intel Xeon 2.30 GHz，4 vCPU）、`rustc 1.100.0`、Python 3.12。

---

## 一、核心發現與最終結論

1. **Kite 與 Tilt 的資訊合法性、搜尋正確性與盲測可重現性：成立（但存在一項由 `FinesseFinder` 引發的高盤面落點錯誤）**
   - `Kite` 與 `Tilt` 僅透過 `Snapshot` 與 `GameContext` 接收公開狀態（盤面、Hold、Current + Next-5、垃圾行數、剩餘目標、`next_bag_mask` 與已鎖顆數），完全無未來資訊通道；逆序無狀態測試通過。
   - 獨立重跑 `recheck.py`、`report.py` 與 `test_budget.py` 全部吻合；以 `jstris-replay-reconstructor` 之 Jstris `GameCore` 物理引擎獨立重播全部 **900 局（144,848 手）**（見 `results/bounded_independent_audit.json`），除已揭露的 Tilt 種子 `7458803121814958063` 第 103 手外，其餘 144,847 手零差異。
2. **Bound 數學停損：100% 嚴密（Sound），不會錯誤淘汰任何原本能達標的局面**
   - 經嚴格數學證明與 28,575 組邊界窮舉測試（Hold 空／非空、全部 127 種 7-bag 剩餘遮罩、連續消行、垃圾補行、尾端剩餘手數），`supply()` 與 `session.py` 的 `28 s` 開局門檻均為嚴格有效上／下界。
3. **Tilt 落點不一致之根本原因已完全定位，並發現三項確定的實作錯誤（皆已於本獨立分支修正並附回歸測試）**：
   - **錯誤 A [高]**：`22954253` 雖修正了 `support/guideline.json` 的 `I` 順轉 `1→2` 第 5 組踢牆，卻**遺漏**了 `blockfish-engine` 實際載入的 `support/test/srs-shape-table.json`，造成模擬器（`[-1, 2]`）與引擎（`[-1, -2]`）活體脫鉤。
   - **錯誤 B [高／Tilt 第 103 手根因]**：`blockfish-engine/src/finesse.rs`（`FinesseFinder`）同時存在「生成高度誤用 `matrix.rows()` 而非 Jstris 真實生成列 `17/18`」與「`back_links` 覆寫導致繞路」兩項缺陷。
   - **錯誤 C [中]**：`block-stacker/src/stacker.rs` 之 `Stacker::hold()` 未阻止同手重複 Hold，且 `Stacker::config()` 未正確回傳 `jstris_first_bag` 與 `independent_rngs`。
4. **修正後重新驗證 Flux 159、Tilt `7458803121814958063` 與 Kite／Tilt 主要結論**：
   - **Flux 159 顆成果完全維持**（`159` 顆清 `100` 行，全 159 手盤面 `0` 差異；且因修正 `FinesseFinder` `back_links` 繞路，總按鍵數由 `1,011` 鍵降至 `729` 鍵，減少 **27.9%**）。
   - **Tilt 種子 `7458803121814958063` 第 103 手落點錯誤完全消失**：改輸出 4 鍵最短路 `[Hold, CCW, Left, Left, Left]`，`deadline` 維持空白，不再於第 109 手頂出（打滿 161 顆、清 38 行）。
   - **20 個盲測種子 × 3 策略（共 60 局）重驗**：**59/60 局**與原歸檔終局完全一致（20/20 Flux、20/20 Kite、19/20 Tilt；唯一變動為 Tilt 在 `15807600740754672825` 由 89 行微升至 90 行，係因同步修正 `srs-shape-table.json` 的 `I 1→2` 第 5 組踢牆所致），既有 Flux 159、Kite 與 Tilt 之主要研究結論全部成立。

---

## 二、Bound 數學停損的完整證明

針對 `bounded.rs` 中的 `supply(locks, held, queue, mask)` 與 `session.py` 中的 `stop()`／`replay()`：

1. **引理 1（每手至多清 1 垃圾行，不受連續消行或垃圾補行影響）**：
   - 每行垃圾行均為 9 格實心、1 格單洞，且依 `HoleKernel::JstrisRounded`（與 `Uniform`），相鄰兩行垃圾洞欄位相異（`h[k] != h[k+1]`）。
   - 任一四連方塊（tetromino）為四連通（正交相鄰）。若相鄰兩垃圾行洞位在相異欄位 `c1 != c2`，則 `(r, c1)` 與 `(r+1, c2)` 的曼哈頓距離 `≥ 2`，且 `(r, c2)` 與 `(r+1, c1)` 皆為實心垃圾格，因此空位集合在相鄰垃圾行間不存在垂直正交邊。故每次鎖定最多僅能觸及並填滿最頂層的 1 行垃圾行。
   - 連續消行（Double/Triple/Tetris）只能同時消除「至多 1 行垃圾行 + 其餘堆疊行」；新垃圾行係於 `sift()` 之後自底部插入（`insert_below`），不可能於同手被消除。因此每手 `dug ≤ 1`。
2. **引理 2（O 方塊無法消除單洞垃圾行）**：
   - O 方塊在所有 4 種旋轉下皆為 2×2，其佔據的每一列都含 2 個水平相鄰格，無法進入僅有 1 格空洞的垃圾行而不碰撞實心垃圾格。因此每清 1 行垃圾行至少需消耗 1 顆非 O 方塊。
3. **引理 3（Hold 與來源池上限為 `B + 1`）**：
   - 設剩餘允許鎖定數為 `B = locks`。
   - **Hold 非空（`held = Some(h)`）**：每鎖 1 顆僅從佇列消耗 1 顆，故 `B` 手總計可存取 `{h, Q[0], ..., Q[B-1]}`，共 `B + 1` 顆（結束時 1 顆留於 Hold）。
   - **Hold 為空（`held = None`）**：首次按 Hold 會多抽 1 顆進入手牌，之後每手消耗 1 顆，故 `B` 手最多存取 `{Q[0], ..., Q[B]}`，同樣為 `B + 1` 顆（結束時 1 顆留於 Hold）。
   - 兩種情況下，程式碼 `held.into_iter().chain(queue).take(locks + 1)` 均精確取足 `B + 1` 顆來源上限。
4. **引理 4（7-bag 剩餘遮罩 `mask` 與後續袋之非 O 供應上界）**：
   - 設來源池中超出可見佇列的未知顆數為 `unknown = (B + 1) - known.len()`。
   - 當前未揭露袋尚餘 `residual = mask.count_ones()` 顆，其中 bit 1（`mask & 2 != 0`）對應 `'O'`（已核對 `color_to_idx('O') == 1`）。即使在最有利（對玩家最佳）排列下將 `'O'` 置於袋尾，此殘袋前 `min(unknown, residual)` 顆中至多含 `min(unknown, residual - 1_{O ∈ mask})` 顆非 O。
   - 之後尚需抽 `later = max(0, unknown - residual)` 顆，每完整 7-bag 恰含 6 顆非 O，最末不完整袋至多含 `min(later % 7, 6)` 顆非 O。
   - 結合 `B` 手至多鎖定 `B` 顆，總可鎖定非 O 數必不超過 `min(B, known_non_O + min(unknown, residual - 1_{O ∈ mask}) + 6 * floor(later/7) + min(later % 7, 6))`。
   - 另 `session.py` 第 50 行之開局門檻 `left < SETUP + 100 * SLOT`（`28 s`）亦為嚴格下界：由引理 1，達標至少需 100 手，每手耗時 `≥ SLOT`（250 ms）加開局 3 s，必至少耗時 28 s。
5. **窮舉驗證**：`audit_bounded_independent.py` 對全部 127 種 `mask` × 3 種 Hold 狀態 × 3 種佇列 × `locks = 0..24`（共 **28,575** 組邊界組合）與顯式最優序列比對，**差異數為 0**。

---

## 三、Tilt 落點與預測不一致的根本原因

在 `research/bounded/results/study.zip` 內全部 900 局（144,848 手）中，僅 `blind-092-tilt.jsonl.gz`（種子 `7458803121814958063`）第 103 手（第 104 顆）發生實際落點與預測不符：
- **盤面狀態**：高度達 row 18（`matrix.rows() == 19`），row 18 為 `.##.#####.`、row 17 為 `.#########`，`cur=O`、`hold=I`。
- **預測目標**：使用 Hold 叫出 `I`，落於 `norm_i=16, norm_j=0, rot=3`（col 0 垂直填滿 `(16..=19, 0)` 並消去 row 17）。
- **原輸出按鍵**：`[Hold, CW, CW, CW, Left, CCW, CCW, Left, Left, Left, Rot180]`（10 鍵繞路）。
- **雙重根因**：
  1. **生成高度錯誤（`finesse.rs:48`）**：`FinesseFinder::find` 將起始列設為 `matrix.rows() as i16 = 19`，比真實 Jstris `I` 生成列 `y = 17` 高出 2 列。在 `y = 19` 時首步 `CW` 不撞牆（kick 0，`x` 維持 3）；但在 `Stacker` 的真實生成列 `y = 17` 時，首步 `CW` 撞到 row 18／17，觸發 `I` 的第 5 組踢牆 `(dy=+2, dx=+1)` 使其右移至 `x = 4`。後續所有左移因此全程偏右 1 欄，最終鎖在 `(19..=22, 1)` 並將方塊寫入 `deadline[1]`，導致 5 手後頂出。
  2. **`back_links` 覆寫缺陷（`finesse.rs:105`）**：`FinesseFinder::step` 在節點尚未自 `frontier` 彈出時重複覆寫 `back_links`，使原本 5 鍵的最短路徑被 10 鍵且以 `CW` 開頭的繞路覆蓋。

---

## 四、問題分類：確定的實作錯誤 vs 研究抽象 vs 尚未驗證的實戰相容性

### A. 確定的實作錯誤（皆已於本分支修正並建立回歸測試）

| 編號 | 檔案與位置 | 問題描述 | 嚴重程度 | 修正與回歸測試 |
|---|---|---|---|---|
| **B1** | `support/test/srs-shape-table.json` | `22954253` 僅修正 `support/guideline.json`，未同步修正 `blockfish-engine` 實際內嵌之 `srs-shape-table.json` 中 `I 1→2` 第 5 組踢牆（仍為 `[-1, -2]`，應為 `[-1, 2]`），導致引擎與模擬器 SRS 脫鉤。 | **高**（規則不一致） | 已修正為 `[-1, 2]`；新增 `test_shape_table_kicks_match_block_stacker_jstris_180` 逐一核對全 7 種方塊、全方向 90°／180° 踢牆。 |
| **B2** | `blockfish-engine/src/finesse.rs` | `FinesseFinder::find` 生成列誤用 `matrix.rows()`（高盤面與 `Stacker` 脫鉤）；`step` 覆寫 `back_links` 破壞最短路。此為 Tilt 第 103 手落點不一致之直接根因。 | **高**（實戰高盤面必錯） | 改用與 Jstris 一致之生成列 `19 - offset_i`（row 19 重疊則 +1）；`back_links` 僅記錄首次發現；新增 `test_tilt_turn_103_high_board_i_matches_stacker` 驗證該盤面落點精確一致且消去 row 17。 |
| **B3** | `block-stacker/src/stacker.rs` | `Stacker::hold()` 未阻止同手重複 Hold 且未檢查 `top_out`；`Stacker::config()` 硬編碼 `jstris_first_bag: false, independent_rngs: false`。 | **中**（模擬器規範漏洞） | 新增 `hold_used` 旗標（`hard_drop` 重置）與 `top_out` 保護；保留真實 config 旗標；新增 `test_hold_once_per_lock_and_config_fidelity`。 |

### B. 刻意採用的研究抽象（非程式錯誤，但須於解讀結論時明示）
1. **PRNG 差異**：使用雙獨立 `Pcg64Mcg` 而非 Jstris `AleaPRNG`（但首袋拒抽 `SZ/ZS`、7-bag、圓整洞位分布與 9/3 補行與官方實錄一致）。
2. **零重力與離線時鐘模型**：模擬器無重力與鎖定延遲，`session.py` 以 `max(250 ms, wall_us + 40 ms + 5 ms * inputs)` 與每局 3 秒設定近似 4 PPS 時段預算。
3. **6 行壓縮搜尋與 SMC 粒子估計器**：`Flux`/`Kite`/`Tilt` 之 6 行位元盤面為搜尋用近似（高於 6 行時退回全高 `FastPlaceGen`）；`split_study.rs` 為離線排序估計器，家族退化嚴重（至 147 顆中位數僅剩 2.5–3 家族），不可當實戰絕對勝率。

### C. 尚未驗證的實戰相容性問題
1. **真實 Jstris 用戶端物理與輸入限制**：實際 1G 重力、鎖定延遲、DAS/ARR、單手多鍵輸入速率上限、畫面觀測與同步延遲，以及跨局重開冷卻時間均尚未在真實用戶端量測。
2. **官方平台規則許可**：Jstris 官方排行榜禁止自動化腳本／bot。
3. **外部事前登錄強度**：與 Flux 相同，`22954253` 無加密簽章且 `draw.json` 採本機 `secrets` 而非公開隨機信標。

---

## 五、修正後重新驗證結果（Flux 159、Tilt 頂出局與 Kite／Tilt 盲測）

於修正上述 B1（`srs-shape-table.json`）、B2（`finesse.rs`）與 B3（`stacker.rs`）後，執行全量 Rust 測試套件（`block-stacker` + `blockfish` 81 項 lib 測試 + `digkiwi-hunt` + `bounded` + `split_study` 全數通過）並執行 `research/bounded_audit/reverify_after_fixes.py`（原始輸出見 `results/post_fix_reverify.json`）：

| 驗證項目 | 修正前（`13032b3b`） | 修正後（本分支） | 結論 |
|---|---|---|---|
| **Flux 159 顆（`15818451016100473251`）** | `finish`、159 顆、100 行、1,011 鍵 | `finish`、159 顆、100 行、**729 鍵**（159 手盤面 `0` 差異） | **159 顆紀錄完全有效**，且修正 `back_links` 減少 282 次冗餘按鍵（-27.9%）。 |
| **Tilt 頂出局（`7458803121814958063`）** | 第 103 手 10 鍵繞路偏右至 col 1 觸發 `deadline`，第 109 顆 `topout`（38 行） | 第 103 手輸出 `[Hold, CCW, Left, Left, Left]` 精確落於 `(16, 0, R3)`，`deadline` 空白，打滿 161 顆 `limit`（38 行） | **高盤面落點不一致根因已徹底消除**。 |
| **20 組配對盲測（60 局：Flux / Kite / Tilt 各 20）** | 60 局歸檔結果 | **59/60 完全一致**（20/20 Flux、20/20 Kite、19/20 Tilt；Tilt `15807600740754672825` 由 89→90 行） | **既有 Kite／Tilt 主要研究結論維持不變**。 |

### 獨立驗證腳本與原始輸出（`research/bounded_audit/`）
- `research/bounded_audit/audit_bounded_independent.py` → `results/bounded_independent_audit.json`（雙踢牆表比對、28,575 組 Bound 窮舉驗證、全 900 局／144,848 手 Jstris 物理獨立重播）
- `research/bounded_audit/reverify_after_fixes.py` → `results/post_fix_reverify.json`（修正後 Flux 159、Tilt `7458803121814958063` 與 60 局成對盲測重驗）
