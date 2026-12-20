# DigKiwi 數學結構與演算法本質獨立研究報告

**目標問題**：Jstris 100L Cheese Race（10 欄、20 可視列 + 第 20 列 `deadline`、官方 9/3 補垃圾規則、`JstrisRounded` 洞位轉移、7-bag `reject` 首袋、SRS 90° + Jstris 180° 踢牆、嚴格 `Next-5` 與純 CPU 合法操作）  
**研究分支**：`research/math-structure-study`（自 `main` `0bc5b2f` 分支，**完全不修改既有檔案與成果**）  
**程式碼與數據根目錄**：`research/math_structure/`（獨立 Rust workspace `digkiwi-math-study`，不更動根目錄 `Cargo.toml` / `Cargo.lock`）

> [!IMPORTANT]
> **適用範圍標記規範**  
> 本報告所有定理、界限與實驗均嚴格標註其物理與資訊假設邊界，避免跨模型誤推：
> - **`[Exact Real-Physics W=4/W=6 MDP]`**：縮窄寬度但保留真實 7 種四連方塊（含直立 `I`）、真實消行下沉、相鄰洞位不重複及確定性溢位恢復鏈（`K_reset = 6`）的精確馬可夫決策過程。
> - **`[10-Col Full-Info Relaxation]`**：完整 10 欄幾何鬆弛與全資訊／有限序列不可滿足性（UNSAT）認證器（所有定理皆為**健全必要條件**，絕不產生假 UNSAT）。
> - **`[10-Col Strict Legal Next-5 Official 180°]`**：經 Neon 審查之官方規則 `Stacker`、嚴格 `Current + Hold + Next-5`、純 CPU 合法按鍵（`FinesseFinder` 驗證）。

---

## 執行摘要（Executive Summary）

既有 DigKiwi 研究已在搜尋、估值與統計驗證上取得極紮實的進度（`Flux`、`Kite`、`Tilt`、`bounded`、`full_bounds` 與 Neon 審查）。本研究跳脫既有工程路線，從**組合結構、對稱性、精確隨機控制、資訊鬆弛對偶性、以及大偏差理論**四個尚未在 `research/` 中被系統探索的方向切入，獲得以下主要發現（包含正面突破與誠實的負面／邊界結果）：

1. **組合下界與二分圖／柱阻耦合不等式（Chapter 1）**：
   - 在 `FastShapeTable::jstris_180()` 下，精確挖掘朝向總數為 **`10`** 種（非 11 種）；邊緣洞位（col 0 缺 `S`、col 9 缺 `Z`）僅有 `5` 種可行挖掘朝向，較內欄（col 2..7）少一半。
   - **$\mathbb{Z}_2$ 左右鏡像審計**證實：Jstris 180° 踢牆與接地幾何鬆弛皆**嚴格鏡像等變**（0 不符），但**生成位置**（因 10 欄偶數寬度的左偏生成，5 筆不符）與 **SRS 90° 踢牆**（`I` 方塊全部 8 組 90° 轉移不符）破壞了精確 $\mathbb{Z}_2$ 對稱。
   - 提出並驗證四層健全剪枝：**定理 1.1（方塊–洞位二分圖匹配）**、**定理 1.2（柱阻封頂容量下界）**、**定理 1.3（耦合柱阻–尾段 `O` 供給不等式）**、**定理 1.4（第 0 列沉積上界）**。通過 16,000 組窮舉 Hold-1、Flux 159 與兩筆 160–161 顆見證局重播，**0 次假 UNSAT**。
   - **Exp 1A（200 題有限 9L 認證，`EXP1A_LIMIT=300000`）**：相較同預算基準，封閉題數自 `25/200` 躍升至 **`53/200`**（**甚至超越既有 `full_bounds` 在 200 萬節點上限下的 `47/200`**！），嚴格提升 `106/200` 題下界（均幅 `+0.565` 顆、最高 `+2` 顆），在 475 個共同 UNSAT 預算上達到 **`8.502×`** 幾何平均工作量加速；與原始 2M 下界相比，36 題更緊、僅第 79 題少 1 顆。
   - **Exp 1B（600 局 Neon-baseline 100L 無損早停）**：定理 1.3 在 `72,057` 手中觸發 `340` 次額外早停，於 `Flux`（`159/300` 局提前，平均省 `1.09`、最多 `8` 手）與 `Kite`（`181/300` 局提前，平均省 `1.22`、最多 `7` 手）上嚴格支配既有 `U_nonO` 停損。

2. **精確真實物理 Cheese Race MDP、Burgiel 存活審計與資訊價值（Chapter 2）**：
   - **Burgiel（1997）存活審計**：在 i.i.d. 均勻 7 種方塊到達與嚴格有界帽高（零頂出）下，`(W=4, H=3)`、`(W=5, H=3)`、`(W=6, H=2)` 的 100% 抗對抗存活類別數皆為 **`0`**（`(W=6, H=3)` 展開至 6,469 個帽頂觸及 30k 上限亦為 0）。
   - 加入確定性溢位恢復鏈（`K_reset = 6`）建立可解之精確遍歷 MDP（`W=4, H=3` 共 `1,702` 個帽頂，恢復鎖比例 `23.70%`；`W=6, H=2` 共 `2,446` 個帽頂，恢復鎖比例 `49.27%`）。
   - 在 `(W=4, H=3)` 上精確量化**資訊價值（Value of Information）**：`Hold-0, k=0` 耗費 **`5.966`** 顆/行 → `Hold-1, k=0` 降至 **`3.652`** 顆/行（**-38.8%**）→ `Hold-1, k=1` 降至 **`2.957`** 顆/行（再降 **-19.0%**）→ 全知先知 Oracle 為 **`1.862 ± 0.013`** 顆/行。

3. **Brown–Smith–Sun 資訊鬆弛鞅對偶與 Strategy Fusion 隔離（Chapter 3）**：
   - **`[Exact Real-Physics W=4 MDP]`（Pillar 3A）**：強對偶誤差 `7.308e-12`、鞅零均值誤差 `4.441e-16`。在零誤差 `V*` 下，傳統 PIMC 隨預視深度 `H = 1→2→3→4→6` 單調退化（`3.460 → 3.770`，**`+0.309` 顆/行的純 Strategy Fusion 誤差**），而 **Dual-PIMC 在所有 `H` 上皆精確維持 `3.460333`**。在估值含噪（`σ ∈ {0.15, 0.35, 0.60}`）時，Dual-PIMC 於 **9/9** 組 `(σ>0, H≥2)` 實驗全面擊敗未懲罰 PIMC，並透過多步平均抑制葉節點雜訊。有限預算勝率對偶上界亦驗證精確緊緻性（無誤差 `V*` 完全重合真值，含噪 `σ=0.10` 時上界明顯變鬆）。
   - **`[10-Col Strict Legal Next-5 Official 180°]`（Pillar 3B，誠實的負面／零結果）**：在 64 個全新種子 × 12 配置（`768/768` 完賽，鞅零均值驗證 `3.898e-13`）上，將**單步 1-ply 啟發式 Flux 鞅懲罰**僅施加於 `depth == n` 並置於 `width = 48` 窄束內，並**未能**優於 `λ = 0`（各 `H` 上配對差 `Δ` 為 `+0.25` 至 `+2.61`）。這精準揭示實務瓶頸：當 `z_t` 僅為短視近似、漏掉後續洞位揭露，且與寬度受限的 beam 剪枝及 Kite `MARGIN` 投票交互作用時，額外變異會抵銷 Strategy Fusion 的消除收益。

