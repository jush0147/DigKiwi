# DigKiwi Phase 10–12 階段性完整證據交接報告（供 GPT-6 Pro 第六次獨立研究評估）

- **交接範圍：** 自 GPT-6 Pro 第五份獨立研究報告（基準 commit `e9232ec`）之後，完整涵蓋 **Phase 10（E1、E4／E5、E4-Standalone + E4b）**、**Phase 11（11A／E7、11B／E2–E3）** 與 **Phase 12（12A、12B、12C、12D）**。
- **研究分支與凍結狀態：**
  - 研究分支：`research/gemini-roadmap`（交接基準 commit：`0b4f4f9`）
  - `main` 分支：**嚴格維持凍結於 `22c5b76`**（Legacy 模式未更動）
  - 凍結模型：`models/spatial_bc4.txt`（SHA-256：`d99ae1f07e629e95e115f30fb3e46fecee20eb3d14c5b9e2a94dc52da1238412`，全程零微調）
- **最終研究目標（維持不變）：** 純 CPU、官方 Jstris 100L Cheese Race（§2.1 持續補行、§2.2 圓整洞轉移核、§2.3 首包禁 SZ/ZS、§2.4 `deadline` 與鎖死判定）、嚴格合法 Next-5（`queue.len() == 6`）、**`≤ 161` 顆完賽成功率與單位 CPU 成功效率**。
- **知識論紀律標記：** 本報告嚴格區分 **【數學證明】**、**【實證支持】**、**【合理推論】**、**【已否定特定實作】**、**【未驗證假說】** 與 **【UNKNOWN】**，不將特定原型失敗擴大為整個方法族之否定，亦不將有限樣本平均顆數或局部 9L 指標直接外推為 `≤ 161` 極端左尾成功率。

---

## 1. 完整可核查證據索引（Commits、程式碼、GitHub Actions Runs 與原始 CSV）

> 所有 Phase 10–12 的確認性實驗皆使用**全新鎖定未見種子面板**，絕無重複使用既有回歸面板 `430001..=430016`。

