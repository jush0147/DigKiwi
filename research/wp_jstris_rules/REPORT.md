# Official Jstris vs DigKiwi 模擬規則對齊、完整驗證與轉移基準報告（§2 & §12 Step 1）

- **對應文件：** `cheese_first_principles_zh_TW.md`（§2 模擬與規則失真、§12 第一步）
- **分支：** `research/gemini-roadmap`（`main` 與凍結 `BC-4` 基準保持於 `22c5b76` 不變；舊版 Legacy 模擬模式完全保留）
- **外部參考資料來源：** 兩份外部世界紀錄 Bot（符合合法 Jstris 規則）重播重建結果（`out_1` 162 pcs、`out_2` 167 pcs，共 329 步、200 條垃圾行、50 次 `ROTATE_180`）
- **轉移基準 GH Actions：** Run [`47790915757`](https://github.com/jush0147/DigKiwi/actions/runs/47790915757)（16 shards × 2 seeds × 4 arms = 128 局完整 100L，原始資料見 `research/wp_jstris_rules/transfer32_310001_310032.csv`）
- **新環境暫定基準：** `BC-4 + H=10, B=36 + #13A + jstris_official_rules`（32 seeds 均值 `184.688`、P10 `177.1`、最佳 `171` 顆）

---

## 1. §2 規則差異獨立核實與實作對照

我們對照 `block-stacker`、`blockfish-engine`、`jstris-replay-reconstructor/jstris_replay/{simulator.py,rng.py}` 與兩份外部世界紀錄 Bot 官方重播（`out_1`、`out_2`），逐項完成核實與 opt-in 實作（所有 Legacy `Default` 行為 100% 保留）：

| 規則項目 | 官方 Jstris 實際規則 | DigKiwi 舊版（Legacy） | 官方相容模式實作 |
|---|---|---|---|
| **§2.1 垃圾補行規則** | `l==0` 補 `min(9-G, r-G)`；`l>0 && d==0` 補 `0`；`d>0` 僅於 `G<3 && r>G` 補 `1`；`r==G` 補 `0` | `min_h=4, max_h=9`（任意清行皆補至 4） | `CheeseRefillMode::JstrisOfficial` + `FastBoard::spawn_cheese_rows_jstris`；**統一 `beam.rs` 全部搜尋路徑**（移除舊版硬編碼 wrapper，含 `Stage-1`、`Stage-3 PIMC`、`d2_prepped`、`rollout_greedy_crn`、`rollout_7bag`、`pimc`、`root_pimc_eval_world_ds`） |
| **§2.2 垃圾洞位轉移核** | `Math.round(U * 9)` 拒絕重複：`q_0=q_9=1/18, q_1..8=1/9`；平穩邊緣 `{0,9}` 機率 **`11.724%`** | 10 欄均勻排除前一欄（`1/9`）；平穩邊緣 **`20.000%`** | `HoleKernel::JstrisRounded` + `FastBoard::sample_jstris_hole`（精確整數 `u % 18` 拒絕採樣）；官方重播 200 行邊緣 `16/200 (8.00%)`，以 `4.24σ (p < 0.00003)` 拒絕均勻假設 |
| **§2.3 首包與 RNG 機制** | 見第 3 節 PRNG 專門核實 | 無條件 7-bag；方塊與垃圾流 clone 同一個 `Pcg64Mcg` | `Pieces::with_jstris_first_bag` + `Config::independent_rngs = true`（`rng_seed ^ 0x9E3779B97F4A7C15` 獨立垃圾流） |
| **§2.4 天花板、`deadline` 與頂出** | 20 行可見矩陣 (`y=0..19`) + 1 行 `deadline` (`y=20`)；`y>=21` 丟棄；落鎖僅全數 `y>=20` 觸發 lock-out；寫入 `deadline` 不覆寫既佔格；spawn 於 `y=19` 碰撞時上移 1 格，若與 `deadline` 重疊觸發 block-out；垃圾推升將 `y=19` 推入 `deadline` | 無 20 行硬上限；僅檢查生成重疊 | `Config::jstris_ceiling = true`（`Config::jstris_100l` 預設開啟），於 `Stacker::{spawn, hard_drop, cheese, push_garbage_line}` 完整還原 `deadline`、partial/full lock-out、no-overwrite、deadline 消行與 block-out |
| **180° 旋轉與實際執行** | I/J/L/S/T/Z：`0→2 [(0,0),(1,0)]`, `1→3 [(0,0),(0,1)]`, `2→0 [(0,0),(-1,0)]`, `3→1 [(0,0),(0,-1)]`；O：`[(0,0)]` | `Ruleset::guideline()` 與 `FastPlaceGen` 僅 90° SRS | 完整貫通 `Ruleset::jstris_180()`、`Input::Rot180`、`ShapeTable::jstris_180()`、`FastShapeTable::jstris_180()`、`FastPlaceGen`、`PlaceFinder`、`FinesseFinder`、`StackerExt::input` 與 `FastAI::new`（`jstris_official_rules=true` 自動啟用；Legacy 維持 `n_kicks_180==0` 零開銷） |

---

## 2. 完整 8 項驗證套件結果（`verify_jstris_rules` + Workspace 單元測試）

執行 `cargo test -p block-stacker`、`cargo test -p blockfish --lib` 與 `cargo run --release --example verify_jstris_rules`，**全部通過（0 失敗）**：

- **Workspace 單元測試：** `block-stacker` **4/4 PASS**；`blockfish --lib` **62/62 PASS**（含新增 `test_fast_places_match_place_finder_jstris_180` 於 300 個隨機起司盤面驗證 `FastPlaceGen == PlaceFinder`）。
- **`verify_jstris_rules` 8 項獨立驗證：**
  1. **Test 1（官方重播端到端逐手驗證）：** 在 `Stacker`（`Ruleset::jstris_180()`, `jstris_ceiling=true`）上逐手重放 `out_1`（162 步）與 `out_2`（167 步）共 **329/329 步 (100.0%)**：
     - 回合起點觀測（`active_piece`、`hold`、`previews`、`20×10` 盤面、`garbage_height`）全數精確吻合；
     - 完整執行包含 **50 次 `ROTATE_180`** 的真實操作序列；
     - 消行後 `20×10` 盤面逐格（200 格）精確吻合、`lines_cleared` 與 `ds` 精確吻合；
     - §2.1 補行數量 **329/329 (100.0%)** 吻合（舊版 Legacy 僅 324/329），推入重播洞位後之補行後 `20×10` 盤面逐格精確吻合。
  2. **Test 2（`FastPlaceGen` + `FinesseFinder` + `StackerExt` 180° 端到端驗證）：**
     - `jstris_180()` 模式下 **329/329 步**皆可由 `FastPlaceGen` 生成、由 `FinesseFinder` 還原合法按鍵序列並透過 `StackerExt` 執行至精確目標盤面；
     - 同時明確定位 **`out_2 step=160`（L 方塊 180°-only tuck）**：在 90° SRS 下不可達，在 `jstris_180()` 下可達且 `FinesseFinder` 正確輸出 `Input::Rot180` 並執行到位。
  3. **Test 3（§2.4 天花板、`deadline`、lock-out 與 block-out 驗證）：** 逐項驗證 partial lock-out（不立即 top-out 且 `y=20` 寫入 `deadline`）、`deadline` 不覆寫既佔格、full lock-out（全 4 格 `y>=20` 觸發 top-out）、spawn 與 `deadline` 重疊觸發 block-out、垃圾推升將 `y=19` 推入 `deadline`、以及消行時 `deadline` 下拉至 `y=19`。
  4. **Test 4（§2.1 補行邊界測試）：** `G=3`、僅清非垃圾行補 0、不清行補至 `G=9`、殘局 `r==G` / `r==G+1`、空 Hold 揭露全數通過。
  5. **Test 5（180° 踢牆表）：** `block-stacker::Ruleset::jstris_180()` 與 `blockfish::shape::jstris_180()` 全數通過，且 `guideline()`/`srs()` 未受影響。
  6. **Test 6（§2.2 洞位核統計，N = 1,000,000）：** 相鄰同欄 `0` 次，邊緣 `{0, 9}` 佔比 **`11.736%`**（理論 `11.724%`）。
  7. **Test 7（§2.3 首包與獨立 RNG，N = 20,000）：** 官方模式 `SZ/ZS` 開局 **`0/20,000`**（Legacy `4.83%`），且方塊與垃圾流 PRNG 獨立。
  8. **Test 8（Legacy 凍結 BC-4 168-piece PB 回歸）：** seed `102015` 逐手重現 **168/168 步**，零回歸。

---

## 3. 官方 PRNG 聯合分布與初始化機制核實（精確重現 vs 理想化隨機模型）

我們直接核實了 `jstris-replay-reconstructor/jstris_replay/{rng.py,simulator.py}` 與兩份官方重播的 `metadata.json`（`out_1`：`v=3.3, seed="zglrnd"`；`out_2`：`v=3.3, seed="cktcp"`）：

1. **精確重現模型（Exact Replay Reproduction，用於驗證與重播重建）：**
   - **方塊流：** Jstris 使用 Johannes Baagøe 的 **`AleaPRNG(seed)`** 驅動 7-bag（`BagRandomizer`），我們已實測 `AleaPRNG("zglrnd")` 與 `AleaPRNG("cktcp")` 精確重現 `out_1` 與 `out_2` 的開局方塊序列（`['Z','I','T','J','L','S']` 與 `['J','I','L','S','Z','O']`）。
   - **版本差異細節（`v < 3.3` vs `v >= 3.3`）：** 在 `simulator.py:599-606` 中，Cheese Race（`pmode == 3`）的初始佇列 `SZ/ZS` 交換條件為 `version < 3.3`；在 `v == 3.3` 的官方重播中不再進行該交換（因此若要做位元級重播重現，必須依重播 `version` 與 `AleaPRNG(seed)` 執行）。
   - **垃圾洞位流：** 官方 Jstris 實戰中，Cheese 垃圾洞位並非由方塊的 `AleaPRNG(seed)` 生成，而是由獨立的 `Math.round(Math.random() * 9)`（搭配拒絕重複）產生，這也是重播檔案必須在 `events.json` 逐條記錄 `GARBAGE_ADD` 事件的原因。
2. **理想化官方隨機模型（Idealized Official Jstris Stochastic Model，用於大規模基準與演算法評估）：**
   - 使用獨立的 `Pcg64Mcg` 分別驅動方塊流（`seed`）與垃圾流（`seed ^ 0x9E3779B97F4A7C15`），兩流統計完全獨立（消除 Legacy 舊版 clone 同一個 PRNG 的 #8 耦合偏差）。
   - 垃圾洞位使用精確整數 `u % 18` 拒絕採樣，其一步轉移矩陣與平穩分布（`q_0=q_9=1/18, q_1..8=1/9`、邊緣 `11.724%`）與官方 `Math.round(U * 9)` 數學等價。
   - `Config::jstris_first_bag` 提供開關控制首包是否拒絕 `SZ/ZS`（預設於 `jstris_100l` 開啟以對應 §2.3，亦可關閉以對應 `v=3.3` 無條件 7-bag）。
   - **區分原則：** 凡需與特定官方重播做位元級對照，皆以 `AleaPRNG(seed)` + 重播 `GARBAGE_ADD` 為準；凡進行統計基準與演算法比較，則以理想化官方隨機模型為準（因 `Pcg64Mcg` 與 `AleaPRNG` 在相同 `u64`/字串 seed 下不具位元級對應，但聯合分布一致）。

---

## 4. 新環境轉移基準測試（Official Jstris 100L，32 未觸碰 Seeds）

- **對局環境（全部 4 Arms 共用同一官方新規則環境）：** `BSConfig::jstris_100l(Some(seed))`（§2.1 補行 + §2.2 洞位核 + §2.3 首包與獨立 RNG），`Ruleset::guideline()`（90° SRS 合法子集；180° 搜尋支援於本輪基準後補齊），未觸碰 seeds `310001..=310032`（`N = 32`）。
- **四臂設定（皆在官方新規則環境對局，且皆開啟 `#13A exact_mlp_bound = true`）：**
  - **Arm 0 (`legacy_bc4_h8`)：** **對局環境為官方新規則**；僅搜尋引擎內部模擬使用舊規則（`jstris_official_rules = false`），模型 `BC-4`，`H=8, B=28`（規則失配基準）。
  - **Arm 1 (`jstris_bc4_h8`)：** 對局環境為官方新規則；搜尋引擎內部模擬對齊官方新規則（`jstris_official_rules = true`），模型 `BC-4`，`H=8, B=28`（純規則對齊）。
  - **Arm 2 (`jstris_bc4_h10`)：** 對局環境與搜尋皆為官方新規則，模型 `BC-4`，`H=10, B=36`（驗證 `#13A + H=10/B=36` 轉移；**新環境暫定基準**）。
  - **Arm 3 (`jstris_bc5r_h10`)：** 對局環境與搜尋皆為官方新規則，模型 `BC-5-rank`（舊規則資料蒸餾），`H=10, B=36`（驗證 `BC-5-rank` 跨規則轉移）。

### 4.1 各臂完整成績（`N = 32`，全部 `0` Top-out）

| Arm | 對局環境 | 搜尋設定（皆含 `#13A`） | Mean (SD) | Min | P10 | P50 | Max | `<=175` | `<=180` | Avg Sec |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **Arm 0** | **官方新規則** | `BC-4`, `H=8, B=28`, **搜尋 `jstris=false`（舊規則模擬）** | 186.656 (4.92) | 178 | 180.1 | 187.0 | 201 | 0 | 4 | 400.0s |
| **Arm 1** | **官方新規則** | `BC-4`, `H=8, B=28`, 搜尋 `jstris=true` | 186.188 (6.01) | 178 | 179.0 | 186.0 | 202 | 0 | 8 | 394.2s |
| **Arm 2** | **官方新規則** | **`BC-4`, `H=10, B=36`, 搜尋 `jstris=true`（暫定基準）** | **184.688** (6.46) | **171** | **177.1** | **184.0** | 199 | **2** | **8** | 547.1s |
| **Arm 3** | **官方新規則** | `BC-5-rank`, `H=10, B=36`, 搜尋 `jstris=true` | 186.094 (4.72) | 175 | 181.1 | 186.0 | 198 | 1 | 3 | 583.9s |

### 4.2 配對差值分析（同 Seed 配對）

| 比較項目 | 配對差值 (`Mean ± SE`) | `t` / `z_p1s` | W / L / T | 轉移判定 |
|---|---:|---:|---:|---|
| **純搜尋規則對齊** (`Arm 1 - Arm 0`) | `-0.469 ± 1.087` | `-0.43` / `0.333` | `17 / 14 / 1` | **正向且零額外耗時**（`<=180` 從 `4 → 8` 翻倍，`P10 -1.1`） |
| **`#13A + H=10/B=36` 縮放** (`Arm 2 - Arm 1`) | **`-1.500 ± 1.423`** | `-1.05` / `0.146` | `14 / 15 / 3` | **成功轉移**（`min 178 → 171`, `P10 179.0 → 177.1`, `P50 186 → 184`） |
| **搜尋規則對齊 + `H=10/B=36`** (`Arm 2 - Arm 0`) | **`-1.969 ± 1.338`** | `-1.47` / `0.071` | `15 / 14 / 3` | **顯著正向**（新環境暫定基準 `184.688`、最佳 `171` 顆） |
| **`BC-5-rank` 跨規則轉移** (`Arm 3 - Arm 2`) | **`+1.406 ± 1.284`** | `+1.10` / `0.863` | `11 / 20 / 1` | **未能轉移（退步）**（舊規則資料過擬合；暫停 BC 系列訓練） |