4. **大偏差理論、動態風險敏感控制與 7-bag 自我放大律（Chapter 4）**：
   - **`[Exact Real-Physics W=4 MDP]`（Pillar 4A）**：求得受控 SCGF `Λ_D(β)` 與速率函數 `I(α)`（並誠實記錄 `β < 0` 時因 `max_a` 獎勵停滯循環 `Λ_D = 0` 造成的符號邊界現象；真正風險趨避挖掘須使用 `min_a`）。於 `R = 25, B = 30`（步調 `1.20`）下，動態指數傾斜 `DynTilt` 達全域最優勝率（`1.416e-7`）的 **`83.0%`**（`1.176e-7`），比均值最優 `MeanOpt`（`4.669e-8`）強 **`2.52×`**，全域最優相較均值最優達 **`3.03×`**。
   - **`[10-Col Strict Legal Next-5 Official 180°]`（Pillar 4B）**：
     - **7-bag 守恆與 `7/6` 自我放大律**：在 `N = 180` 對全新種子 × 3 凍結策略（共 540 局）中，**540/540 局精確滿足 `pieces = 100 + O_locks + nonO_Z`（誤差 `0`）**；且 `r(O_locks, nonO_Z) = +0.848` 至 `+0.884`，導出總局數標準差放大式 `SD(N) ≈ (7/6) · SD(nonO_Z)`，精準吻合實測（Flux `6.63` vs `6.64`、Kite `6.48` vs `6.46`、Tilt `5.57` vs `5.61`）。
     - **更新區塊負自相關與終局清算**：10 行區塊呈現穩定 lag-1 負自相關（`-0.153` 至 `-0.176`，變異膨脹比僅 `0.594–0.764`），且最後 10 行（`b9`）因停止補垃圾而清算帽頂，較中盤平均少 `1.17–1.90` 顆；在 20 行巨集區塊上，`Flux` 已完全去相關（`var_infl = 0.998, ac1 = -0.000`），而 `Kite`（`0.843`）與 `Tilt`（`0.733`）仍具長程均值回歸效應。`Tilt` 雖將 `SD` 從 `6.46` 壓縮至 `5.61`（消除 `max = 230` 爆盤，降至 `206`），但也壓抑了高變異的左尾探索。
     - **Exp 4B-2（100 個配對種子 × 5 模式）**：僅於根投票層做權重指數傾斜時，標準差呈嚴格單調變化（`averse_p0.5: 5.50` < `neutral_0.0: 5.53` < `seek_m0.5: 5.75` < `dyn_B175: 5.83` < `dyn_B161: 5.97`）；`dyn_B175` 取得最低平均顆數 `186.41`（`min = 171`），但 `dyn_B161` 因激進傾斜造成唯一 1 局頂出（`99/100`）。

---

## 第一章：組合下界、對稱性審計與認證器加速

