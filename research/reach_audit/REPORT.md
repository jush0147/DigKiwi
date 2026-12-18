# DigKiwi `research/kiwi-reach-value`（`576db441`）獨立對抗性審查報告

- **審查標的**：`jush0147/DigKiwi` 分支 `research/kiwi-reach-value`，成果提交 `576db441`
- **審查分支**：`research/reach-value-independent-audit`（基於 `576db441`，不修改 `main`、既有研究分支、模型權重或原始實驗證據）
- **審查環境**：全程離線、純 CPU、嚴格 Next-5（Jstris 100L Cheese Race 規則）
- **核心結論摘要**：
  1. **Astra 發現的六行壓縮盤面可達性誤判屬實且根因正確**：`blockfish-engine/src/ai/flux.rs` 的 `Piece::landings()` 在旋轉踢牆（kick）迴圈中，僅將落在六行壓縮視窗內（`valid[r]`）的成功落點從 `left` 移除，未記錄超出視窗上界的合法踢牆，導致在真實 Jstris SRS/180 規則下應被「較早順位、超出視窗的踢牆」截斷的後續踢牆，被錯誤放行回六行視窗內（偽陽性）。
  2. **重大新發現——Astra 的修補程式 `research/reach/priority.patch` 仍有遺漏（水平 `I` 方塊 `y = 5` 盲區）**：在 350,000 組與完整盤面 `FastPlaceGen` 的獨立差分模糊測試中，未修補版本（V0）有 **15,065** 例偽陽性；套用 Astra 的 `priority.patch`（V1）後，`J/L/O/S/T/Z` 均歸零，但**水平 `I` 方塊仍殘留 151 例偽陽性**。根因是水平 `I`（`mat_rows = 1`）的 `shape.range` 包含第 6 行（`y = 5`），而 `valid[r]` 左移 10 位並遮罩至 60 位元後將 `y = 5` 丟棄，導致 `priority.patch` 在計算 `above[r]` 時用 `!((shape.range | collision) as u128)` 誤把 `y = 5` 一併排除。將其修正為 `!(((shape.range & ((1u64 << 50) - 1)) | collision) as u128)`（V2）後，**350,000 組全 7 種方塊偽陽性完全歸零（0/350,000）**。
  3. **副作用量化（新增偽陰性）**：V1 與 V2 相較 V0 均新增 **478 例偽陰性**（總偽陰性由 35,178 增至 35,656，+1.36%）。經確認，這些點並非合法路徑被錯誤封鎖，而是原本在 V0 僅靠非法越序踢牆「歪打正著」才被探索到的合法點；在正確截斷後，因六行壓縮盤面刻意不把 `above` 節點加入搜尋邊界，屬六行壓縮抽象的既有設計權衡。
  4. **影響範圍涵蓋全系列策略**：`flux.rs::Piece::landings()` 為 **Flux、Kite、Wide、Pivot、Reach、Tilt 及所有 Pilot 策略**所共用；僅 BC-4（使用 `FastPlaceGen`）不受影響。在 40 個配對種子 × 4 策略（160 局完整完賽）中，40%–75% 的對局路徑出現分歧、10%–35% 的最終顆數改變。
  5. **32 組未揭露後續成對干預實驗 100% 精確重現**：在 index 112（seed `13258705270386813673`）第 110 步的 32 組未揭露後續中，無論後續策略為 Kite、Wide、Pivot 或 Reach，誤判導致的單步失誤皆造成 **0 勝 0 平 32 敗**，未來 20 顆平均少挖 **6.53–6.81 行**（未來 15 顆少挖 **5.75–5.84 行**），與 `research/reach/results/follow.json` 完全一致。
  6. **全域修正（V2）對效能與成績的影響**：40 局 × 4 策略全賽程顯示，四套策略平均顆數皆持平或略優（Flux `-0.050`、Kite `-0.450`、Wide `-2.025`、Pivot `-0.975` 顆），CPU 成本變化溫和（Flux `-2.7%`、Kite `+1.3%`、Pivot `+2.5%`、Wide `+5.5%`）。
  7. **原始 Flux 159 顆成果在全域修正後依然成立**：在 V1 與 V2 下，seed `15818451016100473251`（`uniform`）仍以 **159 顆完賽**；僅第 49–50 步兩顆 `Z` 方塊落點次序互換（總按鍵數由 `729` 增至 `731`，+2 鍵），其餘 157 步落點與按鍵序列完全一致。Wide 166 與 Pivot 167 則為零變動完全重現。
  8. **Reach 策略審查**：線上推論嚴格符合 Next-5 資訊合法性且事前凍結/盲測流程無洩漏；但訓練特徵與線上評估皆建立在未修補的 `landings()` 之上，且訓練標籤為 on-policy 14-lock 挖掘量而非反事實動作差值，在 144 局盲測中相較 Pivot 未達顯著優勢（+0.264 行，95% CI `[-0.326, +0.896]`）。