| 階段 / 實驗 | 固定 Commit | 程式碼路徑 | GH Actions Run ID / 環境 | 鎖定種子面板 | 原始數據 CSV（含標頭列數） | 階段報告 |
|---|---|---|---|---|---|---|
| **Phase 10 / E1** (`r` 耦合與可消去性) | `6dc47ca` | [`wp_phase10_e1_r_invariance.rs`](../blockfish-engine/examples/wp_phase10_e1_r_invariance.rs)<br>[`beam.rs`](../blockfish-engine/src/ai/beam.rs) (`decouple_crn_seed_from_r`) | 本地 CPU (`511.76s`) | `620001..=620006` (18 自然中盤) + 6 Oracle 見證 | [`e1_r_invariance.csv`](wp_phase10_exact_local/e1_r_invariance.csv) (25 列) | [`wp_phase10.../REPORT.md`](wp_phase10_exact_local/REPORT.md) |
| **Phase 10 / E4+E5 (1–3L 初始)** | `6dc47ca` | [`wp_phase10_e4_e5_exact_small.rs`](../blockfish-engine/examples/wp_phase10_e4_e5_exact_small.rs) | 本地 CPU (`52.7s`) | 104 題（96 非空 Hold + 8 空 Hold） | [`e4_e5_exact_small.csv`](wp_phase10_exact_local/e4_e5_exact_small.csv) (105 列) | [`wp_phase10.../REPORT.md`](wp_phase10_exact_local/REPORT.md) |
| **Phase 10 / E4-Standalone + E4b** (1–6L 獨立基準 + 9L 撞牆) | `c1fb954` / `35c8c36`<br>修正：`4b24352` | [`wp_phase10_e4_standalone_and_4_6l.rs`](../blockfish-engine/examples/wp_phase10_e4_standalone_and_4_6l.rs) | Run `49101631436` (4 shards, `4m45s`) | 200 題 (`legal_1_3l` 96, `legal_4_6l` 68, `offline_4_6l` 24, `offline_clean9` 12) | [`e4_standalone_and_4_6l.csv`](wp_phase10_exact_local/e4_standalone_and_4_6l.csv) (201 列) | [`wp_phase10.../REPORT.md`](wp_phase10_exact_local/REPORT.md) |
| **Phase 11A / E7** (真實 100L 殘局精確挑戰者＋獨立安全提前停止) | `4b24352` / `ebd87c6` | [`wp_phase11a_e7_100l_challenger.rs`](../blockfish-engine/examples/wp_phase11a_e7_100l_challenger.rs) | Run `49117593126` (8 shards, `10m12s`) | **`650001..=650016`** (16 局全新未見) | [`phase11a_games.csv`](wp_phase11_e7_and_local_core/phase11a_games.csv) (17)<br>[`phase11a_steps.csv`](wp_phase11_e7_and_local_core/phase11a_steps.csv) (65)<br>[`phase11a_safe_early_stop.csv`](wp_phase11_e7_and_local_core/phase11a_safe_early_stop.csv) (81) | [`wp_phase11.../REPORT.md`](wp_phase11_e7_and_local_core/REPORT.md) |
| **Phase 11B / E2–E3** (無全局 `r` 持續補行局部核＋出口債拆解) | `ee94537` / `ebd87c6` / `f8e2a73` | [`wp_phase11b_e2_e3_exit_debt.rs`](../blockfish-engine/examples/wp_phase11b_e2_e3_exit_debt.rs) | Run `49117616322` (Part 2 + `M1`)<br>Run `49119994644` (`M0` 補跑, `9m19s`) | **`660001..=660012`** (12 局全新未見) | [`phase11b_full100.csv`](wp_phase11_e7_and_local_core/phase11b_full100.csv) (13)<br>[`phase11b_exit_debt.csv`](wp_phase11_e7_and_local_core/phase11b_exit_debt.csv) (37) | [`wp_phase11.../REPORT.md`](wp_phase11_e7_and_local_core/REPORT.md) |
| **Phase 12A** (`MathMidgameExpert` v1 多出口枚舉診斷) | `eb3e19d` / `6dc9384` | [`wp_phase12a_midgame_math_expert.rs`](../blockfish-engine/examples/wp_phase12a_midgame_math_expert.rs) | Run `49125097152` (4 shards, `1m04s`) | **`670001..=670016`** (64 中盤盤面) | [`phase12a_midgame_math_expert.csv`](wp_phase12_midgame_math/phase12a_midgame_math_expert.csv) (65) | [`wp_phase12.../REPORT.md`](wp_phase12_midgame_math/REPORT.md) |
| **Phase 12B** (完整 100L 單步根動作注入 `root_pimc`) | `6dc9384` / `bd27a06` | [`wp_phase12b_competitive_injection_100l.rs`](../blockfish-engine/examples/wp_phase12b_competitive_injection_100l.rs)<br>[`beam.rs`](../blockfish-engine/src/ai/beam.rs) (`set_extra_math_roots`) | Run `49125738045` (6 shards, `15m15s`) | **`680001..=680012`** (12 局全新未見) | [`phase12b_competitive_injection_100l.csv`](wp_phase12_midgame_math/phase12b_competitive_injection_100l.csv) (13) | [`wp_phase12.../REPORT.md`](wp_phase12_midgame_math/REPORT.md) |
| **Phase 12C** (完整 `b`-步精確路徑競爭，獨立 RNG CRN) | `bd27a06` / `9611f20` | [`wp_phase12c_full_path_competition.rs`](../blockfish-engine/examples/wp_phase12c_full_path_competition.rs) | Run `49127685322` (4 shards, `2m02s`) | **`690001..=690016`** (64 盤面，59 有解) | [`phase12c_full_path_competition.csv`](wp_phase12_midgame_math/phase12c_full_path_competition.csv) (60) | [`wp_phase12.../REPORT.md`](wp_phase12_midgame_math/REPORT.md) |
| **Phase 12D** (完整 100L 三組配對：`Base` vs `MPC` vs `OpenLoop`) | `488c8f5` / `0b4f4f9` | [`wp_phase12d_math3l_100l.rs`](../blockfish-engine/examples/wp_phase12d_math3l_100l.rs) | Run `49128559781` (8 shards, `18m55s`) | **`710001..=710016`** (16 局全新未見) | [`phase12d_math3l_100l.csv`](wp_phase12_midgame_math/phase12d_math3l_100l.csv) (17) | [`wp_phase12.../REPORT.md`](wp_phase12_midgame_math/REPORT.md) |

---

## 2. Phase 10：局部資訊隔離（E1）與精確小域求解及完備性邊界（E4／E5／E4b）

### 2.1 E1：凍結 `BC-4` 與現行引擎中數值 `r` 的耦合與可消去性
- **假說（第五份報告 §5）：** 當 $r > D + 9 = 20$ 且 `bit 182 = 0` 時，凍結 `BC-4` 對數值 `rem_garbage`（$r$）的直接依賴僅為純線性項（$\alpha \approx 1.6797075$），未進入 MLP；現行引擎對 $r$ 的排序敏感度主要來自 `crn_seed` 將 `rem_g0` 混入雜湊。
- **實證結果（24 快照：18 自然中盤 `620001..=620006` + 6 Oracle 見證，對照 $r = 53$ vs $r = 73$）：**
  - **【實證支持】純葉節點模型線性平移：** 跨越逾 1,150 個 1-ply 子盤面，$\max |F(x, 73) - F(x, 53) - 3359\text{ cp}| = \mathbf{1\text{ cp}}$（純 `f32 -> i64` 量化誤差）。
  - **【實證支持】解耦 `crn_seed` 後搜尋排序實質不變：** 新增 opt-in `decouple_crn_seed_from_r` 後，`best_eq = 23/24`（自然 `17/18`、Oracle `6/6`；唯一反轉為 `2 cp` 近似平手）、`top10_ord_eq = 18/24`；反觀現行耦合 `crn_seed` 之 `top10_ord_eq` 驟降至 `4/24`（自然 `3/18`、Oracle `1/6`）。
  - **停止判定：** 停止將數值 $r$ 本身視為中盤局部核心之資訊瓶頸。

