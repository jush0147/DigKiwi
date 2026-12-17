# DigKiwi 研究階段總結（Phase 4 證據交接：Stage 1 – Stage 4）

> **文件用途**：本文件彙整自 GPT-6 Pro 第二份獨立研究審查報告（`digkiwi_phase3_independent_review_zh_TW.md`）之後，於 `research/gemini-roadmap` 分支完成的全部研究工作（`821bd00` 至 `8272792`），供 GPT-6 Pro 進行第三次獨立研究評估。
> **撰寫原則**：以完整、客觀、可核查之證據交接為目的，不為既有決策辯護；明確區分 **特定實作失敗** 與 **整個研究方向否定**，並標註每一論斷的證據等級：
> - **`[E]` 實驗直接支持（Empirically Supported）**：有配對實驗、原始 CSV 與重現紀錄直接支撐。
> - **`[A]` 合理但未獨立驗證的歸因（Plausible Attribution, Unverified）**：能解釋觀察現象，但尚未以專門對照實驗單獨驗證。
> - **`[H]` 尚未驗證之研究假說（Open Hypothesis）**：尚缺實證數據支持。

---

## 0. 專案基準、凍結狀態與最終目標

- **最終研究目標**：**官方 Jstris 100L Cheese Race（180° 旋轉、§2.1 `9/3` 補行、§2.2 `JstrisRounded` 洞位核、§2.3 首袋無 `S/Z` 開局、§2.4 20 行可視＋1 行 deadline 頂出判定）、嚴格合法 Next-5 資訊、單局 `<= 161` 顆完賽**（目標為實質可達 `<= 161`，而非僅壓低平均顆數）。
- **分支與凍結狀態**：
  - `main` 全程凍結於 **`22c5b76`**（未動）。
  - Legacy 模式與預設凍結模型 [`models/spatial_bc4.txt`](../models/spatial_bc4.txt) 全程未修改。
  - 所有研究程式碼、實驗模型與原始數據皆位於 `research/gemini-roadmap`（目前 `HEAD = 8272792`）。
- **目前官方 180° 合法 Next-5 暫定基準（`BC-4 + H=10, B=36 + #13A cvar=+25 + jstris_official_rules + no_hallucinated_goal`）**：
  - 跨 5 批互不重疊的未見種子正式對局（共 **`N = 192` 局**，`0/192` 頂出）：
    - Step 3 Held-out (`360001..=360032`, `N=32`, Run `47836815024`): Mean `185.97`
    - Stage 1 (`370001..=370064`, `N=64`, Run `47903768974`): Mean `186.59` (SD `5.72`, Min `173`)
    - Stage 2B (`390001..=390032`, `N=32`, Run `47911380642`): Mean `185.75`
    - Stage 3B (`430001..=430032`, `N=32`, Run `47977111437`): Mean `183.41` (SD `5.03`, Min `173`)
    - Stage 4B (`450001..=450032`, `N=32`, Run `47999830817`): Mean `184.53` (SD `4.72`, Min `172`)
  - **`[E]` 綜合基準現況**：加權均數 **`~185.47` 顆**，`0/192` 頂出，單局最佳 **`172` 顆**，**`0/192` 局 `<= 161`**；距 `161` 顆目標仍存在約 `24.5` 顆均數落差（`~4.5σ`）與 `11` 顆最佳局落差。

---

## 1. 階段總覽與可核查索引（Commit / GH Actions Run / 報告 / 原始數據）