---

## 1. 可達性誤判的獨立重現與根本原因

### 1.1 根因機制分析

在 `blockfish-engine/src/ai/flux.rs` 中，`Piece::landings(a, hole)` 以 60-bit 位元板（6 行 × 10 欄）壓縮表示垃圾行上方 6 層的盤面（`y = 0..5`，加上位元 `0..9` 代表落入底層洞口的 `dig` 位，因此座標 `(y, x)` 編碼為位元 `10 * (y + 1) + x`）。

在未修補版本（`576db441`）中，旋轉踢牆迴圈為：

```rust
for shift in &turn.delta[..turn.n] {
    let hit = shift.apply(left) & target;
    next[turn.to] |= hit;
    left &= !hit.rotate_right(shift.delta);
    if left == 0 {
        break;
    }
}
```

其中 `target = valid[self.ind[turn.to]]` 僅包含落在六行視窗內（且未碰撞）的位置。若某起始狀態執行旋轉時，**較早順位的踢牆（例如第 1~3 個 kick）在真實盤面上合法，但其落點高度超出 `valid` 的 60-bit 視窗**：

- `hit` 為 0（因為超出 `valid`）；
- `left` 不會移除該起始狀態；
- 迴圈繼續嘗試**較晚順位的踢牆**（例如第 4~5 個 kick，通常位移向下），若該較晚踢牆恰好落回六行視窗內且無碰撞，`landings()` 便將其回報為可達。

在真實 Jstris SRS/180 規則下，旋轉測試必須依表列順序在**第一個無碰撞位移**即停止，因此這類「先被高位踢牆截斷、卻被誤判成能觸發低位踢牆」的落點在實戰中**完全不可達（偽陽性）**。

### 1.2 350,000 組獨立差分模糊測試（重現與量化）

我們撰寫了完全獨立的 Python 驗證程式 `research/reach_audit/fuzz_landings.py`，透過獨立實作的 `Piece::landings()` 與引擎內建完整 12 行盤面 `FastPlaceGen` 進行差分比對（50,000 個隨機 6 行盤面 × 7 種方塊 = **350,000 組 `(board, piece)`**，涵蓋 10%–80% 不同填充密度與全部 10 個洞口欄位）。

原始輸出見 `research/reach_audit/results/fuzz_landings.json`：

| 版本 | `I` FP | `J` FP | `L` FP | `O` FP | `S` FP | `T` FP | `Z` FP | **總偽陽性 (FP)** | **總偽陰性 (FN)** | 相較 V0 新增 FN |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **V0：未修補 (`576db441`)** | 228 | 3,561 | 3,647 | 0 | 2,534 | 2,521 | 2,574 | **15,065** | 35,178 | — |
| **V1：Astra `priority.patch`** | **151** | 0 | 0 | 0 | 0 | 0 | 0 | **151** | 35,656 | +478 |
| **V2：本審查完整修正** | **0** | **0** | **0** | **0** | **0** | **0** | **0** | **0** | 35,656 | +478 |

---