### 2.2 E4-Standalone + E4b + E5：真正無 `BC-4` 獨立精確求解（1–6L）與 9L 複雜度撞牆定位
- **實作元件：** 啟動時由 `FastShapeTable::jstris_180()` 驗證 §8.2 生產式模板數 `[1, 0, 3, 1, 1, 2, 2]`（`I=1, O=0, T=3, S=1, Z=1, L=2, J=2`）；結合 `LB_src`（§9.2 來源—Hold—洞順序鬆弛 DP，查詢耗時 `3–21 μs`）、`z`-分層生產／準備手搜尋、完備幾何超集合、完備狀態鍵 `(FastBoard, Option<u8>, q_cursor)` 置換表、完備官方 180° 原子 BFS 物理認證與封邊，以及 **§2.4 頂界完備保護（`ceiling_touched`）**。
- **核心數據（Run `49101631436`，200 題，精確求解器完全不呼叫 `BC-4` 取得初始上界）：**

| 實驗組 | `N` | 閉合率 (`CERT`+`UNSAT`) | `CERT_OPT` | `UNSAT_WIN` | `UNK_LIM` | `UNK_CEIL` | `ceiling_hit` | `BC-4` 次優 | E5 不可達 | 獨立精確均值 (`ms`) | `BC-4` 端到端均值 (`ms`) | 全組提速 | **僅雙有解組提速** |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`legal_1_3l`** (`b≤6/7`) | 96 | **100.0%** | 89 | 7 | 0 | 0 | **0** | 0 | 13 | **18.80** (中位 `0.39`) | 485.83 | **25.8×** | **69.5×** (`N=89`) |
| **`legal_4_6l`** (`b≤6/7`) | 68 | **100.0%** | 23 | 45 | 0 | 0 | **0** | **1** | 72 | **3.11** (中位 `0.60`) | 16,409.65 | **5,279×** | **288.4×** (`N=23`) |
| **`offline_4_6l`** (`K=12`) | 24 | **75.0%** | 18 | 0 | 6 | 0 | **0** | **3** | 99 | **738.08** (中位 `10.19`) | 7,573.47 | **10.3×** | **34.5×** (`N=18`) |
| **`offline_clean9`** (`K=15`) | 12 | **0.0%** | 0 | 0 | 9 | **3** | **7** | — | 3 | 6,525.57 | — | — | — |

- **【實證支持】完備性與適用邊界精確定位：**
  1. **獨立 `Stacker` 物理重播 100% 通過：** 全部 **39 題**有解真實 100L 殘局 `natcap`（31 題 `1–3L` + 8 題 `4–6L`）之精確見證與 `BC-4` 落子序列，獨立重播於官方 Jstris 180° `block_stacker::Stacker` 皆 **`39/39` 零偏差**。
  2. **§2.4 頂界保護有效運作：** 全部 `1–6L`（`188/188` 題）`ceiling_hit = 0`，所有 `CERT_OPTIMAL_FOUND` 與 `PROVED_UNSAT_WINDOW` 證書皆嚴格位於 `y < 20` 完備域內；`offline_clean9` 有 `7/12` 題觸及 `y >= 20`，保護機制成功攔截 `3` 題為 `UNKNOWN_CEILING_BOUNDARY`，避免假 `PROVED-UNSAT`。
  3. **首度於嚴格合法已知片種窗口內認證 `BC-4` 次優解：** `id=103`（`legal_4_6l/clean`，`4L`，`K=6`）精確最優 **`5` 顆**（`0.92 ms`）勝 `BC-4` **`6` 顆**（`1,194 ms`）；另離線 `6L` 閉合組 `3/5` 認證次優（`id=186` `9` vs `11`、`id=190` `7` vs `8`、`id=191` 修正動態 `bag_mask` 後 `9` vs `12`）。
  4. **E5 物理 BFS 認證必要性：** `17/200` 題觸發幾何不可達邊封鎖（共 `187` 次命中，單題最高 `51` 次），證實純幾何搜尋在 `≥ 2L` 會產生不可達偽見證。
  5. **精確複雜度撞牆點精準定位於準備手預算 `z = 3..4`：** `offline_4_6l` 全部 6 題 `UNKNOWN_LIMIT` 與 `offline_clean9` 全部 12 題皆於 `z_wall = 3..4` 撞上 `500K` TT 狀態上限（`clean9` 全數完成 `z = 0..2` 窮盡認證，推升 `lb_cert` 至 `12–13`）。**停止暴力精確求解完整 `9L`。**

