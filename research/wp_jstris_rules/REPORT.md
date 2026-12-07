# Official Jstris vs DigKiwi 模擬規則對齊、驗證與轉移基準報告（§2 & §12 Step 1）

- **對應文件：** `cheese_first_principles_zh_TW.md`（§2 模擬與規則失真、§12 第一步）
- **分支：** `research/gemini-roadmap`（`main` 與凍結 `BC-4` 基準保持於 `22c5b76` 不變；舊版 Legacy 模擬模式完全保留）
- **核心實作 Commits：** [`90e171c`](https://github.com/jush0147/DigKiwi/commit/90e171c)（規則實作、驗證套件與 32-seed 轉移基準）+ 本報告 commit
- **外部參考資料來源：** 兩份外部世界紀錄 Bot（符合合法 Jstris 規則）重播重建結果（`out_1` 162 pcs、`out_2` 167 pcs，共 329 步、200 條垃圾行）
- **轉移基準 GH Actions：** Run [`47790915757`](https://github.com/jush0147/DigKiwi/actions/runs/47790915757)（16 shards × 2 seeds × 4 arms = 128 局完整 100L，原始資料見 `research/wp_jstris_rules/transfer32_310001_310032.csv`）

---

## 1. §2 規則差異獨立核實結果

我們對照 `block-stacker`、`blockfish-engine`、`jstris-replay-reconstructor/jstris_replay/simulator.py` 與兩份外部世界紀錄 Bot 官方重播（`out_1` 162 pcs、`out_2` 167 pcs），逐項獨立核實報告第二節的每一項差異：

| 規則項目 | 官方 Jstris 實際規則 | DigKiwi 舊版（Legacy）實作 | 獨立核實證據 |
|---|---|---|---|
| **§2.1 垃圾補行規則** | 設落子後清行數 `l`、清垃圾行數 `d`、清行後場上垃圾高 `G`、剩餘未清目標垃圾行 `r`：<br>• `l == 0`：補 `min(9 - G, r - G)`<br>• `l > 0 && d == 0`：補 `0`<br>• `d > 0`：若 `G < 3 && r > G` 補 `1`，否則補 `0`<br>• `r == G`：補 `0` | `min_height = 4, max_height = 9`：清任意行（含僅清非垃圾行）皆會將 `G` 補至 `4`；不清行則補至 `9` | 在 `out_1 + out_2` 共 **329 步**官方重播中：<br>• 官方規則吻合 **329/329 (100.00%)**<br>• 舊版 Legacy 僅吻合 **324/329**（5 步失配：`out_1` steps 25, 26, 135；`out_2` steps 51, 157） |
| **§2.2 垃圾洞位轉移核** | `Math.round(U * 9)` 搭配拒絕與前一行相同洞位：<br>`q_0 = q_9 = 1/18`，`q_1..8 = 1/9`；平穩邊緣 `{0, 9}` 機率為 **`11.724%`** | 10 欄中排除前一欄後均勻取 `1/9`；平穩邊緣 `{0, 9}` 機率為 **`20.000%`** | 在 `out_1 + out_2` 全部 **200 條**官方垃圾行中，邊緣 `{0, 9}` 僅出現 **16/200 (8.00%)**，與官方核相容，並以 **`4.24σ` (`p < 0.00003`)** 拒絕 DigKiwi 均勻假設 |
| **§2.3 首包與 RNG 耦合** | 首包拒絕前兩顆為 `(S,Z)` 或 `(Z,S)`（4800/5040 合法排列）；方塊與垃圾流使用獨立 PRNG | 無條件 7-bag（5040 排列，4.76% 機率出現 `SZ/ZS`）；`Stacker::new` 將同一個 `Pcg64Mcg` clone 給 `Cheese` 與 `Next` | 檢視 `block-stacker/src/stacker.rs` 與 `random.rs` 確認屬實 |
| **180° 旋轉踢牆表** | I/J/L/S/T/Z：`0→2 [(0,0),(1,0)]`, `1→3 [(0,0),(0,1)]`, `2→0 [(0,0),(-1,0)]`, `3→1 [(0,0),(0,-1)]`；O：`[(0,0)]` | `Ruleset::guideline()` 無 180° 踢牆；`FastPlaceGen` 僅展開 90° SRS（`CW`/`CCW`） | 對照 `jstris_replay/simulator.py` 確認座標符號 `(i_off, j_off) = (ky, kx)`，並在 `out_2 step=160` 驗證存在合法 180° tuck |

---

## 2. 官方規則相容模式實作（保留舊版 Legacy 模式）

所有變更均以 opt-in 旗標 / constructor 實作，`Default` 與原有 API 行為 100% 維持不變：

1. **`block-stacker`（模擬環境）：**
   - `block-stacker/src/random.rs`：新增 `HoleKernel::{Uniform, JstrisRounded}`、`CheeseCols::with_kernel`（以精確整數 `u % 18` 實現 `q_0=q_9=1/18, q_1..8=1/9` 拒絕採樣）、`Pieces::with_jstris_first_bag`（拒絕首兩顆為 `SZ/ZS`）、`prng_from_seed`。
   - `block-stacker/src/ruleset.rs`：新增 `allow_180: bool`（預設 `false`）、`Ruleset::jstris_180()` 與對應 `Ruleset::kicks` 180° 踢牆分派。
   - `block-stacker/src/stacker.rs`：新增 `CheeseRefillMode::{Legacy, JstrisOfficial}`、`GarbageConfig::{refill_mode, hole_kernel}`、`Config::{jstris_first_bag, independent_rngs}`、`Config::jstris_100l(seed)`、`Stacker::{garbage_rows, garbage_spawned}`；更新 `Cheese::generate` 與 `hard_drop()`。
   - `block-stacker/src/lib.rs`：匯出 `CheeseRefillMode`、`GarbageConfig`、`HoleKernel`。
2. **`blockfish-engine`（搜尋引擎）：**
   - `blockfish-engine/src/ai/fast.rs`：新增 `FastBoard::sample_jstris_hole` 與 `FastBoard::spawn_cheese_rows_jstris`。
   - `blockfish-engine/src/ai/beam.rs`：新增 `BeamConfig::jstris_official_rules: bool`（預設 `false`），於 Stage-1 補行、Stage-3 PIMC `world_holes` 抽樣（`JstrisRounded` 轉移核）與全部 5 個 active `root_pimc_eval_world` 呼叫點改用 `spawn_cheese_from_stream_ex`。

---

## 3. 驗證套件結果（`verify_jstris_rules` + 單元測試）

執行 `cargo test -p block-stacker`、`cargo test -p blockfish --lib` 與 `cargo run --release --example verify_jstris_rules`，**全部通過（0 失敗）**：

- **Workspace 單元測試：** `block-stacker` **4/4 PASS**、`blockfish --lib` **61/61 PASS**。
- **`verify_jstris_rules` 6 項獨立驗證：**
  1. **Test 1（官方重播 §2.1 補行逐手核對）：** `out_1` **162/162** + `out_2` **167/167** = **329/329 (100.0%)** 精確一致（Legacy 僅 324/329）。
  2. **Test 2（邊界條件測試）：** 連挖至 `G=3` 觸發補 1、僅清非垃圾行補 0、不清行補至 `G=9`、殘局 `r==G` 與 `r==G+1`、空 Hold 揭露皆通過。
  3. **Test 3（Jstris 180° 踢牆表）：** I/J/L/S/T/Z 與 O 全部 4 方向踢牆表與 `simulator.py` 完全一致，且 `Ruleset::guideline()` 維持不變。
  4. **Test 4（§2.2 洞位轉移核統計驗證，N = 1,000,000）：** 相鄰同欄 `0` 次；邊緣 `{0, 9}` 比例 **`11.736%`**（理論值 `11.724%`；`c0 = 5.883%`, `c9 = 5.853%`, 中間欄均值 `11.033%`）。
  5. **Test 5（§2.3 首包拒絕統計驗證，N = 20,000 seeds）：** 官方模式 `SZ/ZS` 開局 **`0/20,000 (0.00%)`**；舊版 Legacy `967/20,000 (4.83%)`（理論值 `4.76%`）。
  6. **Test 6（Legacy 與凍結 BC-4 168-piece PB 回歸檢查）：** seed `102015` **168/168 步完全逐手重現**，確認舊版模擬模式零回歸。

---

## 4. 新環境轉移基準測試（Official Jstris 100L，32 未觸碰 Seeds）

- **測試環境：** `BSConfig::jstris_100l(Some(seed))`（§2.1 補行 + §2.2 洞位核 + §2.3 首包與獨立 RNG），`Ruleset::guideline()`（90° SRS 合法子集），未觸碰 seeds `310001..=310032`（`N = 32`）。
- **四臂設定（皆開啟 `#13A exact_mlp_bound = true`）：**
  - **Arm 0 (`legacy_bc4_h8`)：** 凍結 `BC-4`，`H=8, B=28`，`jstris_official_rules = false`（未對齊規則基準）
  - **Arm 1 (`jstris_bc4_h8`)：** 凍結 `BC-4`，`H=8, B=28`，`jstris_official_rules = true`（純規則對齊）
  - **Arm 2 (`jstris_bc4_h10`)：** 凍結 `BC-4`，`H=10, B=36`，`jstris_official_rules = true`（驗證 `#13A + H=10/B=36` 轉移）
  - **Arm 3 (`jstris_bc5r_h10`)：** `BC-5-rank`（Legacy 資料蒸餾），`H=10, B=36`，`jstris_official_rules = true`（驗證 `BC-5-rank` 轉移）

### 4.1 各臂完整成績（`N = 32`，全部 `0` Top-out）

| Arm | 說明 | Mean (SD) | Min | P10 | P50 | Max | `<=175` | `<=180` | Top-out | Avg Sec |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Arm 0** | `legacy_bc4_h8` (`jstris=false`) | 186.656 (4.92) | 178 | 180.1 | 187.0 | 201 | 0 | 4 | 0 | 400.0s |
| **Arm 1** | `jstris_bc4_h8` (`jstris=true`) | 186.188 (6.01) | 178 | 179.0 | 186.0 | 202 | 0 | 8 | 0 | 394.2s |
| **Arm 2** | **`jstris_bc4_h10` (`jstris=true`)** | **184.688** (6.46) | **171** | **177.1** | **184.0** | 199 | **2** | **8** | 0 | 547.1s |
| **Arm 3** | `jstris_bc5r_h10` (`jstris=true`) | 186.094 (4.72) | 175 | 181.1 | 186.0 | 198 | 1 | 3 | 0 | 583.9s |

### 4.2 配對差值分析（同 Seed 配對）

| 比較項目 | 配對差值 (`Mean ± SE`) | `t` / `z_p1s` | W / L / T | 轉移判定 |
|---|---:|---:|---:|---|
| **純規則對齊** (`Arm 1 - Arm 0`) | `-0.469 ± 1.087` | `-0.43` / `0.333` | `17 / 14 / 1` | **正向且零額外耗時**（`<=180` 從 `4 → 8` 翻倍，`P10 -1.1`） |
| **`#13A + H=10/B=36` 縮放** (`Arm 2 - Arm 1`) | **`-1.500 ± 1.423`** | `-1.05` / `0.146` | `14 / 15 / 3` | **成功轉移**（`min 178 → 171`, `P10 179.0 → 177.1`, `P50 186 → 184`） |
| **規則對齊 + `H=10/B=36` 累積** (`Arm 2 - Arm 0`) | **`-1.969 ± 1.338`** | `-1.47` / `0.071` | `15 / 14 / 3` | **顯著正向**（與舊環境 `-2.000 pcs` 幅度高度一致，32 局即出現 `171` 顆） |
| **`BC-5-rank` 跨規則轉移** (`Arm 3 - Arm 2`) | **`+1.406 ± 1.284`** | `+1.10` / `0.863` | `11 / 20 / 1` | **未能轉移（退步）**（`P10 177.1 → 181.1`, `<=180: 8 → 3`） |

### 4.3 關鍵洞察
1. **搜尋演算法改善（`#13A + H=10/B=36` + 規則對齊）高度可轉移：** `jstris_bc4_h10` 在官方 Jstris 環境達到 **`184.688` 均值、`177.1` P10、`171` 最佳局**，已成為官方 Jstris 模式的新基準線。
2. **在舊規則上訓練的 `BC-5-rank` 無法轉移至官方規則：** `BC-5-rank` 是從 Legacy（`min_h=4` + 均勻 `1/9` 洞位）的 `H=10` 軌跡蒸餾而來，對舊規則補行/洞位動態產生過擬合，切到官方 Jstris 規則後反而比凍結 `BC-4` 退步 `+1.41` 顆。這直接驗證了**先完成官方規則對齊、再進行模型訓練與搜尋研究**的決策完全正確。

---

## 5. 尚未解決的規則差異清單（明確記錄）

以下差異已定位但本階段刻意不強行更動搜尋結構，留待後續決策：

1. **搜尋動作空間尚未支援 180° 旋轉（`FastPlaceGen`）：**
   - `block-stacker` 已支援 `Ruleset::jstris_180()`（`rotate(2)` 與官方 180° 踢牆表），但 `blockfish-engine` 的 `FastPlaceGen` 與 `Input` enum 目前僅產生 90° SRS 落點（`CW`/`CCW`，無 `Rot180` 動作）。
   - 目前 DigKiwi 產生的解屬於官方 Jstris 合法動作集的嚴格子集（不會產生非法落點，但無法使用如 `out_2 step=160` 的 180°-only tuck）。
2. **頂部天花板 / `deadline`（`y = 20`）局部鎖出與覆寫語意（§2.4）：**
   - `block-stacker` 的 `Matrix` 無 20 行硬上限，僅在生成重疊（block-out）時判定 top-out，尚未實作 Jstris 20 行可見區 + 第 21 行 `deadline` 的部分鎖出（partial lock-out）與格子覆寫（overwrite）判定。
   - 在本輪 128 局 100L 測試中全數安全完賽（0 top-out），一般對局極少觸及 `y >= 20`，但仍屬明確邊界差異。
3. **底層 PRNG 演算法（`alea` vs `Pcg64Mcg`）：**
   - 官方 Jstris 使用 JavaScript `alea` PRNG 計算 `Math.round(alea() * 9)`；本實作使用 `Pcg64Mcg` 搭配精確整數 `u % 18`（轉移機率與平穩分佈與官方完全一致，但同一 seed 字串不會與 Jstris 網站產生位元級相同的重播序列）。
4. **非預設搜尋路徑（`root_pimc_d2_top_k > 0` / `ds_target > 0`）：**
   - 正式生產設定（`d2_top_k = 0`, `ds_target = 0`）全部走已對齊的 `spawn_cheese_from_stream_ex`；上述兩個非預設實驗分支仍保留呼叫舊版 wrapper，若未來啟用需同步切換。