## 2. 對 Astra 修正（`research/reach/priority.patch`）的對抗性驗證

### 2.1 新發現的實作錯誤：水平 `I` 方塊 `y = 5` 盲區

Astra 的 `research/reach/priority.patch` 新增 `above[r]: u128` 記錄超出六行視窗的無碰撞位置：

```rust
let columns = (shape.range & ROW) as u128;
let grid = ((1u128 << 100) - 1) / ROW as u128;
above[r] = ((columns * grid) & !((shape.range | collision) as u128)) << 10;
```

然而在 `blockfish-engine/src/ai/flux.rs` 中：

- `shape.range` 的行數為 `7 - o.mat_rows` 行（第 220 行）。對於多數方塊形態（`mat_rows >= 2`），`shape.range` 最多涵蓋 `y = 0..=4`（50 bits）；但對於**水平 `I` 方塊**（`mat_rows = 1`），`shape.range` 涵蓋 `y = 0..=5`（**60 bits**）。
- 與此同時，`valid[r]` 的定義為（第 133 行）：
  ```rust
  valid[r] = ((shape.range & !collision) << 10) & (COL * ROW) | dig;
  ```
  左移 10 位並與 60-bit 的 `COL * ROW` 做交集後，**`y = 5`（對應位移後的 bit 60..69）在 `valid[r]` 中被截斷丟棄**。
- 因此，對水平 `I` 方塊而言，`y = 5` 既**不在 `valid[r]` 中**，又在 Astra 的 `priority.patch` 裡被 `!((shape.range | collision) as u128)` **從 `above[r]` 排除**！形成一個 1 行高的盲區：任何旋轉成水平 `I` 且較早順位踢牆落在 `y = 5` 的位置，都既不會觸發 `hit` 也不會觸發 `suppressed`，導致後續更低順位的踢牆繼續被錯誤放行。

**具體反例（Witness）**（已寫入 Rust 回歸測試 `landings_above_cap_kick_suppresses_horizontal_i_y5`）：
- `cap = 0x0000_0890_28f4_63d`、`hole_col = 5`、`piece = I`
- 在 V1（Astra `priority.patch`）下，`landings()` 仍錯誤回報 `orientation 0` 的非法落點（位元 `1 << 36`）；在 V2 下與 `FastPlaceGen` 達成 0 偽陽性。

### 2.2 完整修正（V2）與回歸測試

將 `above[r]` 改為僅排除實際進入 `valid[r]` 的前 5 行（`y = 0..=4`，即 `(1u64 << 50) - 1`）：

```rust
above[r] = ((columns * grid)
    & !(((shape.range & ((1u64 << 50) - 1)) | collision) as u128))
    << 10;
```

本審查分支已將此 V2 修正直接合入 `blockfish-engine/src/ai/flux.rs`，並新增兩項回歸測試：
1. `landings_above_cap_kick_suppresses_horizontal_i_y5`：鎖定上述水平 `I` `y = 5` 反例。
2. `landings_never_hallucinates_illegal_placements_random_caps`：對 2,000 組隨機 6 行盤面 × 全 7 種方塊（14,000 組）驗證 `landings()` 相對 `FastPlaceGen` 嚴格滿足 0 偽陽性不變量。

執行 `cargo test --release --locked -p blockfish --features "reach-study split-study" --lib` 結果：**89 passed; 0 failed**。

### 2.3 是否排除原本合法的路徑？（偽陰性分析）

模糊測試顯示，V1 與 V2 均比 V0 多出 **478 例偽陰性**（`I:14, J:138, L:121, O:0, S:90, T:0, Z:115`），佔總偽陰性的 +1.36%。

這 478 例的本質為：該目標落點在完整盤面上確實合法（可經由「先踢到 `y >= 5` 的視窗外位置、再於視窗外移動/旋轉落回視窗內」到達）；在 V0 中，搜尋器並未走這條合法路徑，而是誤藉一條非法越序踢牆「歪打正著」抵達該點。修補踢牆順位後，非法捷徑被正確封鎖，而六行壓縮視窗刻意不將 `above` 節點加入 `front` 展開，因此該點成為六行視窗抽象的固有限制（與既有 35,178 例相同性質），並非引入新錯誤。