---

## 3. Phase 11：真實 100L 殘局精確挑戰者（11A／E7）與持續補行局部核及出口債（11B／E2–E3）

### 3.1 Phase 11A（E7）：真實 100L 殘局精確挑戰者＋獨立安全提前停止（`650001..=650016`，Run `49117593126`）
為避免提前淘汰干擾殘局專家的真實效益評估，實驗嚴格分離「完整 100L 精確挑戰者」與「安全提前停止」兩項量測：

- **Arm B（精確殘局挑戰者，全數跑完完整 100L、零提前淘汰）vs `A0_Formal`：**
  - **【實證支持】顆數完全平手：** `A0_Formal = 186.312`（`16/16`，最佳 `177`）vs `E7_ExactEndgame = 186.312`（`16/16`，最佳 `177`），**`delta = +0.000`（`0W / 0L / 16T`）**；殘局（`rem_g ≤ 6`）均為 `8.938` 顆。
  - **【實證支持】真實殘局閉合分布（64 次呼叫，`ceiling_hit = 0`，`UNKNOWN = 0`）：** **16/16 局皆在抵達 `2L` 前閉合**（`6L`: 2 局、`5L`: 3 局、`4L`: 8 局、`3L`: 3 局；`1–2L` 從未被觸及、`3L` 僅出現 `1` 次 `PROVED_UNSAT_WINDOW`）。精確求解總 CPU 僅 **`0.060s`**，節省 **`12.9%`** 殘局 CPU（`113.01s` vs `129.73s`），但因中盤佔整局 CPU `98.3%`（`7,361.7s`），殘局提速僅佔整局 `0.22%`。
  - **停止判定（E6）：** 因真實 100L 殘局在 `≤ 6L` 已 `16/16` 平手精確最優且 `1–3L` `PROVED_UNSAT_WINDOW` 幾乎不出現，**停止投入 E6（1–3L 合法機會 DP）與進一步殘局微優化**。
- **獨立安全提前停止量測（【數學證明】零假陰性保證：`pieces_used + lb_cert > B_target` 且 `ceiling_hit == 0`）：**
  - `B_target ≤ 161`：中止 `16/16`、**`false_neg = 0`**、節省整局總 CPU **`27.9%`**（`2,084.6s / 7,474.7s`，等效 **`1.39×`** 刷榜吞吐）。
  - `B_target ≤ 170 / 175 / 180 / 185`：分別節省 **`17.5% / 11.6% / 7.0% / 2.6%`**，全數 **`false_neg = 0`**（`≤ 180` 完整保留全部 3 局 `177/177/178` 達標局）。

### 3.2 Phase 11B（E2／E3）：無全局 `r` 持續補行局部核與出口債因果拆解（`660001..=660012`，Runs `49117616322` + `49119994644`）
全面啟用 E1 之 `decouple_crn_seed_from_r = true`：

- **Part 2（中盤 `ds ≈ 30` 入口，當段 9L＋共同凍結 `M1` 評估器後段 9L 出口債拆解，`12/12` 完賽）：**

| 策略組 | 當段 9L (`seg1_9L`) | 出口盤面 (`rows / g / cap`) | **後段 9L 出口債 (`seg2_debt`)** | **合計 18L (`tot_18L`)** | `seg1` CPU |
|---|---:|---|---:|---:|---:|
| **`M1_TrueR_Formal`**（真實 `rem_g`＋持續補行） | 18.083 | `9.83 / 7.00 / 2.83` | **15.667** | **33.750** | 40.7s |
| **`M0_ContLocal_NoR`**（中盤固定 `r = 53` 不見全局 `r`＋持續補行） | **18.000** (`-0.083`) | `9.25 / 6.67 / 2.58` | **15.083** (`-0.583`) | **33.083** (`-0.667`) | 40.6s |
| **`M2_FiniteDrain_NoRefill`**（`r = g_vis`，關閉補行模擬） | 18.417 (`+0.333`) | `9.75 / 7.08 / 2.67` | **17.667** (**`+2.000`**) | **36.083** (**`+2.333`**) | 30.5s |