對應程式碼：[`p1_bounds.rs`](file:///home/antigravity/jush0147/DigKiwi/research/math_structure/study/src/bin/p1_bounds.rs)  
數據輸出：[`p1_summary.json`](file:///home/antigravity/jush0147/DigKiwi/research/math_structure/results/p1_summary.json)、[`p1_full_bounds_200.csv`](file:///home/antigravity/jush0147/DigKiwi/research/math_structure/results/p1_full_bounds_200.csv)

### 1.1 精確挖掘足跡、邊緣懲罰與棋盤格奇偶性

由 [`audit_footprints`](file:///home/antigravity/jush0147/DigKiwi/research/math_structure/study/src/bin/p1_bounds.rs#L116-L170) 直接窮舉 `FastShapeTable::jstris_180()` 所有去重形狀矩陣，凡最低列（`row_masks[0]`）恰好含 1 格者方能從上方切入單洞垃圾列執行挖掘（`ds = 1`）。實測唯一挖掘朝向總數為 **`10`**（非 11），完整性質如下：

| 方塊 | 旋轉 `rot` | 框高×寬 | 洞位欄（框內） | `row_masks` | 可挖欄位 `valid_holes` | `row0` 沉積格數 | 框內奇偶差 `B-W` |
| :---: | :---: | :---: | :---: | :--- | :--- | :---: | :---: |
| `I` | 1 | 4×1 | 0 | `[1, 1, 1, 1]` | `0..9` (10 欄) | 1 | 0 |
| `T` | 1 | 3×2 | 0 | `[1, 3, 1]` | `0..8` (9 欄) | 2 | `+2` |
| `T` | 2 | 2×3 | 1 | `[2, 7]` | `1..8` (8 欄) | 3 | `-2` |
| `T` | 3 | 3×2 | 1 | `[2, 3, 2]` | `1..9` (9 欄) | 2 | `-2` |
| `S` | 1 | 3×2 | 1 | `[2, 3, 1]` | `1..9` (9 欄) | 2 | 0 |
| `Z` | 1 | 3×2 | 0 | `[1, 3, 2]` | `0..8` (9 欄) | 2 | 0 |
| `J` | 1 | 3×2 | 0 | `[1, 1, 3]` | `0..8` (9 欄) | 1 | 0 |
| `J` | 2 | 2×3 | 2 | `[4, 7]` | `2..9` (8 欄) | 3 | 0 |
| `L` | 2 | 2×3 | 0 | `[1, 7]` | `0..7` (8 欄) | 3 | 0 |
| `L` | 3 | 3×2 | 1 | `[2, 2, 3]` | `1..9` (9 欄) | 1 | 0 |

- **每方塊第 0 列最大沉積格數** `row0_max_deposit` (`[I, O, T, S, Z, J, L]`): **`[1, 0, 3, 2, 2, 3, 3]`**。
- **每欄可用挖掘朝向數** (`col 0..9`): **`[5, 9, 10, 10, 10, 10, 10, 10, 9, 5]`**。
  - **col 0**：總數 `5`（`[I:1, O:0, T:1, S:0, Z:1, J:1, L:1]`）—— **`S` 無法挖掘第 0 欄！**
  - **col 1**：總數 `9`（`[I:1, O:0, T:3, S:1, Z:1, J:1, L:2]`）
  - **col 2..7**：總數 `10`（`[I:1, O:0, T:3, S:1, Z:1, J:2, L:2]`）
  - **col 8**：總數 `9`（`[I:1, O:0, T:3, S:1, Z:1, J:2, L:1]`）
  - **col 9**：總數 `5`（`[I:1, O:0, T:1, S:1, Z:0, J:1, L:1]`）—— **`Z` 無法挖掘第 9 欄！**
- **奇偶性定理觀測**：在局部座標 `(ry + rx) mod 2` 下，僅 `T` 方塊會改變黑白格奇偶差（`|B-W| = 2`，全域符號隨中心座標 `(y, x)` 的 `(-1)^(y+x)` 翻轉），其餘六種方塊（含 `O`、`I`、`S`、`Z`、`J`、`L`）皆滿足 `B - W = 0`。因此單靠 `T` 供給上界即可對必須修補奇偶差的封閉空腔給出代價下界。

### 1.2 $\mathbb{Z}_2$ 左右鏡像等變性審計

在考慮狀態合併／神經網路資料增強之前，[`audit_z2_symmetry`](file:///home/antigravity/jush0147/DigKiwi/research/math_structure/study/src/bin/p1_bounds.rs#L210-L230) 逐項檢查 $x \mapsto 9 - x$ 與 $(S \leftrightarrow Z, J \leftrightarrow L, \text{CW} \leftrightarrow \text{CCW})$ 的精確鏡像等變性：

- **生成座標精確鏡像**：**`false`**（5 筆不符：`T`, `S`, `Z`, `J`, `L` 皆因 10 欄偶數寬度採用左偏生成欄 `[3, 4, 5]`，鏡像後落在 `[4, 5, 6]`）。
- **90° SRS 踢牆精確鏡像**：**`false`**（**8 筆不符，全數來自 `I` 方塊**：`0->1`, `0->3`, `1->2`, `1->0`, `2->3`, `2->1`, `3->0`, `3->2`）。
- **180° Jstris 踢牆精確鏡像**：**`true`**（0 不符）。
- **接地幾何鬆弛精確鏡像**：**`true`**（0 不符）。

> **演算法意義**：任何不依賴 `I` 方塊 SRS 踢牆精確順序與生成格頂出碰撞的幾何下界／鬆弛搜尋器，都可以安全使用 $\mathbb{Z}_2$ 鏡像等價類將狀態空間減半；但**精確合法按鍵搜尋與頂出敏感策略不可盲目假設 $\mathbb{Z}_2$ 嚴格對稱**（必須區分 `I` 踢牆與左偏生成）。

### 1.3 四層健全剪枝定理 `[10-Col Full-Info Relaxation]`

令當前剩餘需挖垃圾行數為 `rem`，剩餘鎖定預算為 `B = rem + w`（`w` 為可用於「非挖掘」鋪墊／清帽的手數），可見垃圾列自上而下為 $h_0, h_1, \dots, h_{g-1}$。在 Hold-1 機制下，完成 `B` 手最多存取 `B + 1` 顆來源方塊（含當前手持／Hold）。

1. **定理 1.1（方塊–洞位二分圖匹配必要條件）**：因 `col 0` 禁用 `{O, S}`、`col 9` 禁用 `{O, Z}`，其餘欄禁用 `{O}`，任意前 `rem` 個可見洞位所需的合法挖掘方塊必須與可用來源序列存在大小為 `rem` 的二分圖匹配。有限窗版以精確動態規劃檢查是否存在滿足邊緣禁用與 Hold-1 次序的可行指派。
2. **定理 1.2（柱阻封頂容量下界）**：定義可見洞位 `k` 的阻擋柱 $P(k)$ 為洞欄 $h_k$ 正上方連續被佔據的帽頂列集合（`k = 0` 時若 `(0, h_0)` 為空且兩側皆填滿，仍必須先清除第 1 列以上的封蓋，故安全延伸至 `start = 1`）。令 $S_k = \bigcup_{j=0}^k P(j)$，其缺格總數為 $E(S_k)$。因每次先前挖掘（最多 `k` 次）至多將 3 格沉積入 $S_k$（1 格必入垃圾洞），故在前 `k + 1` 次挖掘完成前所需非挖掘手數 $w_k$ 必滿足：
   $$4 w_k + 3 k \ge E(S_k) \implies w_k \ge w_{k,\min} := \left\lceil \frac{\max(0, E(S_k) - 3k)}{4} \right\rceil.$$
   若存在任一 $k$ 使 $w_{k,\min} > w$，則該分支必 UNSAT。（`T1.2` 在 Exp 1A 中單獨貢獻超過 **1.32 億次**剪枝！）
3. **定理 1.3（耦合柱阻–尾段 `O` 供給不等式）**：在完成第 `k` 洞挖掘（累積至少 $t_k = k + 1 + w_{k,\min}$ 手）之後，剩餘 $(w - w_{k,\min})$ 手必須吸收尾段來源 $[t_k + 1,\, B + 1)$ 中最少的 `O` 數量（減去至多 1 顆可留置於終局 Hold 的空間）：
   $$w \ge w_{k,\min} + \max\!\big(0,\; O_{\text{tail,min}}(k + w_{k,\min} + 2 \mathinner{..} B + 1) - 1\big).$$
   該式同時耦合了「早期空間瓶頸」與「後期方塊供給」，嚴格支配既有僅檢查總量的 `U_nonO` 上界。
4. **定理 1.4（第 0 列沉積上界）**：當 `k = 0` 且封蓋僅含第 0 列時，可直接用該步候選挖掘方塊的精確 `row0_max_deposit` 收緊所需鋪墊量。

**健全性驗證結果**（0 次假 UNSAT）：
- 窮舉 Hold-1 序列驗證（定理 1.1 與 1.3）：**`16,000` 組**，`0` 次假 UNSAT。
- `Flux 159`（`15818451016100473251.jsonl.gz`）：**`159/159` 手**，`0` 次假 UNSAT，最大定理 1.3 下界 `21`。
- 見證局 `Seed 430004`（161 顆）經 `Stacker` 重播：**`161/161` 手**，`0` 次假 UNSAT，最大下界 `22`。
- 見證局 `Seed 500425`（160 顆）經 `Stacker` 重播：**`160/160` 手**，`0` 次假 UNSAT，最大下界 `22`。
- 基準 vs 升級認證器於 50 題 × 4 預算（200 組）交叉核對：**`200/200` 一致**（0 矛盾）。

### 1.4 Exp 1A（200 題有限 9L 認證）與 Exp 1B（600 局無損早停）

> [!NOTE]
> **預算邊界誠實說明**：既有 `research/full_bounds/bounds.jsonl` 使用單預算節點上限 `limit = 2,000,000`。因單機 4 核心重跑 2M 上限預估約 16.5 分鐘（超過 10 分鐘單次指令上限），Exp 1A 實際採用 **`EXP1A_LIMIT = 300,000`**（比既有上限**小 6.67 倍**）。

**Exp 1A 總結**（總耗時 `122.97s`）：

| 指標 | 既有 `orig_lower` (`limit=2M`) | `Baseline` (`limit=300k`) | `Upgraded` (`limit=300k`) |
| :--- | :---: | :---: | :---: |
| 封閉題數（`lb == best_known`） | `47 / 200` | `25 / 200` | **`53 / 200`**（新增 **`+28`** vs 同預算；**`+6`** vs 2M） |
| 平均下界（`best_known` 平均 `14.30`） | `12.64` | `12.26` | **`12.82`**（與 `best_known` 差距自 `2.04` 縮減 `27.5%` 至 `1.48`） |
| 嚴格優於 `Baseline` 題數 | — | — | **`106 / 200`**（`+1`：99 題、`+2`：7 題；均幅 **`+0.565`**） |
| 與 `orig_lower (2M)` 比較 | — | 勝 2 / 負 79 | **勝 `36` / 負 `1`**（僅 index `79`：`12` vs `13`，`upg_work=318,109`） |
| 共同 UNSAT 預算幾何平均加速 | — | `1.000×` | **`8.502×`**（475 個 `base_work ≥ 10` 預算） |

各定理累計剪枝命中數：`T1.1 (compat) = 7,837,568`、`T1.2 (pillar) = 132,357,321`、`T1.3 (coupled) = 2,487,132`、`T1.4 (row0) = 4,005,299`。

**Exp 1B 無損早停實測**（`research/neon_baseline/results/corrected.zip`，共 `600` 局、`72,057` 手，`t13_extra_hits_before_u_nono = 340`）：

| 策略 | 局數 | 平均停損手數（`U_nonO` → `T1.3`） | 平均省下手數 | 提前停止局數 | 最大省下手數 |
| :---: | :---: | :---: | :---: | :---: | :---: |
| `Flux` | 300 | `115.49` → **`114.40`** | **`1.093`** | **`159 / 300` (53.0%)** | **`8`** |
| `Kite` | 300 | `122.70` → **`121.47`** | **`1.223`** | **`181 / 300` (60.3%)** | **`7`** |

---

## 第二章：精確真實物理 Cheese Race MDP 與資訊價值

對應程式碼：[`p2_exact_mdp.rs`](file:///home/antigravity/jush0147/DigKiwi/research/math_structure/study/src/bin/p2_exact_mdp.rs)  
數據輸出：[`p2_summary.json`](file:///home/antigravity/jush0147/DigKiwi/research/math_structure/results/p2_summary.json)

### 2.1 Burgiel（1997）存活審計與溢位恢復鏈 `[Exact Real-Physics W=4/W=6 MDP]`

在完全真實的四連方塊物理（含直立 `I`、完整消行下沉、相鄰洞位不重複）與 i.i.d. 均勻 7 種方塊到達下，我們先審計是否存在任何「有界帽高 `hmax`、零頂出、100% 抗對抗存活」的封閉狀態類別：

- `(W=4, H=3)`（999 原始帽頂）：存活類別 = **`0`**
- `(W=5, H=3)`（8,759 原始帽頂）：存活類別 = **`0`**
- `(W=6, H=2)`（1,451 原始帽頂）：存活類別 = **`0`**
- `(W=6, H=3)`（展開 6,469 帽頂觸及 30k 上限）：存活類別 = **`0`**

這與 Burgiel（1997）的經典不可能性結論一致：單憑有限高度下對抗式 `S`/`Z` 序列即可迫使玩家無法維持無洞低帽高。為建立**良定義且可精確求解平均成本與大偏差的遍歷 MDP**，本研究採用 **消行後帽高檢定 + `K_reset = 6` 步確定性溢位恢復鏈**（當某動作無法在 `hmax` 內維持帽頂時，進入固定 6 鎖的清場重置鏈）：

| 模型 | 正常帽頂數 | 含恢復總帽頂數 | 溢位進入率 | 恢復鎖時間佔比 | `Hold-1, k=0` `E[pcs/line]` | 吞吐率 `ρ` |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `(W=4, H=3)` 主模型 | `1,697` | `1,702` | `3.950%` | **`23.697%`** | **`3.651561`** | `0.273855` |
| `(W=6, H=2)` 次模型 | `2,441` | `2,446` | `8.211%` | **`49.266%`** | **`4.321866`** | `0.231382` |

> **範圍提醒**：恢復鎖在 `(W=4, H=3)` 佔約 23.7% 鎖數（`(W=6, H=2)` 達 49.3%），因此本章與第 3A／4A 章的絕對數值僅代表此縮窄恢復鏈 MDP；其核心價值在於**精確分離出資訊價值、Strategy Fusion、對偶界限與風險敏感控制的純數學機制**，而非直接對等 10 欄 100L 的顆數。

### 2.2 資訊價值階梯（Exact Value of Information，`W=4, H=3`）

透過相對價值迭代（Relative Value Iteration，收斂跨度 `< 1e-10`）與全知 Oracle 模擬（`200 ep × 30L`）精確量化 Hold-1 與 Next-1 的邊際價值：

| 資訊結構 | `E[pcs/line]` | 吞吐率 `ρ = lines/pc` | 相對上一層成本變化 |
| :--- | :---: | :---: | :---: |
| `Hold-0, k=0`（無保留、無預視） | `5.965624` | `0.167627` | 基準 |
| `Hold-1, k=0`（有 Hold、無預視） | **`3.651561`** | `0.273855` | **`-38.8%`** |
| `Hold-1, k=1`（有 Hold、Next-1） | **`2.956715`** | `0.338213` | **`-19.0%`**（相對 `Hold-0` 共 **`-50.4%`**） |
| `Clairvoyant Oracle`（全知未來序列） | **`1.861833 ± 0.012596`** | `0.537105` | 相對 `Hold-1, k=1` 仍差 **`-37.0%`** |

僅從無預視推進至 `k=1`，成本即驟降 **19.0%**，但距離全知 Oracle 仍有 **37.0%** 的龐大資訊鴻溝——這正是 PIMC 類演算法試圖跨越、卻也因此深受 **Strategy Fusion（策略融合偏差）** 困擾的根源。

---

## 第三章：資訊鬆弛、鞅對偶與 Strategy Fusion

對應程式碼：[`p2_exact_mdp.rs`](file:///home/antigravity/jush0147/DigKiwi/research/math_structure/study/src/bin/p2_exact_mdp.rs)、[`p3_dual_100l.rs`](file:///home/antigravity/jush0147/DigKiwi/research/math_structure/study/src/bin/p3_dual_100l.rs)  
數據輸出：[`p2_exact_mdp_dual.csv`](file:///home/antigravity/jush0147/DigKiwi/research/math_structure/results/p2_exact_mdp_dual.csv)、[`p2_exact_mdp_prob_bounds.csv`](file:///home/antigravity/jush0147/DigKiwi/research/math_structure/results/p2_exact_mdp_prob_bounds.csv)、[`p3_summary.json`](file:///home/antigravity/jush0147/DigKiwi/research/math_structure/results/p3_summary.json)、[`p3_dual_100l.csv`](file:///home/antigravity/jush0147/DigKiwi/research/math_structure/results/p3_dual_100l.csv)

### 3.1 Brown–Smith–Sun 鞅懲罰對偶定理

在隨機決策過程 $\{S_t, \xi_t\}$ 中，一般 PIMC（確定化搜尋）對未來隨機序列 $\xi_{t+1:t+H}$ 採樣後，在每個未來世界內部允許決策者**偷看該世界的未來方塊與洞位**再取最優，由 Jensen 不等式必然產生樂觀偏差（Strategy Fusion）。依 Brown–Smith–Sun（2010）資訊鬆弛對偶性，定義單步理想鞅差懲罰：
$$z_t(S_t, a_t, \xi_{t+1}) = V(S_{t+1}) - \mathbb{E}_{\xi'_{t+1} \mid \mathcal{F}_t}\big[V(S'_{t+1})\big].$$
對**任意**函數 $V$，皆恆有 $\mathbb{E}[z_t \mid \mathcal{F}_t] = 0$（零均值鞅差）。若 $V = V^*$（精確值函數），則對偶問題強對偶成立：資訊鬆弛下每個世界的「偷看紅利」被 $-z_t$ **精確抵銷**。

### 3.2 Pillar 3A：零誤差隔離 Strategy Fusion 與有限預算勝率對偶上界 `[Exact Real-Physics W=4 MDP]`

- **強對偶與鞅零均值驗證**：20 個隨機狀態、`H = 3` 下 `max |dual - (J* + 3ρ*)| = 7.308e-12`；鞅差均值最大誤差 `4.441e-16`。
- **純 Strategy Fusion 隔離與含噪 `V_hat` 測試**（`150 ep × 20L`，註：空帽頂起局的暫態效應使 `H=1` 平均為 `3.460` 略低於平穩值 `3.652`）：

| 雜訊 `σ` | `H` | `PIMC`（`pcs/line ± SE`） | `Dual-PIMC`（`pcs/line ± SE`） | `Dual - PIMC` |
| :---: | :---: | :---: | :---: | :---: |
| `0.00` | `1` | `3.460333 ± 0.058563` | `3.460333 ± 0.058563` | `0.000` |
| `0.00` | `2` | `3.569333 ± 0.059528` | **`3.460333 ± 0.058563`** | **`-0.109`** |
| `0.00` | `3` | `3.590667 ± 0.055548` | **`3.460333 ± 0.058563`** | **`-0.130`** |
| `0.00` | `4` | `3.620333 ± 0.063030` | **`3.460333 ± 0.058563`** | **`-0.160`** |
| `0.00` | `6` | `3.769667 ± 0.069506` | **`3.460333 ± 0.058563`** | **`-0.309`** |
| `0.15` | `2` | `3.565333 ± 0.064092` | **`3.436333 ± 0.057942`** | **`-0.129`** |
| `0.15` | `3` | `3.603667 ± 0.059063` | **`3.463000 ± 0.056881`** | **`-0.141`** |
| `0.15` | `4` | `3.599333 ± 0.062411` | **`3.465000 ± 0.059597`** | **`-0.134`** |
| `0.35` | `2` | `3.541667 ± 0.060856` | **`3.452667 ± 0.058482`** | **`-0.089`** |
| `0.35` | `3` | `3.643000 ± 0.063867` | **`3.507333 ± 0.060142`** | **`-0.136`** |
| `0.35` | `4` | `3.624333 ± 0.060418` | **`3.427667 ± 0.059979`** | **`-0.197`** |
| `0.60` | `1` | `3.593333 ± 0.054939` | `3.593333 ± 0.054939` | `0.000` |
| `0.60` | `2` | `3.576667 ± 0.062099` | **`3.480667 ± 0.055002`** | **`-0.096`** |
| `0.60` | `3` | `3.562667 ± 0.058214` | **`3.487333 ± 0.057706`** | **`-0.075`** |
| `0.60` | `4` | `3.661000 ± 0.070265` | **`3.509333 ± 0.056635`** | **`-0.152`** |

在 `σ = 0` 下，純 Strategy Fusion 隨 `H` 從 1 增至 6 造成 **`+0.309` 顆/行**的單調退化；而 `Dual-PIMC` 完全免疫於 `H` 的增長。在 `σ > 0` 下，**`Dual-PIMC` 於 9/9 組 `(σ>0, H≥2)` 全面勝出**，且在 `σ = 0.60` 時 `H = 2..4` 明顯優於 `H = 1`（`3.481–3.509` vs `3.593`），顯示其能同時消除偷看偏差並平均掉葉節點估值雜訊。

**有限預算勝率對偶上界**（`r = 6`, 30 隨機狀態 × 24 世界）：

| 預算 `b` | 精確合法勝率 | `Dual UB`（精確 `V*`） | `Dual UB`（含噪 `σ=0.10`） | 全知 `Oracle UB` |
| :---: | :---: | :---: | :---: | :---: |
| `7` | `0.003848` | **`0.003848`** | `0.023441` | `0.011111` |
| `8` | `0.010154` | **`0.010154`** | `0.064079` | `0.023611` |
| `9` | `0.020463` | **`0.020463`** | `0.103453` | `0.076389` |
| `10` | `0.034953` | **`0.034953`** | `0.152127` | `0.125000` |
| `12` | `0.076010` | **`0.076010`** | `0.268959` | `0.279167` |

**重要負面洞察**：當 `V` 精確時，`Dual UB` 精確重現合法勝率（完全優於 `Oracle UB`）；但僅引入 `σ = 0.10` 估值雜訊即令 `Dual UB` 大幅放寬至真值的 `3.5×–6.3×`（甚至在 `b=7..10` 鬆於 `Oracle UB`）。因此若要在 10 欄 100L 使用機率對偶上界，對值函數逼近精度的要求極為嚴苛。

### 3.3 Pillar 3B：10 欄官方規則 Dual-PIMC 實測 `[10-Col Strict Legal Next-5 Official 180°]`

在 `n_seeds = 64` 個獨立 SHA-256 種子（`worlds = 8, width = 48`，全部 `768/768` 局完賽，總耗時 `259.86s`）上測試在 `depth == n` 加入精確殘袋零均值鞅差（`test_martingale_zero_mean` 通過，`max |E[z_t]| = 3.898e-13`，並修正 `prefix_mg_vals` 快取守衛為 `d + 5 <= g` 以確保 `predict()` 讀取之 4 洞皆確定可見）：

| `H` | `λ` | 完賽 | 平均顆數 | `SD` | `P10` | `Min` | 配對 `Δ vs λ=0` (95% CI) | `ms/game` |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `8` | `0.0` | 64/64 | **`188.78`** | `6.49` | `181.0` | `177` | `0.00 ± 0.00` | `734.2` |
| `8` | `0.5` | 64/64 | `189.22` | `5.71` | `182.0` | `177` | `+0.44 ± 1.91` | `900.3` |
| `8` | `1.0` | 64/64 | `189.69` | `6.47` | `183.0` | `175` | `+0.91 ± 2.14` | `900.0` |
| `10` | `0.0` | 64/64 | **`186.84`** | `5.00` | `180.0` | `176` | `0.00 ± 0.00` | `1065.2` |
| `10` | `0.5` | 64/64 | `187.94` | `5.82` | `180.0` | `176` | `+1.09 ± 1.74` | `1228.6` |
| `10` | `1.0` | 64/64 | `187.81` | `5.82` | `182.0` | `176` | `+0.97 ± 1.84` | `1228.9` |
| `12` | `0.0` | 64/64 | **`187.09`** | `5.77` | `180.0` | `175` | `0.00 ± 0.00` | `1408.0` |
| `12` | `0.5` | 64/64 | `187.36` | `5.60` | `180.0` | `173` | `+0.27 ± 1.65` | `1564.8` |
| `12` | `1.0` | 64/64 | `189.70` | `8.90` | `181.0` | `180` | **`+2.61 ± 2.14`** | `1586.5` |
| `14` | `0.0` | 64/64 | **`186.67`** | `4.59` | `181.0` | `178` | `0.00 ± 0.00` | `1738.4` |
| `14` | `0.5` | 64/64 | `187.50` | `5.70` | `180.0` | `176` | `+0.83 ± 1.68` | `1927.4` |
| `14` | `1.0` | 64/64 | `186.92` | `5.70` | `180.0` | `174` | `+0.25 ± 1.67` | `1904.6` |

> **（備註）** 經核對 `p3_dual_100l.csv`，`H=10, λ=0.5` 與 `λ=1.0` 的 `SD` 皆為 `5.8197` 屬純整數離差平方和巧合（64 種子中有 59 局結果不同）。

**Pillar 3A 與 3B 的結構性診斷**：為何理論完美的 Dual-PIMC 在 10 欄上未優於 `λ = 0`？
1. **懲罰函式精度不足且涵蓋不完整**：3B 僅用 `1-ply Flux LUT` 計算 `z_t`，且只套用於方塊揭露單一步（`depth == n`），完全未懲罰後續 `depth > n` 與**隱藏垃圾洞位揭露**（`holes[g..]`）。
2. **干擾窄束剪枝與 `MARGIN` 截斷**：在 `width = 48` 內直接從 `cost` 減去含雜訊的 `λ · z_t`，既會誤剪原本優秀的狀態，也會把分數推移越過 Kite 的 `MARGIN = 1100` 根投票門檻。
3. **Kite 根投票機制本身已緩解 Strategy Fusion**：相較 3A 單步確定化 `min`，Kite 對 8 世界前 `MARGIN` 名根動作加權計分，本身已顯著抑止極端單世界樂觀偏差。

---

## 第四章：大偏差理論、風險敏感控制與 `7/6` 放大律

對應程式碼：[`p2_exact_mdp.rs`](file:///home/antigravity/jush0147/DigKiwi/research/math_structure/study/src/bin/p2_exact_mdp.rs)、[`p4_ld_100l.rs`](file:///home/antigravity/jush0147/DigKiwi/research/math_structure/study/src/bin/p4_ld_100l.rs)、[`analyze_ld.py`](file:///home/antigravity/jush0147/DigKiwi/research/math_structure/scripts/analyze_ld.py)  
數據輸出：[`p2_exact_mdp_scgf.csv`](file:///home/antigravity/jush0147/DigKiwi/research/math_structure/results/p2_exact_mdp_scgf.csv)、[`p2_exact_mdp_ld_eval.csv`](file:///home/antigravity/jush0147/DigKiwi/research/math_structure/results/p2_exact_mdp_ld_eval.csv)、[`p4_ld_180g.csv`](file:///home/antigravity/jush0147/DigKiwi/research/math_structure/results/p4_ld_180g.csv)、[`p4_adaptive_100g.csv`](file:///home/antigravity/jush0147/DigKiwi/research/math_structure/results/p4_adaptive_100g.csv)、[`p4_ld_analysis.json`](file:///home/antigravity/jush0147/DigKiwi/research/math_structure/results/p4_ld_analysis.json)

### 4.1 Pillar 4A：受控 SCGF 與動態風險敏感 Bellman 控制 `[Exact Real-Physics W=4 MDP]`

在 100L 衝刺（極端左尾事件 $N_R \le B$，等價於 $B$ 步內累計挖掘 $D_B \ge R$）下，最佳策略**不是**最小化期望顆數 `MeanOpt`，而是最大化風險敏感指數成長率（受控對數動差生成函數 SCGF）：
$$\Lambda_D(\beta) = \sup_\pi \lim_{B \to \infty} \frac{1}{B} \log \mathbb{E}_\pi\!\left[e^{\beta D_B}\right].$$

- **精確 `β < 0` 符號邊界說明（誠實記錄）**：[`solve_risk_sensitive_k0`](file:///home/antigravity/jush0147/DigKiwi/research/math_structure/study/src/bin/p2_exact_mdp.rs#L510-L567) 對所有 `β` 皆採 `max_a`。當 `β < 0` 時，最大化 $\mathbb{E}[e^{\beta D_B}]$ 會主動選擇「永不挖掘的停滯循環」（$D_B = 0 \implies \Lambda_D(\beta) = 0$），導致 `β = 0` 出現不可微拐點且 `risk_averse_prob = 0.0`。真正的「風險趨避挖掘」應於 `β < 0` 時將 Bellman 算子改為 `min_a`（最小化最差狀況下的緩慢挖掘懲罰）。
- **精確動態規劃評估**（`R = 25` 行，真實 MDP 上比較全域最優 `Opt`、動態風險敏感策略 `DynTilt`、靜態指數傾斜 `StatTilt` 與期望最優 `MeanOpt`）：

| 預算 `B` | 步調 `B/R` | `Opt` | `DynTilt` (`% Opt`) | `StatTilt` (`β*`) | `MeanOpt` | `Opt / MeanOpt` |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `30` | `1.20` | **`1.416e-7`** | `1.176e-7` (**83.0%**) | `1.129e-7` (`+2.10`) | `4.669e-8` | **`3.03×`** |
| `32` | `1.28` | **`9.675e-7`** | `8.131e-7` (**84.0%**) | `7.685e-7` (`+1.80`) | `3.751e-7` | **`2.58×`** |
| `34` | `1.36` | **`4.703e-6`** | `3.994e-6` (**84.9%**) | `3.711e-6` (`+1.60`) | `2.073e-6` | **`2.27×`** |
| `36` | `1.44` | **`1.780e-5`** | `1.525e-5` (**85.7%**) | `1.417e-5` (`+1.40`) | `8.685e-6` | **`2.05×`** |
| `38` | `1.52` | **`5.565e-5`** | `4.801e-5` (**86.3%**) | `4.442e-5` (`+1.30`) | `2.942e-5` | **`1.89×`** |
| `40` | `1.60` | **`1.497e-4`** | `1.299e-4` (**86.7%**) | `1.212e-4` (`+1.20`) | `8.440e-5` | **`1.77×`** |
| `44` | `1.76` | **`7.690e-4`** | `6.728e-4` (**87.5%**) | `6.341e-4` (`+1.00`) | `4.799e-4` | **`1.60×`** |
| `48` | `1.92` | **`2.834e-3`** | `2.494e-3` (**88.0%**) | `2.359e-3` (`+0.80`) | `1.916e-3` | **`1.48×`** |

當目標越接近極端尾端（`B = 30`），「只追平均顆數」與「真正最大化達標機率」之間的鴻溝飆升至 **`3.03×`**，而僅需一維參數 `β` 的 `DynTilt` 即可無痛取回全域最優的 **`83.0%–88.0%`**。

### 4.2 Pillar 4B-1：凍結 `Flux / Kite / Tilt` 的經驗大偏差與結構律 `[10-Col Strict Legal Next-5 Official 180°]`

因單局 `Engine` 實測約 `3.15–3.23s`（重用每執行緒 `Engine` 後，500×3 局需約 18.8 分鐘超過單次上限），Exp 4B-1 實際採 **`N = 180` 對全新獨立 SHA-256 種子**（`540` 局全數完賽、`430.5s`，每策略 `1,800` 個 10 行更新區塊）：

| 策略 | 平均顆數 | `SD` | 偏態 `skew` | `Min / P5 / P10 / Med / Max` | `O_locks` | `nonO_Z` | `nds` | `ms/g` |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `Flux` | `189.93` | `6.64` | `+0.373` | `174 / 179 / 181 / 190 / 216` | `26.86 ± 1.07` | `63.07 ± 5.68` | `27.71` | `3230.8` |
| `Kite` | **`186.08`** | `6.46` | `+1.813` | `173 / 176 / 178 / 185 / 230` | `26.27 ± 1.04` | `59.81 ± 5.55` | `27.04` | `3145.9` |
| `Tilt` | `186.15` | **`5.61`** | `+0.301` | **`171`** `/ 177 / 180 / 186 /` **`206`** | `26.31 ± 0.95` | `59.84 ± 4.77` | `26.31` | `3166.4` |

**三大核心數學發現**：

1. **精確守恆與 `(7/6)` 自我放大律**：  
   全部 `540/540` 局皆精確滿足 **`pieces = 100 + O_locks + nonO_Z`**（最大誤差 `0`）。因 7-bag 強制 `O_locks ≈ N/7`，導致 $r(O_{\text{locks}}, \text{nonO\_Z})$ 高達 **`+0.884`（Flux）、`+0.852`（Kite）、`+0.848`（Tilt）**。代入可得 $(6/7)N \approx 100 + \text{nonO\_Z}$，亦即 **每多浪費 1 顆非 O 鋪墊方塊，將被 7-bag 自我放大為 `1.167` 顆總鎖定數**！驗證標準差預測公式 `SD(N) ≈ (7/6) · SD(nonO_Z)`：
   - `Flux`：預測 `6.63` vs 實測 **`6.64`**
   - `Kite`：預測 `6.48` vs 實測 **`6.46`**
   - `Tilt`：預測 `5.57` vs 實測 **`5.61`**
2. **更新區塊負自相關與終局清算（Stationarity Breaking）**：  
   | 策略 | 中盤 `b0..b8` 均值 (`sd`) | 終局 `b9` 均值 (`sd`) | 10L `lag1 / lag2 / lag3` | 10L `var_infl` | 20L `lag1` / `var_infl` |
   | :---: | :---: | :---: | :---: | :---: | :---: |
   | `Flux` | `19.183` (`2.474`) | **`17.283`** (`2.131`) | **`-0.1534`** / `-0.0106` / `+0.0975` | `0.764` | `-0.000` / **`0.998`** |
   | `Kite` | `18.730` (`2.318`) | **`17.511`** (`3.703`) | **`-0.1760`** / `-0.0311` / `-0.0218` | `0.678` | `-0.144` / **`0.843`** |
   | `Tilt` | `18.732` (`2.357`) | **`17.561`** (`1.834`) | **`-0.1696`** / `-0.0367` / `-0.0050` | `0.594` | `-0.165` / **`0.733`** |
   - **終局清算**：最後 10 行停止補垃圾，三策略皆將帽頂直接清算，較中盤少 **`1.17–1.90` 顆**。
   - **跨區塊負自相關**：來自跨邊界帽頂繼承與 7-bag `O` 供給均值回歸，使 `Var(game) / sum Var(b_k)` 僅 **`0.594–0.764`**；且 `Flux` 在 20 行巨集區塊已完全去相關（`0.998`），而 `Kite` 與 `Tilt` 展現更長程的穩定回歸特性（`Tilt` 更徹底消除 `Kite` 的 `max=230` 爆盤，將 `b9 sd` 自 `3.703` 壓至 `1.834`）。
3. **經驗鞍點（Saddlepoint）校準與外推限制**：
   | 策略 | `≤180` 實測 / `LR` / `Gauss` | `≤175` 實測 / `LR` / `Gauss` | `≤161` 區塊更新 `θ*` / `I(1.61)` / `LR` (95% CI) |
   | :---: | :---: | :---: | :---: |
   | `Flux` | `0.0778 / 0.0996 / 0.1053` | `0.0056 / 0.0241 / 0.0299` | `-0.6137` / `0.08147` / `2.953e-5` (`[1.28e-5, 6.09e-5]`) |
   | `Kite` | `0.1556 / 0.2129 / 0.2225` | `0.0333 / 0.0639 / 0.0820` | `-0.5730` / `0.06664` / `1.412e-4` (`[7.39e-5, 2.43e-4]`) |
   | `Tilt` | `0.1389 / 0.2036 / 0.2025` | `0.0278 / 0.0612 / 0.0656` | `-0.5885` / `0.06819` / `1.205e-4` (`[6.05e-5, 2.26e-4]`) |
   - **雙重警示**：(a) 整局經驗 MGF 因 `161 < min(pieces) = 171`，全數觸及二分搜尋下界 `θ* = -4.0000` 而完全失效，證明不依賴更新分解便無法外推極端尾端；(b) 即便採 10 行區塊更新近似，因忽略上述 `var_infl = 0.594–0.764` 的負自相關與硬下界彎曲，在 `≤180` 與 `≤175` 已明顯**高估**實測命中率，因此 `≤161` 之 `LR = 3e-5..1.4e-4` 僅可視為**寬鬆樂觀尺度參考**，絕非真實勝率。

### 4.3 Pillar 4B-2：動態自適應傾斜實測 `[10-Col Strict Legal Next-5 Official 180°]`

在獨立 `AdaptiveSearcher` 上以 `N = 100` 對全新種子 × 5 模式（500 局，`320.4s`）測試將世界權重按 `exp(θ · (top - anchor) / 1000)` 歸一化傾斜：

| 模式 | 完賽 | 平均顆數 | 配對 `Δ vs neutral` (95% CI) | **`SD`** | `skew` | `Min` | `≤175` | `≤178` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `averse_p0.5` (`θ=+0.5`) | 100/100 | `187.26` | `+0.67 ± 1.19` | **`5.50`** | `+0.23` | `174` | `1` | `8` |
| `neutral_0.0` (`θ=0.0`) | 100/100 | `186.59` | `0.00 ± 0.00` | **`5.53`** | `-0.05` | `171` | `2` | `9` |
| `seek_m0.5` (`θ=-0.5`) | 100/100 | `186.61` | `+0.02 ± 1.21` | **`5.75`** | `+0.38` | `174` | `1` | `6` |
| `dyn_B175`（動態追 175） | 100/100 | **`186.41`** | `-0.18 ± 1.11` | **`5.83`** | `+0.40` | `171` | `1` | `8` |
| `dyn_B161`（動態追 161） | **`99/100`** | `187.11` | `+0.46 ± 1.40` | **`5.97`** | `+0.31` | `174` | `1` | `8` |

> **方法論備註**：`p4_ld_analysis.json` 中 `exp_4b2_adaptive_tilt.lr_161_game` 因全體 `min ≥ 171 > 161`，同樣觸及經驗 MGF 下界（`10^-17` 至 `10^-25`），屬外推截斷假象，不作為真實機率比較依據。

實驗清楚呈現**嚴格單調的變異–風險光譜**（`SD: 5.50 → 5.53 → 5.75 → 5.83 → 5.97`），且最激進的 `dyn_B161` 引發唯一 1 局頂出（`99/100`）。與 Pillar 4A 的 `3.03×` 差距相比，核心差異在於：**僅重新加權根層投票（而內部束搜尋仍使用風險中立 `raw_cost`）的傾斜幅度極為有限**；要真正釋放風險敏感控制在 `≤161` 尾端的威力，必須像 Pillar 4A 一樣將 `LogSumExp` 備份下沉進搜尋樹／估值函數本身，並與頂出防護邊界結合。

---

## 第五章：綜合結論、架構啟示與開放問題

### 5.1 對 DigKiwi 實戰架構的具體啟示

1. **立即可零風險落地（無損確定性）**：將 **定理 1.1 + 1.2 + 1.3 + 1.4** 導入既有 `bounded` 停損與離線認證器。在實測中不僅於 200 題有限認證達到 **`8.502×`** 加速並以 1/6.67 預算反超既有 2M 上限（`53/200` vs `47/200`），更在 Neon-baseline 600 局中無損提前終止超過半數對局（最高省下 8 手）。
2. **評估與搜尋目標的重新校準**：`N ≈ (7/6)(100 + nonO_Z)` 說明任何減少「非 O 無效鋪墊」的改良都會獲得 **+16.7% 免費乘數**；而 Pillar 4A/4B 顯示 **`Tilt`（壓低 SD 的風險趨避策略）雖然大幅消除爆盤與長尾風險，但對於極端左尾 `≤161` 反而可能不利**。衝刺極端紀錄應設計「**風險敏感 `LogSumExp` 搜尋樹備份 + 動態步調 `β(b_t/r_t)`**」，而非僅在根層投票調整權重。
3. **對稱性與資料效率**：10 欄幾何鬆弛與 180° 踢牆嚴格滿足 $\mathbb{Z}_2$ 鏡像等變，但精確 SRS 90° 踢牆（`I` 方塊 8 筆）與左偏生成不滿足；設計等價類去重或神經網路增強時應明確隔離。
4. **誠實避坑**：在缺乏高精度近似值函數與垃圾洞位條件鞅差之前，不宜把 1-ply 啟發式鞅懲罰塞進窄束 `PIMC` 搜尋內部（3B 實測無益且微幅惡化）；同樣地，含噪 `V_hat` 會急劇拉鬆有限預算勝率對偶上界。

### 5.2 值得後續深耕的開放問題

1. **精確多步柱阻 / 網路流鬆弛**：將定理 1.2/1.3 進一步推廣至考慮「任意清行順序」與「T 方塊奇偶差供給上限」的整數／網路流下界，評估能否把 `full_bounds` 剩餘未封閉的 `147/200` 題再大幅壓縮。
2. **樹內 `LogSumExp` 風險敏感束搜尋（Tree-level Tilted Backup）**：在 Next-5 合法搜尋內直接替換 `min/mean` 備份為動態 `β_t` 的 `LogSumExp` 備份，並與 `O`-supply 安全界限耦合以抑止如 `dyn_B161` 的頂出風險。
3. **多區塊馬可夫更新模型與重要抽樣（Importance Sampling）**：基於 Exp 4B-1 發現的 `lag-1` 負自相關（20L 區塊仍達 `-0.144` 至 `-0.165`）與 `b9` 清算效應，建立以「帽高＋剩餘袋狀態」為條件的傾斜重要抽樣估計器，獲得真正收斂於 `≤161` 罕見事件的低變異機率估計。

---

## 附錄：重現指令、環境資訊與檔案索引

### 系統環境
- **Rust**：`rustc 1.100.0 (0ef1bc386 2026-11-09)`
- **Python**：`Python 3.12.16`（`analyze_ld.py` 僅使用標準庫，零外部套件相依）
- **硬體**：4 vCPU、15 GiB RAM（Linux x86-64）

### 完整重現指令（自倉庫根目錄執行）

```bash
# 1. 單元測試（4/4 passed）
cargo test --release --manifest-path research/math_structure/study/Cargo.toml

# 2. 建置所有實驗執行檔
cargo build --release --manifest-path research/math_structure/study/Cargo.toml \
  --bin p1_bounds --bin p2_exact_mdp --bin p3_dual_100l --bin p4_ld_100l

# 3. Pillar 1：組合下界、Z2 審計、Exp 1A (limit=300k) 與 Exp 1B (~123s)
EXP1A_LIMIT=300000 research/math_structure/study/target/release/p1_bounds

# 4. Pillar 2, 3A, 4A：精確真實物理 MDP、Dual-PIMC 與動態大偏差控制 (~375s)
research/math_structure/study/target/release/p2_exact_mdp

# 5. Pillar 3B：10 欄官方規則 Dual-PIMC (~260s)
research/math_structure/study/target/release/p3_dual_100l

# 6. Pillar 4B-1 & 4B-2：經驗大偏差與動態自適應傾斜 (~431s + ~320s)
P4_ONLY=4b1 P4_N_LD=180 research/math_structure/study/target/release/p4_ld_100l
P4_ONLY=4b2 P4_N_AD=100 research/math_structure/study/target/release/p4_ld_100l
python3 research/math_structure/scripts/analyze_ld.py
```

### 單元測試驗證結果（`cargo test --release`）
- `p1_bounds::tests::test_row0_max_deposit` — **ok**
- `p1_bounds::tests::test_dig_compat_matches_expected` — **ok**
- `p1_bounds::tests::test_soundness_bruteforce` — **ok**
- `p3_dual_100l::tests::test_martingale_zero_mean` — **ok**

### 檔案索引
- **獨立 Crate**：[`Cargo.toml`](file:///home/antigravity/jush0147/DigKiwi/research/math_structure/study/Cargo.toml)、[`.gitignore`](file:///home/antigravity/jush0147/DigKiwi/research/math_structure/study/.gitignore)、[`lib.rs`](file:///home/antigravity/jush0147/DigKiwi/research/math_structure/study/src/lib.rs)
- **實驗程式**：[`p1_bounds.rs`](file:///home/antigravity/jush0147/DigKiwi/research/math_structure/study/src/bin/p1_bounds.rs)、[`p2_exact_mdp.rs`](file:///home/antigravity/jush0147/DigKiwi/research/math_structure/study/src/bin/p2_exact_mdp.rs)、[`p3_dual_100l.rs`](file:///home/antigravity/jush0147/DigKiwi/research/math_structure/study/src/bin/p3_dual_100l.rs)、[`p4_ld_100l.rs`](file:///home/antigravity/jush0147/DigKiwi/research/math_structure/study/src/bin/p4_ld_100l.rs)、[`analyze_ld.py`](file:///home/antigravity/jush0147/DigKiwi/research/math_structure/scripts/analyze_ld.py)
- **原始數據與摘要**：
  - [`p1_summary.json`](file:///home/antigravity/jush0147/DigKiwi/research/math_structure/results/p1_summary.json)、[`p1_full_bounds_200.csv`](file:///home/antigravity/jush0147/DigKiwi/research/math_structure/results/p1_full_bounds_200.csv)
  - [`p2_summary.json`](file:///home/antigravity/jush0147/DigKiwi/research/math_structure/results/p2_summary.json)、[`p2_exact_mdp_dual.csv`](file:///home/antigravity/jush0147/DigKiwi/research/math_structure/results/p2_exact_mdp_dual.csv)、[`p2_exact_mdp_prob_bounds.csv`](file:///home/antigravity/jush0147/DigKiwi/research/math_structure/results/p2_exact_mdp_prob_bounds.csv)、[`p2_exact_mdp_scgf.csv`](file:///home/antigravity/jush0147/DigKiwi/research/math_structure/results/p2_exact_mdp_scgf.csv)、[`p2_exact_mdp_ld_eval.csv`](file:///home/antigravity/jush0147/DigKiwi/research/math_structure/results/p2_exact_mdp_ld_eval.csv)
  - [`p3_summary.json`](file:///home/antigravity/jush0147/DigKiwi/research/math_structure/results/p3_summary.json)、[`p3_dual_100l.csv`](file:///home/antigravity/jush0147/DigKiwi/research/math_structure/results/p3_dual_100l.csv)
  - [`p4_ld_180g.csv`](file:///home/antigravity/jush0147/DigKiwi/research/math_structure/results/p4_ld_180g.csv)、[`p4_adaptive_100g.csv`](file:///home/antigravity/jush0147/DigKiwi/research/math_structure/results/p4_adaptive_100g.csv)、[`p4_ld_analysis.json`](file:///home/antigravity/jush0147/DigKiwi/research/math_structure/results/p4_ld_analysis.json)