---

## 3. 問題在既有策略中的影響範圍

經全局檢索 `\.landings\(`（`blockfish-engine/src/`），確認所有呼叫點均共用 `flux.rs::Piece::landings()`：

| 策略 / 模組 | 呼叫路徑 | 是否受此誤判影響 |
| :--- | :--- | :---: |
| **Flux** | `ai/flux.rs::Search::expand` → `self.shapes[p].landings()` | **是** |
| **Kite** | `ai/flux/kite.rs` → `flux::Search` | **是** |
| **Wide** | `ai/flux/kite/tail.rs`（共用 `flux::Search` + `tail` 評估） | **是** |
| **Pivot** | `ai/flux/kite/pivotal.rs`（動態呼叫 Kite / Wide / Reach） | **是** |
| **Reach** | `ai/flux/kite/reach.rs`（線上搜尋 + 訓練特徵 `profile()` 雙重受影響） | **是** |
| **Tilt / Pilot 系列** | 均建立於 `flux::Search` 之 Beam 展開 | **是** |
| **BC-4（預設基準）** | `ai/fast.rs::FastPlaceGen`（完整盤面展開） | **否** |

---

## 4. 32 組未揭露後續成對干預實驗的獨立重現

我們撰寫了純標準庫實作的 `research/reach_audit/repro_interventions_32.py`（獨立重現 SHAKE256 `worlds()` 生成 32 組未揭露 7-bag 與 Jstris 洞口延續，並直接呼叫 `target/release/examples/reach_resample`），於 index 112（seed `13258705270386813673`）第 110 步重現 Reach 誤判落點 vs Pivot 合法落點的後續挖掘差異。

原始輸出見 `research/reach_audit/results/repro_interventions_32.json`，與 Astra 歸檔之 `research/reach/results/follow.json` **100% 數值精確吻合**：

| 後續對弈策略 | 未來 20 顆平均差 (`focus20`) | 勝 / 平 / 敗 (32 組) | 差值範圍 | 未來 15 顆平均差 (`focus15`) | 勝 / 平 / 敗 (32 組) | 與 `follow.json` 吻合 |
| :--- | ---: | :---: | :---: | ---: | :---: | :---: |
| **Kite** | **-6.53125 行** | 0 / 0 / 32 | `[-10, -3]` | **-5.84375 行** | 0 / 0 / 32 | **完全一致** |
| **Wide** | **-6.81250 行** | 0 / 0 / 32 | `[-11, -2]` | **-5.81250 行** | 0 / 0 / 32 | **完全一致** |
| **Pivot** | **-6.75000 行** | 0 / 0 / 32 | `[-11, -2]` | **-5.75000 行** | 0 / 0 / 32 | **完全一致** |
| **Reach** | **-6.75000 行** | 0 / 0 / 32 | `[-11, -2]` | **-5.78125 行** | 0 / 0 / 32 | **完全一致** |

**解讀**：雖然在單一對局中該誤判觸發頻率不高（例如 Astra 掃描 144 局 Pivot 僅檢出 7 個 `beam1_legal0` 狀態），但**一旦誤判誘使策略為了「幻想中的下步消行」而主動蓋洞，其代價具毀滅性**——32/32 全敗、單步即損失近 6~7 行的中期挖掘進度，且任何後續強策略皆無法挽回。

---

## 5. 全域修正（V2）對搜尋品質、CPU 成本與既有結論的影響

我們透過 `research/reach_audit/eval_global_fix.py` 在隔離建置樹中編譯 V0（未修補）與 V2（完整 0-FP 修正），對 `research/paired_eval/draw.json` 的前 **40 個配對種子 × 4 策略（Flux / Kite / Wide / Pivot，共 160 局完整 100L 完賽）**進行無條件配對評估。