- **Part 1（完整 100L 配對，修正 `pcs < 320` 上限後 `12/12` 全數完賽）：**
  - `M1_TrueR_Formal`：**`185.500`**（`min=174, max=193`, `403.8s/局`）
  - `M0_ContLocal_NoR`：**`185.000`**（`min=177, max=192`, `449.8s/局`，**`delta = -0.500`，`4W / 4L / 4T`**）
- **【實證支持（嚴格限縮適用範圍）】**
  1. Phase 9C-0 有限局部化退步（`+7.19` 顆）的主因已被因果分離為**關閉持續補行模擬所導致的出口債**（`M2` 後段出口債 `+2.000` 佔 18L 總懲罰 `+2.333` 之 **`85.7%`**）。
  2. 在目前 `N = 12` 樣本中，不必知曉整局是 100L 還是 1000L 的持續補行局部核 `M0_ContLocal_NoR` **未觀察到明顯退步**；但此結果尚不構成 `M0` 與 `M1` 完全等價之證明，亦未涵蓋 `≤ 161` 預算條件化尾部分布策略。

---

## 4. Phase 12：將數學局部求解元件移植至持續補行中盤（12A–12D）

### 4.1 持續補行中盤移植之正向工程與數學成果（保留價值）
- **【數學證明＋實證支持】官方 Jstris §2.1 持續補行下的精確局部可解性：**
  依 §2.1 補行規則（`lines == 0` 於底層 `row 0` 推入 `9 - G` 列未知垃圾、`ds > 0 && G < 3` 推入 1 列），新補入列嚴格位於上方已知 `d` 列垃圾洞之下方；只要未觸及頂界（`norm_i + mat_rows + u_spawned ≤ 20`），上方已知 `d` 洞與 cap 之相對幾何完全不變。因此 Phase 10 的全套精確元件（`LB_src`、`z`-分層搜尋、幾何超集合、狀態去重與官方 180° 物理 BFS 認證）可**無縫移植至持續補行中盤**。
- **實證覆蓋率、速度與物理安全性：**
  - 在 `60 ms` 限額內，**`63/64 (98.4%)`** 中盤盤面找到物理認證多出口根動作，平均覆蓋 **`18.1` 個不同根動作 / `529.1` 個出口**（12A，`47.3 ms` vs `BC-4` `3,307 ms`）。
  - 在完整 100L 真實 `Stacker` 即時部署中（12D），跨越 **`2,601` 顆數學專家接管落鎖**（MPC `997` + OpenLoop `1,604`），逐步核對即時補行位移 `u_shift`、片種與官方 180° `SD`-only 合法輸入重建，達成 **`safety_aborts = 0`**、**`32/32` 完賽、零 top-out**。

### 4.2 Phase 12A–12D 系統性實驗結果（候選生成、候選注入、完整路徑與 100L 接管）

| 子階段 | 設計與機制 | 樣本 / Run | 核心量化結果 | 關鍵歸因 |
|---|---|---|---|---|
| **12A** (`MathMidgameExpert` v1 多出口枚舉) | 枚舉 `d∈{1,2,3}, z∈{0,1,2}` 多出口，以 `b×100 + 4-CRN V_BC4(exit)` 選根動作 `m_math` | 64 中盤盤面 (`670001..=670016`)<br>Run `49125097152` | `63/64` 有解；與 `BC-4` 首選一致 `48/63 (76.2%)`；15 分歧中有 **6 個不在 `BC-4` top-10**；直接替換 9L 退步 `+0.800` (`6W/8L/1T`)；單步 `47.3 ms` vs `3,307 ms` | 4 筆大幅敗北（`+6.50, +3.75, +2.25, +2.12`）皆源自短視野 `d=1, b=1..2` **Horizon Bias**（忽略後續 `q[1..6]`）；另有單 RNG 耦合瑕疵（見 §5） |
| **12B** (完整 100L 單步根動作注入) | 將 `d∈{2,3}` top-4 根動作注入 `BC-4` 同一套 16-world CRN `root_pimc` (`set_extra_math_roots`) | 12 局 100L (`680001..=680012`)<br>Run `49125738045` | `Base = 184.667` vs `Inject = 185.000` (`+0.333`, `0W/1L/11T`)；2,008 步注入 `849` 根動作，**`root_pimc` 勝出僅 `1/2,008 (0.05%)`**（`seed 680001`: `181` vs `177`）；CPU `407.3s` vs `382.6s` | `BC-4` Stage-1 Beam（`width=80`）在 `99.95%` 步數已納入 `root_pimc` 勝出根動作；**【已否定特定實作】停止單步根注入** |
| **12C** (完整 `b`-步精確路徑＋出口競爭) | 預先獨立 RNG 生成 16 共同 CRN 世界；三組比較 `BC4_S1` vs `MathFullPath(b 步)` vs `MathStep1`（均接 `Beam-24` 共同續政策） | 59/64 有解 (`690001..=690016`)<br>Run `49127685322`<br>(`0/2,832` 失敗) | `d == 2` (`N=39`): `Full +0.716`, `S1 +0.301`<br>**`d == 3` (`N=20`): `Full -0.028` (`8W/10L/2T`), `S1 -0.303` (`4W/1L/15T`)**<br>代表案：`690008 ds=15` (`same1=1`) 完整 5 步勝 `-1.69` 顆；`690011 ds=55` 勝 `-2.12 / -2.56` 顆 | 在 `{d=2,3}` 競爭中由 `d=3` 勝出時顯現多步路徑與出口之獨立價值；但續政策為無 PIMC `Beam-24`，低估了連續 `b` 步正式 `BC-4` |
| **12D** (完整 100L 三組配對確認) | `{d=2,3}` 競爭中由 `d=3` 勝出即接管（`legal_obs_hash` 合法 RNG）：`M0_Base` vs `M0_Math3L_MPC` vs `M0_Math3L_OpenLoop` | 16 局 100L (`710001..=710016`)<br>Run `49128559781` | `Base`: **`185.500`** (`min=174`, `400.2s/局`)<br>`MPC`: **`189.000`** (`+3.500`, `3W/13L/0T`, **`min=172`**, 接管 `33.0%`, `278.0s/局` = **`1.44×`**)<br>`OpenLoop`: **`198.250`** (`+12.750`, `0W/16L/0T`, `min=191`, 接管 `50.6%`, `214.3s/局` = **`1.87×`**) | **【已否定特定實作】** 以凍結 0-ply `V_BC4(exit)` 評分之 `b=3..5` 數學路徑直接繞過 `h=10` 16-world CRN `root_pimc` 造成系統性退步 |