| 階段 | 任務內容 | 關鍵 Commit | GH Actions Run | 程式碼 | 報告與原始數據 | 結論／狀態 |
| --- | --- | --- | --- | --- | --- | --- |
| **Phase 3 審計修正** | 修復 `upper_bound_non_o` 池大小與 `bag_mask` 錯誤，重驗 90 列與勘誤 | `821bd00` | 本地確定性重跑 | [`wp_step3_budget_dp.rs`](../blockfish-engine/examples/wp_step3_budget_dp.rs) | [`wp_step3_budget/REPORT.md`](./wp_step3_budget/REPORT.md)、[`PHASE_SUMMARY.md`](./PHASE_SUMMARY.md) | **已完成**：89/90 不變，1/90（`seed 330010, w=3`）上修閉合 |
| **Stage 1** | 64 局官方 180° 真實 `161 - n` 預算軌跡與精確 `O(1)` 7-bag non-O 上界 | `df12782`, `b83007e`, `019efc3` | [`47903768974`](https://github.com/jush0147/DigKiwi/actions/runs/47903768974) | [`wp_stage1_reachability.rs`](../blockfish-engine/examples/wp_stage1_reachability.rs) | [`wp_stage1_reachability/REPORT.md`](./wp_stage1_reachability/REPORT.md)、[`stage1_180_64g.csv`](./wp_stage1_reachability/stage1_180_64g.csv) | **已完成**：`U_nonO==0` 均於 lock `121.7`（`w=+3.67`）觸發，提供 `1.53×` 無損早停 |
| **Stage 2 / 2B** | 單次揭露代理切片（128 狀態）＋ `obs_d2=3`（`H8/B16`）32 局正式 A/B | `019efc3`, `223bb2f`, `1c44dd0`, `5145eea` | [`47910336881`](https://github.com/jush0147/DigKiwi/actions/runs/47910336881)、[`47911380642`](https://github.com/jush0147/DigKiwi/actions/runs/47911380642) | [`wp_stage2_infocut.rs`](../blockfish-engine/examples/wp_stage2_infocut.rs)、[`beam.rs`](../blockfish-engine/src/ai/beam.rs) | [`wp_stage2_infocut/REPORT.md`](./wp_stage2_infocut/REPORT.md)、[`stage2_infocut_128st.csv`](./wp_stage2_infocut/stage2_infocut_128st.csv)、[`obs_d2_ab_32g.csv`](./wp_stage2_infocut/obs_d2_ab_32g.csv) | **已停止 `ObsD2`**：`+2.219 ± 1.135` 顆退步；Stage 2 降級為有缺陷探索性代理 |
| **Stage 3A** | 真實 `w<=12, w<=6`（`U_nonO>0`）Top-6 排序與 `BC-4` 校準審計（`10,728` 次 rollout） | `5145eea`, `e4463c7`, `8729646`, `753e2af`, `c345a3e`, `bfa261f` | [`47962705868`](https://github.com/jush0147/DigKiwi/actions/runs/47962705868)（v1/v2 失敗取消：`47951964906`, `47953725495`） | [`wp_stage3a_real_budget_audit.rs`](../blockfish-engine/examples/wp_stage3a_real_budget_audit.rs) | [`wp_stage3a_real_budget/REPORT.md`](./wp_stage3a_real_budget/REPORT.md)、[`stage3a_cands.csv`](./wp_stage3a_real_budget/stage3a_cands.csv)、[`stage3a_fresh.csv`](./wp_stage3a_real_budget/stage3a_fresh.csv) | **已停止 Top-6 重排**（限定於混合 `4/9` 補行 `B=24` 續局環境，詳見 §3） |
| **Stage 3B** | 假說 A（全資訊 Clairvoyant Beam `H12/B128`, `H16/B256`）與假說 B（多步 `Lower-CVaR` `0/-50/-100`）32 種子配對 | `c345a3e`, `dabe98a` | [`47977111437`](https://github.com/jush0147/DigKiwi/actions/runs/47977111437) | [`wp_stage3b_ab_diag.rs`](../blockfish-engine/examples/wp_stage3b_ab_diag.rs)、[`stacker.rs`](../block-stacker/src/stacker.rs)、[`beam.rs`](../blockfish-engine/src/ai/beam.rs) | [`wp_stage3b_hyp_ab/REPORT.md`](./wp_stage3b_hyp_ab/REPORT.md)、[`stage3b_ab_32g.csv`](./wp_stage3b_hyp_ab/stage3b_ab_32g.csv) | **停止 `Lower-CVaR`**（`+7.22` 退步）；`A2_oracle_16` 完勝 `B0` **`-11.91` 顆（`32W/0L`）** |
| **Stage 3C** | 統一架構 2×2 資訊拆解（`Neither/Pieces/Holes/Both`）＋ `cvar=+50` ＋ `H20/H24` 見證搜尋 | `c25d152`, `82ee737` | [`47988668586`](https://github.com/jush0147/DigKiwi/actions/runs/47988668586) | [`wp_stage3c_info_decomp.rs`](../blockfish-engine/examples/wp_stage3c_info_decomp.rs)、[`beam.rs`](../blockfish-engine/src/ai/beam.rs) | [`wp_stage3c_info_decomp/REPORT.md`](./wp_stage3c_info_decomp/REPORT.md)、[`stage3c_decomp_32g.csv`](./wp_stage3c_info_decomp/stage3c_decomp_32g.csv)、[`stage3c_witness_8g.csv`](./wp_stage3c_info_decomp/stage3c_witness_8g.csv)、[`witness_430004_161pcs.csv`](./wp_stage3c_info_decomp/witness_430004_161pcs.csv) | **純資訊增益 `-2.56`（21.5%）；架構／深度差距 `-9.34`（78.4%，全資訊下測得）；獲 `161` 顆見證** |
| **Stage 4** | 512 局 `A2_oracle_16` 資料收集＋ `BC-5-o180` 兩組訓練＋ 32 種子嚴格合法 Next-5 配對 A/B/C | `0ae2092`, `2bd967b`, `ef0defa`, `8272792` | 收集 v2: [`47996588688`](https://github.com/jush0147/DigKiwi/actions/runs/47996588688)（v1 取消：`47996081819`）；評估: [`47999830817`](https://github.com/jush0147/DigKiwi/actions/runs/47999830817) | [`wp_stage4_oracle_collect.rs`](../blockfish-engine/examples/wp_stage4_oracle_collect.rs)、[`bc5_train.rs`](../blockfish-engine/examples/bc5_train.rs)、[`wp_stage4b_eval_ab.rs`](../blockfish-engine/examples/wp_stage4b_eval_ab.rs) | [`wp_stage4_oracle_train/REPORT.md`](./wp_stage4_oracle_train/REPORT.md)、[`stage4a_oracle_512g_summary.csv`](./wp_stage4_oracle_train/stage4a_oracle_512g_summary.csv)、[`stage4b_abc_32g.csv`](./wp_stage4_oracle_train/stage4b_abc_32g.csv) | **已停止離線 Oracle 蒸餾**：`M1_val` 崩潰（`1/32` 完賽）；`M2_joint` 無增益（`+0.12 ± 2.76`） |

---

## 2. 各階段詳細報告（動機、假設、設計、結果與停止判定）

### 2.1 Phase 3 獨立審查修正：`upper_bound_non_o` 錯誤修復（`821bd00`）
- **動機**：GPT-6 Pro 獨立審查構造出靜態反例（`r=1, w=0, b=1, hold=O, queue=[I,T,S,Z,J,L], bag_mask={O}`），指出原 [`wp_step3_budget_dp.rs`](../blockfish-engine/examples/wp_step3_budget_dp.rs) 的 `upper_bound_non_o` 誤用 `queue.take(b - 1)` 並錯位計算未知袋抽數，錯誤回傳 `0.0`。
- **修正**：改為精確可用佇列上限 `max_q_used = b + usize::from(hold.is_none())`，加入 4 組開機單元回歸斷言，重跑全部 90 列。
- **結果 `[E]`**：**`89/90` 列結果不變**；僅 `1/90`（`seed=330010, w=3`）由 `lb_bc4_1step = 0.7500` 上修閉合至 `1.0000`（使 `w=3` 的 `BC4_1step` 區間由 `[0.875, 0.900]` 閉合為 `[0.900, 0.900]`）。同步更正 `PHASE_SUMMARY.md` 既有報告勘誤（`H12` `1.482×`、`H10` `t_39` `p_1s=0.0486`、無正式 `BC5-joint` 臂等）。

---

### 2.2 Stage 1：真實 `161 - n` 預算可達性與精確 `O(1)` 7-Bag Non-O 剪枝（Run `47903768974`）
- **動機與數學假設**：回應 GPT-6 Pro 第一性原理分析，量測現行正式策略在官方 180° 規則下何時、如何耗盡 `b = 161 - n`（等價於多餘顆數預算 `w = 61 - (n - g)`，注意 `w = 0` 仍可行，非超支），並驗證 O 塊守恆（每顆 O 塊至多清除 0 行下挖垃圾的寬鬆不變量）在精確 7-bag 分佈下的無損早停能力。
- **實驗設計與實作**：於 [`wp_stage1_reachability.rs`](../blockfish-engine/examples/wp_stage1_reachability.rs) 實作閉式 `O(1)` 函式 `upper_bound_non_o_7bag(queue, hold, bag_mask, r, w)`，並於開機時對全部 8,890 個 `(mask, r, w)` 狀態與暴力 DP 交叉比對（誤差 `< 1e-12`）；在 64 個未見官方 180° 種子（`370001..=370064`）上全程記錄每手軌跡。
- **核心結果 `[E]`**：
  - 64/64 完賽（`0` 頂出），均數 **`186.594`**（SD `5.72`，Min `173`，P10 `179.0`，`<=175`: 2，`<=180`: 11，`<=161`: 0）。
  - 結構分解：平均 `O_locks = 26.39`、**`nonO_Z = 60.20`**（達成 `161` 顆約需 `nonO_Z <= 37–39`）、`nds = 63.55`、`rot180 = 56.48`。
  - **平穩中盤消耗**：`nonO_Z` 在 `g = 0..90` 各 10 行區間幾乎均勻分佈（每 10 行 `5.72–6.56` 顆，相對於 `161` 所需之 `~3.8` 顆），反而在 `90..100` 最低（`5.11` 顆）。這表示現有策略的 `~25` 顆差距並非集中於殘局，而是從開局到中盤持續累積。
  - **精確無損早停**：`U_nonO_7bag == 0` 平均於 **lock `121.7`（`g = 64.4`, `w = +3.67 >= 0`）** 觸發，比 `w < 0`（lock `131.7`）早 **`9.9` 手**；64/64 局皆於 `rem_g = 20` 之前即已數學證明無法達成 `<= 161`（最佳局 `370007` 173 顆於 lock `138, g = 78, w = +1` 死亡）。此界提供 **`1.53×` 數學無損早停加速**（未來若進行 `<= 161` 種子搜尋可直接無損剪枝）。
  - *重要界定*：以上軌跡僅反映**現行 `BC-4 + H10/B36 + #13A` 策略的自然入口分佈**，不代表所有合法 Next-5 策略的可達範圍。

---

### 2.3 Stage 2 / 2B：單次揭露非預期性（Non-Anticipativity）切片與 `obs_d2` A/B（Runs `47910336881`, `47911380642`）
- **動機與數學假設**：測試現行 PIMC（對每個採樣世界獨立求 `min`，允許第 2 步以後偷看該世界未知資訊的 strategy fusion）是否在中盤造成顯著決策損失，以及實作 1-step 觀測一致 Expectimax（`obs_d2`：強制同一觀測群組共享第 2 手動作 `a_2`）能否在合法 Next-5 下改善實戰成績。
- **實作與結果 `[E]`**：
  - 於 [`beam.rs`](../blockfish-engine/src/ai/beam.rs) 新增 opt-in `BeamConfig::root_pimc_obs_d2_top_k`（預設 `0`），在 32 種子官方 180° 配對 A/B（`390001..=390032`）測試 `obs_d2=3`（受限於算力，第 2 層降為 `G=4×M=4, K2=5, H=8, B=16`）：
  - **結果**：較基準顯著退步 **`+2.219 ± 1.135` 顆（`t = +1.96`，`185.750 → 187.969`，`14W/16L/2T`，耗時 `1.296×`）**。
- **獨立審查缺陷與停止判定**：
  - Stage 2 診斷程式 [`wp_stage2_infocut.rs`](../blockfish-engine/examples/wp_stage2_infocut.rs) 存在 4 項嚴重實作缺陷（見 §3），已降級為僅供探索參考之代理實驗。
  - 停止／暫緩 `obs_d2=3` 實作（預設維持 `0`）。**`[A]` 歸因**：此為**淺窄樹權衡的特定實作失敗**（`H=8, B=16, G=4, K2=5` 損失的搜尋深寬度大於 ply-2 非預期性收益），並未否定非預期性樹搜尋的數學概念本身。

---

### 2.4 Stage 3A：真實 `w<=12, w<=6`（`U_nonO > 0`）Top-6 排序與 `BC-4` 校準審計（Run `47962705868`）
- **動機**：避開 Stage 2 的局部代理，改以正式官方 180° 基準收集 `U_nonO > 0` 的真實預算轉換點（`w <= 12` 與 `w <= 6`），在 `M_sel = 24` 與獨立 `M_fresh = 32` 世界上以完整至 100L rollout 檢驗：（1）`BC-4` Top-6 候選內是否存在可回收排序誤差；（2）Legacy 訓練的 `BC-4` 在官方 180° 下是否存在對 `180°` 或 `ds=0/1` 的系統性相對誤估。
- **結果 `[E]`（32 種子 `410001..=410032`、64 狀態、383 候選、`10,728` 次完整至 100L rollout）**：
  - 選擇階段（`M_sel = 24`）有 `24/64`（37.5%）節點出現其他候選看似勝過 `rank 0`（表觀 `-0.833` 顆）；但獨立 **Fresh-32 CRN 驗證完全反轉**：
    - 條件 `ΔE[N_tot]`（`alt - base`）：**`+0.730 ± 0.579` 顆（`t = +2.57`，顯著更差，`8W/16L/0T`）**；無條件 **`+0.274 ± 0.233` 顆**。
    - `ΔP10[N_tot] = +0.708 ± 0.791`、`ΔP_surv10 = -0.0482 ± 0.0516`（`w12` 處 `-0.1156 ± 0.1129`, `t = -2.09`）；`P_161 = 0 / 10,728`（單次最佳 `165` 顆）。
  - `rank 0..5` 結果嚴格單調（`E[N_tot]`: `189.51 → 191.04 → 191.56 → 192.11 → 192.45 → 192.99`；`bc4_rating` 狀態內平均 Pearson `r = +0.733`，pooled `r = 0.757`）。
  - 狀態內相對校準偏差（`Δraw - Δactual`）整體為 `-0.17 ± 0.34`（`t = -1.00`），`rot2` 與 `ds1` 亦無顯著偏差。
- **嚴重程式碼審查缺陷與適用範圍限定（詳見 §3）**：
  - 外層續局迴圈的 `jstris_refill_count` 誤採 `4/9` 補行邏輯而非官方 §2.1 `9/3`，加上重建續局時 `reset_bag()` 與 post-spawn 手動補行。
  - **停止判定與限定**：Stage 3A 支持停止「在現行 `B=24` 續局下對 `BC-4` Top-6 做單步重排與推測性自蒸餾」，但**僅適用於該混合 `4/9` 補行 `B=24` 續局環境，不構成精確 §2.1 `9/3` 校準審計，亦未證明全策略空間下重排或重訓的理論上限為零**。

---

### 2.5 Stage 3B：假說 A（全資訊 Clairvoyant Beam 上界）與假說 B（多步 `Lower-CVaR`）（Run `47977111437`）
- **動機與設計**：全程改用**無中斷正式 `Stacker`**（零中盤重建、精確 §2.1 `9/3` 補行與 §2.4 頂出）於 32 個未見種子（`430001..=430032`）同步檢驗 6 臂（共 192 局，`0/192` 頂出）：
  - **假說 B（合法 Next-5 多步風險偏好）**：將 `root_pimc_cvar_pct` 擴充為有號 `[-100, 100]`（`>= 0` 與既有位元一致），比較 `B0 (+25)`、`B1 (0)`、`B2 (-50)`、`B3 (-100)`。
  - **假說 A（全資訊可行解上界，非最優性認證）**：透過只讀 `Stacker::peek_future_pieces` / `peek_future_holes` 執行獨立全資訊 Beam（使用 `BC-4` 葉節點估值、精確 §2.1 `9/3` 補行、無 Stage-1 根剪枝）：`A1_oracle_12`（`H=12, B=128`）與 `A2_oracle_16`（`H=16, B=256`）。
- **核心結果 `[E]`（`N = 32` 同種子配對）**：

| Arm | 均數 (SD) | Min / P05 / P10 / P90 / Max | `<=165` / `<=170` / `<=175` | `nonO_Z` | 與 `B0` 配對差 (`95% CI`) | W / L / T | Avg `s/g` |
| --- | ---: | :---: | :---: | ---: | ---: | :---: | ---: |
| **`B0_cvar_p25`** | **183.41** (5.03) | 173 / 175.6 / 177.1 / 189.9 / 194 | 0 / 0 / 2 | 57.44 | 基準 | — | 696.2 |
| `B1_cvar_0` | 185.75 (6.26) | 172 / 176.2 / 178.1 / 195.6 / 198 | 0 / 0 / 2 | 59.44 | `+2.34 ± 2.12` (`t=+2.25`) | 9 / 19 / 4 | 700.4 |
| `B2_cvar_m50` | 187.12 (6.64) | 174 / 174.6 / 176.2 / 195.0 / 200 | 0 / 0 / 3 | 60.62 | `+3.72 ± 2.36` (`t=+3.21`) | 10 / 21 / 1 | 702.6 |
| `B3_cvar_m100` | 190.62 (6.95) | 177 / 181.6 / 183.0 / 200.7 / 204 | 0 / 0 / 0 | 63.62 | **`+7.22 ± 2.33` (`t=+6.31`)** | 3 / 27 / 2 | 708.2 |
| **`A1_oracle_12`** | **177.97** (4.28) | 167 / 173.0 / 173.0 / 182.9 / 190 | 0 / 1 / 9 | 52.94 | **`-5.44 ± 2.45` (`t=-4.52`)** | 26 / 6 / 0 | 27.7 |
| **`A2_oracle_16`** | **171.50** (4.42) | **165 / 165.0 / 166.0 / 178.9 / 180** | **3 / 13 / 26** | **47.34** | **`-11.91 ± 2.14` (`t=-11.35`)** | **32 / 0 / 0** | 67.8 |

- **停止與推進判定**：
  - **停止 `Lower-CVaR`**：`+25 → 0 → -50 → -100` 使均數、SD、右尾與左尾全面惡化（證實放大對幸運假想世界之過度依賴）。但需注意：**否定 PIMC 的 Lower-CVaR 聚合不等於否定「直接最佳化真實 `<= 161` 預算成功率」的方向**。
  - **推進 Stage 3C**：`A2_oracle_16` 比 `A1_oracle_12` 再降 **`-6.47 ± 1.91` 顆（`t = -6.92`, `29W/3L/0T`）** 且尚未飽和，遂設計 Stage 3C 拆解資訊與搜尋架構貢獻並尋找 `<= 161` 見證。

---

### 2.6 Stage 3C：統一架構 2×2 資訊來源拆解、上尾 `+50` 邊界與 `<= 161` 見證（Run `47988668586`）
- **動機與設計**：為避免把搜尋架構差異混入資訊收益，於 [`beam.rs`](../blockfish-engine/src/ai/beam.rs) 新增 opt-in `BeamSearcher::set_oracle_overrides(pieces, holes)`，在**完全相同的搜尋架構**（`BC-4 + H=10, B=36 + #13A cvar=+25`，同批 32 種子 `430001..=430032`）執行完整 2×2 因子實驗（`Neither / Pieces-Only / Holes-Only / Both`），並加測合法 Next-5 `B4_cvar_p50`（`cvar = +50`），另於 Stage 3B 最佳 8 種子執行 `A3_oracle_20`（`H=20, B=512`）與 `A4_oracle_24`（`H=24, B=1024`）。
- **核心結果 `[E]`**：
  1. **統一架構 2×2 資訊拆解（`N = 32` 配對）**：
     - `Neither (B0)`: `183.41` ｜ `Pieces-Only`: `181.81` ｜ `Holes-Only`: `183.22` ｜ `Both (F_both)`: `180.84`
     - `Pieces-Only - Neither`: `-1.59 ± 2.47` (`t=-1.31`) ｜ 主效應 Pieces: **`-1.98 ± 2.00`** (`t=-2.03`)
     - `Holes-Only - Neither`: `-0.19 ± 2.56` (`t=-0.15`) ｜ 主效應 Holes: **`-0.58 ± 2.23`** (`t=-0.53`)
     - 交互作用 `Pieces × Holes`: **`-0.78 ± 3.14`** (`t=-0.51`，未達顯著)
     - **純資訊總增益（`F_both - B0`，於 `H=10, B=36` 內）**：**`-2.56 ± 2.19` 顆**（`t = -2.39`, `18W/10L/4T`，僅佔 `B0 → A2` `-11.91` 顆的 **`21.5%`**）。
     - **全資訊下的搜尋架構／深度差距（`A2_oracle_16 - F_both`）**：**`-9.34 ± 2.04` 顆**（`t = -9.33`, `31W/0L/1T`，佔 **`78.4%`**）。
     - **關鍵限制（禁止過度外推）**：此 `-9.34` 顆差距係在**全資訊條件下**測得（混合了 `H=10 → H=16` 超出 Next-5 資訊協同、無 Stage-1 `32→10` 根剪枝、以及 `B=36 → B=256` 寬度差異），**絕不代表合法 Next-5 下可直接回收 `-9.34` 顆**。
  2. **合法 Next-5 `cvar_pct` 完整倒 U 曲線（32 同種子）**：
     - `-100: 190.62` ｜ `-50: 187.12` ｜ `0: 185.75` ｜ **`+25: 183.41`（最佳）** ｜ `+50: 186.03`（`+2.62 ± 1.65`, `t=+3.25` 顯著退步）。
  3. **官方 180° `<= 161` 存在性見證與平台期（Top-8 種子）**：
     - **`seed = 430004`（`A4_oracle_24`, `H=24, B=1024`）達成 `161` 顆**（`o_locks = 23, nonO_Z = 38, nds = 54, rot180 = 57, dead_lock = -1`），完整 161 手按鍵軌跡已確定性重現並歸檔於 [`witness_430004_161pcs.csv`](./wp_stage3c_info_decomp/witness_430004_161pcs.csv)。
     - 另於 Stage 4A 512 局 `A2_oracle_16` 收集過程中，**`seed = 500425` 進一步達成 `160` 顆**（詳見 [`stage4a_oracle_512g_summary.csv`](./wp_stage4_oracle_train/stage4a_oracle_512g_summary.csv)）。
     - 8 種子均數：`B0 (183.62) → F_both (181.62) → A1 (176.12) → A2 (166.12) → A3 (167.00) → A4 (165.62)`（注意此 8 種子係依 `A2 <= 168` 篩選，含選擇偏差；在 `BC-4` 葉節點下，`H=16` 之後已大致進入 `~165–166` 平台期）。
     - *重要界定*：`160/161` 為**全資訊 Clairvoyant Beam 的可行解存在性見證**，既非最優性認證，亦非合法 Next-5 可行解。

---

### 2.7 Stage 4：離線 Oracle 導引官方 180° 估值訓練與合法 Next-5 A/B/C 測試（Runs `47996588688`, `47999830817`）
- **動機**：測試以 `A2_oracle_16`（均數 `~172` 顆、精確官方 §2.1 `9/3` 180° 軌跡）監督訓練官方 180° `SpatialValueModel`，能否將部分 Oracle 幾何估值遷移至嚴格合法 Next-5 學生。
- **資料收集（Stage 4A v2，Run `47996588688`）**：
  - 512 局 `A2_oracle_16`（種子 `500001..=500512`），`512/512` 完賽，Mean = `172.25`（SD `3.61`, Min `160`, `<=161`: 1, `<=165`: 15, `<=170`: 151）。
  - 提取 **`87,678` 筆 `VAL`** 與 **`17,452` 筆 `PAIR`**（僅限 Oracle 淨勝 `>= 1.0` 顆之勝敗對）；特徵 `in_hand` / `avail_mask` 嚴格對齊 [`beam.rs::hand_piece`](../blockfish-engine/src/ai/beam.rs#L3163-L3169) 與 [`beam.rs::avail_mask_from_q`](../blockfish-engine/src/ai/beam.rs#L3146-L3160)，不洩漏未來 oracle 方塊，`PAIR` 盤面亦補齊 `spawn_jstris_official_holes`。
- **模型架構、檔案格式與訓練設定（[`bc5_train.rs`](../blockfish-engine/examples/bc5_train.rs)）**：
  - 由凍結 `models/spatial_bc4.txt`（`SPATIAL_VAL_V5 374 90 64 32`）熱啟動；訓練後由 `SpatialValueModel::save_to_file` 以 `SPATIAL_VAL_V6 1591 90 128 48` 容器格式儲存（**實際活躍維度維持相同 `active_h1 = 64, active_h2 = 32`**，額外維度零填充，故檔案由 335KB 增至 2.2MB，結構容量與 `BC-4` 一致）。
  - 90/10 局獨立切分（`seed % 10 == 0` 為驗證集；`BC-4` 初始：`val_huber = 4.6072`, `val_mae = 3.1522` 顆, `val_pair_acc = 71.18%`）：
    - **`M1_o180_val`**（[`models/spatial_bc5_o180_val.txt`](../models/spatial_bc5_o180_val.txt)）：純價值回歸（`epochs=14, lr=5e-4, w_val=1.0, w_rank=0.0, l2_anchor=2e-3`，依最低 `val_huber` 選 epoch 8）→ `val_huber = 2.5805`（`val_mae = 2.0646` 顆，`-34.5%`）、`val_pair_acc = 65.01%`。
    - **`M2_o180_joint`**（[`models/spatial_bc5_o180_joint.txt`](../models/spatial_bc5_o180_joint.txt)）：強 `BC-4` anchor + 排序對（`epochs=12, lr=1.5e-4, w_val=0.05, w_rank=1.0, l2_anchor=1e-2`）→ `val_huber = 3.1125`（`val_mae = 2.3690` 顆）、`val_pair_acc = 68.90%`（全程未超越 `BC-4` 初始 `71.18%`）。
- **Stage 4B 嚴格合法 Next-5 配對 A/B/C 結果 `[E]`（Run `47999830817`，32 未見種子 `450001..=450032`，相同 `H=10, B=36 + #13A cvar=+25`）**：
  - **`M0_bc4`**：`32/32` 完賽，Mean **`184.53`**（SD `4.72`, Min `172`, P10 `180.0`, Max `193`）。
  - **`M1_o180_val`**：**`1/32` 完賽（10 頂出、21 卡死於 260 手；唯一完賽局 245 顆）**。
  - **`M2_o180_joint`**：`32/32` 完賽，Mean `184.66`（SD `5.99`, Min `175`, P10 `176.1`, Max `200`）；與 `M0_bc4` 配對差 **`+0.12 ± 2.76` 顆（`t = +0.09`, `14W/17L/1T`）**。
- **停止判定與歸因**：
  - **停止**離線 Oracle 軌跡單輪蒸餾。
  - **`[A]` 歸因**：（1）`M1_o180_val` 崩潰源於 **off-policy 狀態分佈偏移**（`A2_oracle_16` 幾乎只經過低堆疊乾淨盤面，純回歸削弱了 `BC-4` 對合法 Next-5 高危／凌亂盤面的懲罰，同時使其 `val_pair_acc` 由 `71.18%` 跌至 `65.01%`）；（2）`M2_o180_joint` 無法超越 `BC-4` 源於**全資訊教師與合法學生之資訊錯配**（Oracle 排序對依賴 Next-5 之後的隱藏方塊／洞位，對合法學生而言具不可約雜訊）。

---

## 3. 重要程式缺陷、修正紀錄與受影響結論清單

為確保獨立審查透明度，以下完整列出本階段所有被發現之程式缺陷（含外部獨立審查指正）及其對結論之影響：

| 編號 | 位置與發現階段 | 缺陷內容 | 處理狀態 | 對既有結論之實際影響 |
| --- | --- | --- | --- | --- |
| **D1** | `wp_step3_budget_dp.rs`（Phase 3 審查） | `upper_bound_non_o` 誤用 `queue.take(b - 1)` 與錯位 `bag_mask` | **已修復並重跑**（`821bd00`） | 89/90 列不變，1/90（`seed 330010, w=3`）上修閉合；已加 4 組開機斷言 |
| **D2** | `wp_stage2_infocut.rs`（Stage 2 審查） | （a）`bag_bits[g % len]` 取餘偏差；（b）Fresh-CV 使用 1-ply BC4 續局而非觀測一致第 2 手；（c）`MidgameState` 未存 `n/w`、關閉 root PIMC 且用固定 `8 DS / 12` 代理；（d）僅 `148/769` 執行完整三層比較 | **已記錄並降級**（`5145eea`），未對已停止之 `ObsD2` 補跑 | Stage 2 全面降級為探索性代理，不作為正式推論依據；Stage 2B 32 局正式 A/B（`+2.219` 退步）不受影響 |
| **D3** | `wp_stage3a_real_budget_audit.rs`（Stage 3A v1/v2） | v1 未截斷 `from_jstris_state` 140 顆佇列觸發 `beam.rs:2808` panic；v2 啟用 `endgame_solver` 逾時 | **已修復重跑 v3**（`e4463c7`, `8729646`） | v1/v2 廢棄；v3（Run `47962705868`）強制 `snap.queue.truncate(6)` 完跑 |
| **D4** | `wp_stage3a_real_budget_audit.rs`（Stage 3A v3 事後審查） | （a）**最關鍵**：`jstris_refill_count` 誤寫 `4/9` 補行邏輯，非正式 §2.1 `9/3`；（b）重建續局呼叫 `cont_ai.reset_bag()` 與 `BagTracker::new()` 遺失前段 7-bag 相位；（c）手動 `push_garbage_line()` 位於 `hard_drop()` 內部 `spawn_from_queue()` 之後 | **已核實並嚴格限定報告範圍**（`c345a3e`, `bfa261f`），未無條件重跑 | Stage 3A 結果**僅適用於混合 `4/9` 補行 `B=24` 續局環境**，不得外推為精確 §2.1 `9/3` 校準審計或全策略理論上限為零之證明 |
| **D5** | `wp_stage4_oracle_collect.rs` & `bc5_train.rs`（Stage 4A v1 啟動後審查） | （a）`in_hand`/`avail_mask` 與 `beam.rs::hand_piece`/`avail_mask_from_q` 語意不符；（b）`bc5_train.rs` 於 `w_rank=0` 時仍以 `val_pair_acc` 選 checkpoint；（c）`HashMap` 平手順序可能影響 161 顆見證重現 | **即時取消 v1（`47996081819`），全數修復後重跑 v2（`47996588688`）**（`2bd967b`） | Stage 4A v2 與 Stage 4B 均無此污染；`seed 430004` 161 顆已 100% 確定性重現並歸檔 |

---

## 4. 研究假設狀態矩陣（區分特定實作失敗 vs 方向性結論）

| 研究假設／方向 | 證據狀態 | 證據等級 | 嚴格界定（避免過度泛化） |
| --- | --- | :---: | --- |
| **精確 `O(1)` 7-bag non-O 早停（`U_nonO == 0`）** | **支持** | `[E]` | 數學無損且早於 `w < 0` 約 `9.9` 手（`1.53×` 加速），可用於任何 `<= 161` 搜尋管線 |
| **現行策略的差距為平穩中盤消耗，非單純殘局問題** | **支持（針對 `BC-4 + H10/B36 + #13A`）** | `[E]` | 僅證明現行政策如此；其他合法策略族可能呈現不同預算消耗曲線 |
| **官方 180° 規則下 `<= 161` 的幾何可行性** | **支持（存在性見證）** | `[E]` | 已於 `seed 430004`（`161` 顆）與 `seed 500425`（`160` 顆）取得全資訊 Oracle 可行解；**尚未證明合法 Next-5 可達** |
| **淺窄樹 `obs_d2=3`（`H8/B16, G4×M4`）實作** | **否定（特定實作）** | `[E]` | 僅證明該淺窄配置得不償失（`+2.22` 顆）；**未否定深寬非預期性樹搜尋概念** |
| **PIMC 中以 `Lower-CVaR`（`-50/-100`）拉低左尾** | **否定（PIMC 聚合層）** | `[E]` | 單調惡化均數與左尾（`+3.72` / `+7.22` 顆）；`+25` 為 `[-100, +50]` 唯一內點最佳值。**未否定直接最佳化 `P(N <= 161)` 之預算條件目標** |
| **離線 `A2_oracle_16` 軌跡單輪價值／排序蒸餾（`BC-5-o180`）** | **否定（離線 off-policy 實作）** | `[E]` | 純回歸因分佈偏移崩潰（`1/32` 完賽），強 anchor 排序對無增益（`+0.12` 顆）；**未否定 on-policy / DAgger 官方 180° 學習** |
| **Stage 3A `B=24` Top-6 單步重排** | **不支持投資（受限環境）** | `[E]` | 在混合 `4/9` 補行 `B=24` 續局下無淨收益（`+0.73` 顆）；**未證明精確 `9/3` 或更強續局下理論上限為零** |
| **於合法 Next-5 下放寬 Stage-1 剪枝／加深加寬搜尋架構** | **尚未驗證** | `[H]` | Stage 3C 的 `-9.34` 顆差距係在全資訊下測得，合法 Next-5 下可回收比例完全未知 |
| **合法 Next-5 資訊下界本身是否允許 `<= 161`** | **尚未驗證** | `[H]` | 目前尚無針對合法 Next-5 的非平凡下界或直接預算最佳化控制器可回答此問題 |

---

## 5. 尚未回答的核心問題、替代解釋與後續研究方向建議

### 5.1 尚未回答的核心問題
1. **合法 Next-5 下，搜尋架構究竟可回收多少顆？**
   - Stage 3C 測得 `F_both (H10/B36 + Stage-1 32→10 剪枝)` 為 `180.84`，而 `A2_oracle_16 (H16/B256, 無 Stage-1 剪枝)` 為 `171.50`（`-9.34` 顆）。但這是在**全資訊**下測得的混合效應（包含 `H=11..16` 的額外未來資訊與 `A2` 無 Stage-1 剪枝）。在**嚴格合法 Next-5** 條件下，單獨移除 Stage-1 `32→10` 剪枝或拉寬／加深 PIMC，究竟能省 `0` 顆、`2` 顆還是 `6+` 顆？目前完全沒有直接實驗數據。
2. **`BC-4` 模型表徵瓶頸 vs 訓練分佈瓶頸？**
   - Stage 4 證明 off-policy Oracle 軌跡會崩潰，但未能區分：（a）`SpatialValueModel` 現行特徵（固定 `374` 稀疏 + `90` 稠密，無官方 180° 旋轉達性與 `9/3` 補行專屬特徵）是否本身表達能力不足；抑或（b）僅是 off-policy 訓練分佈缺乏負樣本與合法 Next-5 狀態覆蓋。
3. **均值策略（`~185` 顆）與「真實 `<= 161` 預算條件策略」之間究竟有多大結構落差？**
   - `Lower-CVaR` 的失敗是因為 PIMC 對單一幸運世界產生幻覺，但**真正依剩餘預算 `(r, w)` 條件化的策略**（例如在 `w` 尚寬裕時容許高收益多行消、在 `w` 吃緊時切換至不同於均值的風險配置，或配合 `U_nonO == 0` 早停直接最佳化跨種子達成率）尚未被實作與量測。

### 5.2 值得注意的替代解釋
- **`A2_oracle_16` 與 `F_both` 的 `-9.34` 顆差距，可能大部分仍來自「`H=11..16` 未來資訊 × 深度」的協同效應 `[A]`**：在 `H=10` 內（僅超出 Next-5 四手），未來方塊與洞位只帶來 `-2.56` 顆，但把視界拉到 `H=16` 時，全資訊 Beam 能提前 10 手佈局多行連消，這在合法 Next-5 下可能根本無法複製。
- **官方 180° 規則下的合法 Next-5 理論最佳均數可能遠高於 `161`（例如 `~172–176`），使 `<= 161` 成為高度依賴種子尾部與多步風險管理的稀有事件 `[H]`**：即使全資訊 `A2_oracle_16` 在 512 局中的均數也高達 `172.25`（SD `3.61`），僅 `1/512` 局（`0.20%`）達成 `<= 161`。這意味著**若只靠降低均數而不改變分佈形狀或搜尋結構，合法 Next-5 幾乎不可能靠小幅均值改進觸及 `161`**。

### 5.3 供 GPT-6 Pro 第三次獨立評估參考的候選下一步方向
1. **極低成本診斷（最高資訊比）— 合法 Next-5 搜尋架構消融**：先不訓練新模型，直接在嚴格合法 Next-5 下測試（a）移除／放寬 Stage-1 `32→10` 根剪枝、（b）加大 PIMC `B` / `H`（例如 `H=12, B=64`），直接量測 `-9.34` 顆全資訊架構差距中，在合法 Next-5 下究竟能回收多少。
2. **On-Policy / DAgger 官方 180° 價值學習（若方向 1 證實搜尋瓶頸有限）**：以合法 Next-5 自身造訪的官方 180° 盤面為主體（確保覆蓋高危與凌亂盤面，避免 `M1_o180_val` 的 off-policy 崩潰），並檢查是否需擴充官方 180° / `9/3` 規則特徵。
3. **直接面向 `<= 161` 預算目標的控制器設計**：結合 Stage 1 的 `U_nonO == 0` 無損早停（`1.53×` 加速），探討在 `(r, w)` 預算約束下直接最佳化 `P(N <= 161)`（而非 PIMC Lower-CVaR 代理）的可行架構。

---

*本文件為階段性證據交接總結，未啟動任何新實驗；`main` 分支持續維持凍結於 `22c5b76`。*