原始輸出見 `research/reach_audit/results/global_fix_eval.json`：

| 策略 | 局數 | V0 平均顆數 | V2 平均顆數 | 平均差 (`V2 - V0`) | 路徑分歧局數 | 顆數分歧局數 | V0 平均 CPU (s) | V2 平均 CPU (s) | CPU 比值 (`V2/V0`) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Flux** | 40 | 192.275 | 192.225 | **-0.050** | 30 / 40 (75%) | 14 / 40 (35%) | 3.266 | 3.179 | **0.9732 (-2.7%)** |
| **Kite** | 40 | 186.850 | 186.400 | **-0.450** | 16 / 40 (40%) | 4 / 40 (10%) | 3.137 | 3.179 | **1.0132 (+1.3%)** |
| **Wide** | 40 | 187.225 | 185.200 | **-2.025** | 18 / 40 (45%) | 6 / 40 (15%) | 7.321 | 7.720 | **1.0545 (+5.5%)** |
| **Pivot** | 40 | 186.400 | 185.425 | **-0.975** | 16 / 40 (40%) | 9 / 40 (22.5%) | 6.340 | 6.500 | **1.0252 (+2.5%)** |

**綜合評估**：
- **搜尋品質**：四套策略在套用 V2 全域修正後，平均顆數皆未退化反而全數小幅改善（尤其 Wide 改善 `-2.025` 顆、Pivot 改善 `-0.975` 顆；雖 40 局樣本數尚不足以宣稱統計顯著提升，但已明確排除修正導致整體實力倒退的疑慮，並與 Astra 48 局 Wide 實驗的 `+0.208` 行方向一致）。
- **CPU 成本**：增加極為有限（`-2.7%` 至 `+5.5%`），主因是 `above[]` 僅在 `tucks != 0` 時計算。
- **對既有研究結論的衝擊**：由於 40%–75% 的完整對局至少有一次決策分歧，既有針對 Flux/Kite/Wide/Pivot 的大規模配對評估總體排序（Wide/Pivot/Kite 優於 Flux）不受動搖，但若要建立無偽陽性汙染的基準數據或重新訓練 Reach，應以 V2 為統一基礎。

---

## 6. 原始 Flux 159 顆成果（與 Wide 166 / Pivot 167）在全域修正後的重現性

透過 `eval_global_fix.py` 與逐回合軌跡比對，精確區分 **最終成績、選定落點、按鍵序列** 三個層次的變化：

| 代表對局 | 種子與規則 | 最終成績 (V0 → V1 → V2) | 總按鍵數 (V0 → V1/V2) | 落點差異回合數 | 按鍵差異回合數 | 差異詳情 |
| :--- | :--- | :---: | :---: | ---: | ---: | :--- |
| **Flux 159** | `15818451016100473251` (`uniform`) | **159 → 159 → 159 (完賽)** | `729 → 731` (+2) | **2 回合** (t=49, 50) | **2 回合** (t=49, 50) | 詳見下表；第 0–48 與 51–158 回合完全一致 |
| **Wide 166** | `18526576308197504` | **166 → 166 → 166 (完賽)** | `757 → 757` (0) | **0** | **0** | 全部落點與按鍵 100% 一致 |
| **Pivot 167** | `13435937666463390727` | **167 → 167 → 167 (完賽)** | `766 → 766` (0) | **0** | **0** | 全部落點與按鍵 100% 一致 |

**Flux 159 第 49–50 回合精確差異**：

| 回合 | 版本 | 選定方塊與落點 `(row, col, rot)` | 按鍵序列 (`inputs`) | 鍵數 |
| :---: | :---: | :--- | :--- | ---: |
| **49** | V0 | `Z` @ `(8, 2, 0)` | `['Hold', 'Left', 'HD']` | 3 |
| **49** | V1 / V2 | `Z` @ `(8, 4, 0)` | `['Hold', 'Right', 'HD']` | 3 |
| **50** | V0 | `Z` @ `(9, 4, 0)` | `['Hold', 'Right', 'HD']` | 3 |
| **50** | V1 / V2 | `Z` @ `(9, 2, 0)` | `['Hold', 'SD', 'CCW', 'CCW', 'HD']` | 5 |