### 4.3 `seed 710011`（`MPC = 172` vs `Base = 190`）與單位 CPU 左尾效率之 **【UNKNOWN】** 判定
- 在 Phase 12D 中，`M0_Math3L_MPC` 雖在平均顆數上明確退步 `+3.500` 顆（`3W/13L/0T`，左尾 `≤185` 為 `4/16` vs `Base 7/16`），但在 **`seed 710011`** 卻打出全實驗三組最佳成績 **`172` 顆**（勝 `Base 190` 達 **`-18` 顆**，單局 CPU `277s` vs `525s`），且整體單局 CPU 壓低至 `278.0s`（**`1.44×`** 提速）。
- **為何「單位 CPU 左尾成功效率 $P(X \le 161) / \text{CPU}$」目前仍為 【UNKNOWN】：**
  1. `N = 16` 遠不足以估計極端左尾機率 $P(X \le 161)$（三組皆為 `0/16`）；
  2. 平均右移 `+3.50` 顆在固定變異數下會急劇壓低極端左尾機率（通常超過 `1.44×` 算力倍數所能補償），但 `MPC` 是否因策略切換引入不同尾部分布或更高變異數（如 `710011` 之 `172`），在 `N = 16` 下完全無法區分隨機波動與真實尾部分布差異。
  3. 因此我們**既不宣稱 `MPC` 改善左尾，亦不將 `172` 視為有效突破證據**，明確標記為 **【UNKNOWN】**。

---

## 5. 重要程式缺陷、審查修正與受影響結論之適用範圍