**結論**：原始 Flux 159 顆成果並**不依賴**該可達性誤判；修正後僅於第 49–50 回合互換兩顆 `Z` 的擺放順序（因第 50 步改走軟降反轉塞入而多 2 鍵），盤面在第 51 回合即完全匯合，最終仍以 **159 顆合法完賽**。

---

## 7. Reach 策略的訓練資料、資訊合法性與評估方法審查

1. **線上資訊合法性（通過）**：
   - 逐行審查 `blockfish-engine/src/ai/flux/kite/reach.rs`：`after_value()` 僅使用當前盤面、Hold、Next-5 佇列與已公開之殘餘 7-bag 遮罩（`old.mask`），並以獨立私有確定性 RNG 依 `JstrisRounded` 規則合成未揭露補行洞口；零未來資訊洩漏。
2. **事前凍結與盲測紀律（通過）**：
   - 檢核 git 歷史：`f66997e`（11:46:06 凍結 Reach 方案）→ `5d809f0`（11:46:24 寫入 144 個 OS 隨機抽樣 `draw.json`）→ `47ec316`（21:00:03 歸檔盲測結果）；Wide 對照亦遵守 `5294f6e`（凍結）→ `6879187`（寫入 48 個不重複種子 `wide/draw.json`）→ `576db44`（歸檔）。兩份盲測種子集合完全互斥（`overlap = 0`）。
3. **訓練資料與建模方法缺陷（重要限制）**：
   - **特徵與評估雙重受 `landings()` 誤判汙染**：訓練資料（186,514 個狀態，來自 `tail_value` 480 局與 `pivotal` 180 局）的 `profile()` 特徵，以及線上 `after_value()` 皆使用未修補的 `landings()`。這直接導致 Reach 在 index 112 turn 110 將一個非法 5th-kick `S` 消行計入高分，主動做出蓋洞失誤。
   - **樣本高度相關與目標失配**：平均每局取樣約 283 個高度相關的連續狀態，且標籤 `Y` 為 on-policy 未來 14 顆挖掘量，並非同一局面下「不同動作間的反事實差值（action advantage）」。因此離線 AUC（0.835 / 0.887）無法穩定轉化為線上配對勝率——144 局盲測中 Reach 相對 Pivot 僅 `+0.264` 行（95% CI `[-0.326, +0.896]`，61 勝 26 平 57 敗，不顯著）。

---

## 8. 保留產物與重現指令

本分支保留所有驗證程式、原始 JSON 數據與 V2 完整修正（含回歸測試）：

- 完整修正與回歸測試：`blockfish-engine/src/ai/flux.rs`
- 350,000 組差分模糊測試：`research/reach_audit/fuzz_landings.py` → `research/reach_audit/results/fuzz_landings.json`
- 32 組未揭露後續重現：`research/reach_audit/repro_interventions_32.py` → `research/reach_audit/results/repro_interventions_32.json`
- 全域修正對照評估（Flux 159 / Wide 166 / Pivot 167 + 40 局 × 4 策略）：`research/reach_audit/eval_global_fix.py` → `research/reach_audit/results/global_fix_eval.json`

重現指令：
```bash
# 1. 執行 Rust 單元測試與回歸測試（含水平 I y=5 盲區與 14,000 組隨機零偽陽性驗證）
cargo test --release --locked -p blockfish --features "reach-study split-study" --lib

# 2. 執行 350,000 組 V0 vs V1 vs V2 差分模糊測試
python3 research/reach_audit/fuzz_landings.py

# 3. 重現 32 組未揭露後續成對干預實驗
python3 research/reach_audit/repro_interventions_32.py

# 4. 重現 Flux 159 / Wide 166 / Pivot 167 與 40 局 x 4 策略全域修正對照
python3 research/reach_audit/eval_global_fix.py
```