| # | 缺陷位置與內容 | 發現來源與修正 Commit | 受影響之既有實驗與結論修正 |
|---|---|---|---|
| **1** | `exact_dfs` 延遲物理驗證對 `failed_max_z` 的潛在 TT 污染：若祖先邊已在 `banned_edges` 中、分支在無效前綴下再次失敗於葉節點，`banned_edges.len()` 不變而可能將可解子狀態誤存為 UNSAT | 獨立程式碼審查<br>修正：`4b24352`（改為 `restart_layer`：封邊即中止該層、不寫 TT、清空 `failed_max_z` 保留 `banned_edges` 重啟；1-row 可達但非 `SD`-only 強制 `aborted=true`） | 重測 E4b 受檢樣本（`id=103, 121, 186, 190, 191`）：唯一 `geom_unreach > 0` 之 `PROVED_UNSAT_WINDOW`（`id=121`）與全部 4 筆 `BC-4` 次優結論皆維持不變；後續 11A 與 12A–12D 均已採用修正版 |
| **2** | `verify_inputs_on_stacker` 先檢查 `ds_tot >= target_g` 再檢查 `st.is_top_out()` | 獨立程式碼審查<br>修正：`4b24352`（每次 `hard_drop()` 後先判 `st.is_top_out()`） | Phase 11A–12D 全程嚴格檢查 `!st.is_top_out()`；全部已驗證見證零 top-out |
| **3** | `eval_bc4_end_to_end` 於 E4b 合成題目未即時更新 `bag_mask` | 獨立程式碼審查<br>修正：`4b24352`（改為即時 `BagTracker`） | 重測 `id=191` 後 `u_bc4` 由 `99` 修正為 `12`（`u_exact = 9` 仍勝 `-3` 顆）；`id=103, 186, 190` 不變；11A 起全面於真實 `Stacker` 即時更新 `BagTracker` 與完整 6 顆預覽 |
| **4** | Phase 11B `run_segment` 單次呼叫上限設 `pcs < 160`，導致單次跑完整 100L 的 `M0_ContLocal_NoR` 被截斷於 160 顆 | 自我驗收發現<br>修正：`ebd87c6`（改為 `pcs < 320` 並補跑 Run `49119994644`） | Part 1 已以 Run `49119994644` 完整 12/12 完賽數據取代；Part 2（9L+9L）原即未觸及 160 上限，不受影響 |
| **5** | Phase 12A `eval_crn_9l_world` 在第一手後以同一 `rng` 先抽補行洞再抽未來片種，導致補行數不同時片種序列非嚴格共同 | 獨立程式碼審查<br>修正：Phase 12C（`bd27a06`）改為預先以獨立 `rng_p`、`rng_h` 生成共享陣列並分開紀錄 `fail` | 已於 [`wp_phase12.../REPORT.md`](wp_phase12_midgame_math/REPORT.md) 註記 12A 方法學備註；12C 全面採用嚴格獨立 RNG 預生成 CRN |
| **6** | Phase 12C 共同續政策使用無 PIMC 之 `Beam-24`，且 `~240×` 屬單步推算 | 獨立審查與 12D 實證確認 | 12D 以完整正式 `BC-4` 實測整局 CPU（`1.44× / 1.87×`）並暴露 `+3.50 / +12.75` 顆落差，已於 [`wp_phase12.../REPORT.md`](wp_phase12_midgame_math/REPORT.md) 修正 12C 適用範圍 |

---

## 6. 假說狀態總表（區分「特定實作停止」與「研究方向仍開放」）

| 研究問題 / 假說 | 目前狀態 | 證據與嚴格適用範圍 |
|---|---|---|
| 凍結 `BC-4` 中盤數值 `r` 耦合可由解耦 `crn_seed` 消去（E1） | **【實證支持】** | 葉節點最大偏差 `1 cp`；`23/24` 最佳動作不變（限 $r > 20$ 且 `bit 182 = 0`） |
| 有限 `1–6L` 已知窗口內獨立精確求解具極大速度與完備認證優勢（E4/E5） | **【實證支持】** | `164/164` 閉合、`0 ceiling_hit`、雙有解組快 `69.5×–288.4×`、複雜度撞牆位於 `z = 3..4` |
| 僅部署 `1–6L` 精確求解於 100L 尾局可帶來顆數突破（E7 / E6） | **【已否定特定實作】** | 11A `16/16` 與 `BC-4` 平手（`delta = +0.000`），`1–2L` 未觸及；停止 E6 與尾局微優化 |
| 具數學保證之安全預算提前停止（`pieces_used + lb_cert > 161`） | **【數學證明＋實證支持】** | 11A 證實 `0/16` 假陰性並節省 `27.9%` 整局總 CPU（`1.39×` 刷榜吞吐） |
| 無全局 `r` 持續補行中盤局部核 `M0` 之可行性（E2/E3） | **【實證支持（限 `N=12` 樣本）】** | 11B 證實 9C-0 退步 `85.7%` 來自關閉補行之出口債；`M0` 於 `N=12` 未觀察到退步（`185.0` vs `185.5`），但尚非完全等價證明 |
| 精確數學局部元件可無縫移植至官方 §2.1 持續補行中盤（12A–12D） | **【實證支持（工程與結構）】** | `98.4%` 覆蓋率、`2,601` 顆即時 `Stacker` 落鎖 `0` 安全中止、單步 `< 50 ms` |
| 以凍結 0-ply `V_BC4(exit)` 評分之 `b ≤ 6` 數學求解器直接接管或單步注入中盤 `root_pimc`（12A–12D） | **【已否定特定實作】** | 12B 注入僅 `0.05%` 勝出；12D 直接繞過 `root_pimc` 退步 `+3.50`（MPC）與 `+12.75`（OpenLoop）；**停止此特定接管實作** |
| **數學局部求解、多尺度專家與競爭式策略架構本身** | **【未充分驗證／仍開放】** | 12D 失敗精確定位於「以 0-ply 凍結出口估值繞過 `h=10` `root_pimc`」，**並未否定**下列四項尚未探索之核心方向（見 §7） |

---

## 7. 尚未探索的高價值方向與路線 A 嚴格區分

### 7.1 尚未探索的四項中盤核心研究方向（未被 Phase 12D 否定）
1. **改進持續補行中盤「出口價值函數」本身：** Phase 12D 顯示 `MathMidgameExpert` 能在 `45 ms` 內精確枚舉 500+ 物理認證持續補行出口，但以凍結 0-ply `V_BC4(exit)` 挑出的出口仍輸給 `h=10` `root_pimc` 達 `+3.50` 顆。這直接拋出核心問題：**瓶頸究竟在搜尋結構，還是在 0-ply 出口價值模型無法準確預測持續補行後的 9L 續局成本？** 若能以真實持續補行續局成本（或深層 `root_pimc` 估值）校準／改進出口價值函數，多出口精確枚舉的 `50 ms` 結構優勢才可能真正轉化為決策改善。
2. **保留 Incumbent（既有較佳策略）的真正競爭式多尺度架構：** Phase 12D 是「無條件以 `d=3` 數學路徑直接接管、完全放棄 `BC-4`」，而非您原本構想的「**保留 incumbent 策略與其剩餘規劃，僅在挑戰者於共同且校準的評估目標下嚴格勝出時才切換**」。若將數學路徑的精確出口盤面 `E_math`（而非僅單步根動作）直接送入共同深層 `root_pimc` 與 `BC-4` incumbent 競爭（避免 `root_pimc` 窄寬度重搜丟失 `b`-步精確路徑），尚未測試過。
3. **跨題目與跨步數的能力重用（Search Reuse / Pattern Cache）：** 目前每步皆從零重建 `MathMidgameExpert` 與 `BC-4` 搜尋樹，尚未量測新片種揭露後的搜尋圖重用、高頻低 `cap` 洞型模板快取或跨尺度下界記憶化之實質 CPU 收益。
4. **較深尺度局部求解（`d = 4..6` 或混合精確前綴＋持續補行續搜）：** Phase 12C 顯示 `d = 2 → d = 3` 隨視野拉長品質單調改善；若將已知窗口（含合法 7-bag 延長至 `K = 7`）內之 `d = 4` 或精確多步前綴與持續補行 `h = 6..10` 續搜結合，其效益尚未探索。

### 7.2 路線 A（算力效率）之嚴格方法學區分
在追求 `≤ 161` 顆紀錄的「單位 CPU 成功效率」上，必須嚴格區分兩種性質完全不同的提速機制：
- **A1. 具數學保證之預算提前停止（Safe Budget Early-Stop）：** 基於可採下界 `pieces_used + lb_cert > 161`（`ceiling_hit == 0`），具有 **【數學證明】0% 假陰性保證**，Phase 11A 已實證可節省 **`27.9%`** 整局 CPU（`1.39×` 吞吐）。
- **A2. 經驗式早停 `root_pimc`（例如依 Stage-1 候選分差跳過 `root_pimc`）：** 屬於**啟發式速度／品質權衡**，可能遺漏 `root_pimc` 反轉的關鍵左尾決策，**絕不能稱為「無損」**；若未來探索，必須嚴格量測對左尾分布與 `BC-4` 反轉案例的實際損耗。

---

## 8. 提請 GPT-6 Pro 第六次獨立研究評估之核心問題

1. **對 Phase 10–12 證據鏈的獨立審查：** E1、E4/E5、E7、E2/E3 與 Phase 12A–12D 的實驗設計、統計推論與停止邊界是否存在尚未發現的隱藏混雜、方法學漏洞或過度歸因？
2. **突破 `≤ 161` 顆的真正主瓶頸定位：** 在尾局（`≤ 6L`）已被證實幾乎零改善空間、單步根注入僅 `0.05%` 勝出、且中盤 0-ply 出口接管輸給 `h=10` `root_pimc` `+3.50` 顆之後，**距離合法 `≤ 161` 顆的最大可回收缺口**，應優先從哪個方向突破：
   - (a) 將數學專家的**完整 `b`-步精確出口盤面 `E_math`** 送入共同深層 `root_pimc`（保留 incumbent 的真正競爭式策略）；
   - (b) 針對持續補行中盤重新設計或訓練**出口價值／剩餘成本分布模型**（以 `M0` 持續補行局部核為乾淨載體）；
   - (c) 結合 **A1 數學保證提前停止** 與更深／更低方差的合法規劃架構（或針對 `≤ 161` 預算的風險條件化中盤規劃）；
   - (d) 其他我們尚未意識到的數學或演算法結構？
3. **跨步重用與多尺度專家的可行性判斷：** 在已知 `z = 3..4` 複雜度撞牆點與 `h = 10` `root_pimc` 強度下，多尺度競爭式專家與跨步搜尋重用是否值得投入下一階段實驗？若值得，最小可證偽實驗應如何設計？
