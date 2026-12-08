# DigKiwi 研究階段總結（Phase 5A – Phase 7B 證據交接）

> **文件用途**：本文件彙整自 GPT-6 Pro 第三份獨立研究審查報告（`digkiwi_third_independent_review_zh_TW.md`）之後，於 `research/gemini-roadmap` 分支完成的全部研究工作（commit `9f6d74f` 至 `4a8a80b`），供 GPT-6 Pro 進行第四次獨立研究評估。
> **撰寫原則**：以完整、客觀、可核查之證據交接為目的，不為既有決策辯護。文中嚴格區分：
> - **特定原型失敗** vs **整個研究方向被否定**；
> - **已證實瓶頸** vs **尚未獨立隔離的因果歸因**；
> - **模擬器物理規則認證** vs **官方 Jstris 客戶端／PRNG 相容性認證**；
> - **已驗證的殘局入口（`r <= 16`）結果** vs **尚未充分研究的上游（`r = 100 → 16`）決策**；
> - **有限樣本經驗估計（附精確 Clopper-Pearson 信賴下界）**、**可行合法政策下界**、**可靠數學上界**與 **`UNKNOWN`（有限寬度搜尋未尋獲，非不可行證明）**。
>
> **證據標記**：
> - **`[E]` 實驗直接支持**：由配對實驗、原始 CSV 與可重現執行紀錄直接支撐。
> - **`[A]` 合理但未獨立隔離的歸因**：能解釋觀察現象，但尚未經單因子實驗隔離因果。
> - **`[H]` 開放研究假說**：尚缺實證數據支持。

---

## 0. 專案凍結狀態、最終目標與基準

- **最終目標**：純 CPU、官方 Jstris 100L Cheese Race（180° 旋轉、§2.1 `9/3` 條件補行、§2.2 `JstrisRounded` 洞位核、§2.3 首袋無 `S/Z` 開局、§2.4 頂出規則）、**嚴格合法 Next-5** 資訊條件下，單局 **`<= 161` 顆完賽**（目標為實質可達 `<= 161`，非單純降低平均顆數）。
- **分支與凍結狀態**：
  - `main` 全程維持凍結於 **`22c5b76`**（零變動）。
  - Legacy 模式與預設凍結模型 [`models/spatial_bc4.txt`](../models/spatial_bc4.txt) 全程未改動。
  - 本輪研究全部提交於 `research/gemini-roadmap`（起始於 Phase 4 交接 `f5bfe6b`，目前 `HEAD = 4a8a80b`）。
- **承接自 Phase 4 的正式版基準（`FastAI_Formal`：`BC-4 + H=10, B=36, F=10, W=16, #13A cvar=+25, endgame_solver=true, bag_det_extend=true, no_hallucinated_goal=true`）**：
  - 在本輪 `430001..=430016`（`N = 16` 顆未中斷 Official 180° 種子）對照子集上：
    - `B0_cvar_p25`（`FastAI_Formal`，嚴格合法 Next-5）：均值 **`183.25`**（Min `176`, Max `192`），`dead_g` 均值 `68.4`，均耗時 `685.1 s/game`（來源：[`stage3b_ab_32g.csv`](./wp_stage3b_hyp_ab/stage3b_ab_32g.csv)）。
    - `F_both`（同 `H=10, B=36` 架構＋100% 全資訊）：均值 **`182.38`**（Min `174`, Max `196`；來源：[`stage3c_decomp_32g.csv`](./wp_stage3c_info_decomp/stage3c_decomp_32g.csv)）。
    - `A2_oracle_16`（無 Stage-0 剪枝共用根 `H=16, B=256`＋100% 全資訊）：均值 **`171.50`**（Min `165`, Max `180`），`dead_g = 80.2`，均耗時 `65.3 s/game`。

---

## 1. 階段總覽與可核查索引

| 階段 | 研究內容 | 關鍵 Commit | GH Actions Run | 程式碼 | 報告與原始數據 | 狀態／判定 |
| --- | --- | --- | --- | --- | --- | --- |
| **Phase 5A** | `161`（`430004`）與 `160`（`500425`）Oracle 見證獨立物理重播認證 | `9f6d74f` | 本地確定性重播 | [`wp_phase5a_witness_cert.rs`](../blockfish-engine/examples/wp_phase5a_witness_cert.rs) | [`wp_phase5_compat/REPORT.md`](./wp_phase5_compat/REPORT.md) §1、[`cert_430004_161pcs.csv`](./wp_phase5_compat/cert_430004_161pcs.csv)、[`witness_500425_160pcs.csv`](./wp_phase5_compat/witness_500425_160pcs.csv)、[`cert_500425_160pcs.csv`](./wp_phase5_compat/cert_500425_160pcs.csv) | **模擬器物理認證 PASS**（官方客戶端／PRNG 支援另列未認證） |
| **Phase 5B** | 6 組實預算入口多路徑非預知相容性與精確 §9.2 靜態政策合成（`64` 訓練 + `64` 測試） | `9f6d74f`, `1ca3668` | [`48014701055`](https://github.com/jush0147/DigKiwi/actions/runs/48014701055)（6/6 PASS, 3m27s） | [`wp_phase5b_path_compat.rs`](../blockfish-engine/examples/wp_phase5b_path_compat.rs) | [`wp_phase5_compat/REPORT.md`](./wp_phase5_compat/REPORT.md) §2–3、[`phase5b_compat_6pref.csv`](./wp_phase5_compat/phase5b_compat_6pref.csv) | **依 §11.2 B 停止靜態離線精確 `ObsKey` 查表政策**（`Shr/Pol <= 4.3%`，`M_test` 零泛化） |
| **Phase 5C** | 線上滑動視界真實預算可行性控制器（`max_a Pr(∃<=b_t)`）vs 輕量 3-ply `BC-4`（4 入口 × 64 測試） | `bf6906a`, `39079ef` | [`48015716774`](https://github.com/jush0147/DigKiwi/actions/runs/48015716774)（4/4 PASS, 23m14s） | [`wp_phase5c_online_budget.rs`](../blockfish-engine/examples/wp_phase5c_online_budget.rs) | [`wp_phase5_compat/REPORT.md`](./wp_phase5_compat/REPORT.md) §4、[`phase5c_online_budget_4pref.csv`](./wp_phase5_compat/phase5c_online_budget_4pref.csv) | `r<=16` 看似 `3.00×`（`39/192` vs `13/192`），但基線偏弱，立即進入 Phase 5D 公平檢驗 |
| **Phase 5D** | 嚴格公平頭對頭：`FastAI_Formal` vs `Online_Budget`（`r<=16` 3 入口 × 64 測試，含精確 CPU core-s） | `39079ef`, `1dac659`, `26d7e05` | [`48020474067`](https://github.com/jush0147/DigKiwi/actions/runs/48020474067)（6/6 PASS, 28m14s） | [`wp_phase5d_fair_head2head.rs`](../blockfish-engine/examples/wp_phase5d_fair_head2head.rs) | [`wp_phase5_compat/REPORT.md`](./wp_phase5_compat/REPORT.md) §5、[`phase5d_fair_h2h_r16.csv`](./wp_phase5_compat/phase5d_fair_h2h_r16.csv) | **依 §11.2 C 停止獨立共用 beam 二元投票**（`37/192` vs `48/192`, `6W/17L`, $p=0.0347$）；揭示上游優先度 |
| **Phase 6A** | 嚴格合法 Next-5 無 Stage-0 剪枝共用根 CRN-PIMC（`H12/B160`, `H16/B256`, `W=10`）16 局完整對局 | `1dac659`, `26d7e05`, `b6a14db` | v2: [`48026808618`](https://github.com/jush0147/DigKiwi/actions/runs/48026808618)（8/8 PASS, 13m35s；v1 取消：`48025941901`） | [`wp_phase6a_legal_scale.rs`](../blockfish-engine/examples/wp_phase6a_legal_scale.rs) | [`wp_phase6_upstream/REPORT.md`](./wp_phase6_upstream/REPORT.md) §1、[`phase6a_legal_scale_16g.csv`](./wp_phase6_upstream/phase6a_legal_scale_16g.csv) | **停止共用 beam 剪除補值 PIMC**（`+4.00 / +5.62` 退步，`2W/14L`） |
| **Phase 6B** | 正式版無剪除 `FastAI_Formal` 內部「純加寬 (`W1`) vs 純加深 (`H1`)」16 局拆解 | `b6a14db`, `3971356` | [`48029479057`](https://github.com/jush0147/DigKiwi/actions/runs/48029479057)（8/8 PASS, 24m14s） | [`wp_phase6b_formal_scale.rs`](../blockfish-engine/examples/wp_phase6b_formal_scale.rs) | [`wp_phase6_upstream/REPORT.md`](./wp_phase6_upstream/REPORT.md) §2、[`phase6b_formal_scale_16g.csv`](./wp_phase6_upstream/phase6b_formal_scale_16g.csv) | **停止單步 PIMC 加深與純加寬**（`H14: +2.75 ± 2.21, t=+2.44`；`W1: -0.62 ± 2.47` 耗時 `1.84×`） |
| **Phase 7A** | 低成本 `H=6 / H=8` 視界曲線診斷（正式版 `FastAI_Formal`，不啟用 `d2`）＋ §9.5 低 cap 重用率量測 | `eab8c34`, `67609fe` | [`48041084197`](https://github.com/jush0147/DigKiwi/actions/runs/48041084197)（8/8 PASS, 11m47s） | [`wp_phase6b_formal_scale.rs`](../blockfish-engine/examples/wp_phase6b_formal_scale.rs) | [`wp_phase6_upstream/REPORT.md`](./wp_phase6_upstream/REPORT.md) §3–4、[`phase7a_h6_h8_16g.csv`](./wp_phase6_upstream/phase7a_h6_h8_16g.csv) | 完整 U 型曲線確認 `H=8..10` 內部最優；§9.5 精確低 cap 跨局重疊僅 `1.5%` |
| **Phase 7B** | 真實預算動作價值證書、`non_top10` 審計與固定續政策三預算（$b, b+2, b+4$）排序診斷（3 入口 × 12 動作 × 32 測試） | `67609fe`, `47216d0`, `4a8a80b` | [`48043340760`](https://github.com/jush0147/DigKiwi/actions/runs/48043340760)（5/7 PASS，2 逾時）＋ [`48058378236`](https://github.com/jush0147/DigKiwi/actions/runs/48058378236)（4/4 PASS 補完） | [`wp_phase7b_action_certs.rs`](../blockfish-engine/examples/wp_phase7b_action_certs.rs) | [`wp_phase7_certs/REPORT.md`](./wp_phase7_certs/REPORT.md)、[`phase7b_action_certs.csv`](./wp_phase7_certs/phase7b_action_certs.csv) | `a_FA` 在 3 入口×3 預算下皆大幅居首；`18/18` `non_top10` 於 `<=b` 全為 `0/32` |

---

## 2. 各階段詳細報告

### 2.1 Phase 5A：獨立物理見證認證（`161` 與 `160` 顆，`9f6d74f`）

- **動機與目標**：依 GPT-6 Pro 第三份報告 §11.2 A，將先前的 `161` 顆（`seed 430004`, `A4_oracle_24`）與 `160` 顆（`seed 500425`, `A2_oracle_16`）Oracle 紀錄升級為獨立可重播的逐手物理見證證書。
- **實作**：[`wp_phase5a_witness_cert.rs`](../blockfish-engine/examples/wp_phase5a_witness_cert.rs) 於全新 `Stacker::new(Ruleset::jstris_180().into(), BSConfig::jstris_100l(Some(seed)))` 實例上，從第 1 手逐手餵入原始按鍵序列（含 `H`, `L/R`, `CW/CCW/180`, `SD`, `HD`），驗證每手鎖定方塊、Hold 狀態、消行數、垃圾消行、§2.1 `9/3` 補行、帽高、零頂出，以及終局格數守恆 $4n = g + 10c + A + \ell$。
- **認證結果（`[E]`）**：

| Seed | 產生器 | 總顆數 ($n$) | $g$ | O 鎖數 | 非 O $Z$ | 普通消行 ($c$) | Hold 次數 | 180° 輸入 | 最大高 | 終局殘格 ($A$) | 流失 ($\ell$) | 終局 Bitmap | 格數守恆核對 |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |
| `430004` | `A4_oracle_24` | **161** | 100 | 23 | 38 | 54 | 48 | 57 | 16 | 4 | **0** | `99` | $644 = 100 + 540 + 4 + 0$ |
| `500425` | `A2_oracle_16` | **160** | 100 | 22 | 38 | 53 | 50 | 52 | 15 | 10 | **0** | `ef:e` | $640 = 100 + 530 + 10 + 0$ |

- **嚴格證據邊界**：兩份證書皆為**模擬器物理規則認證（`Ruleset::jstris_180` + `BSConfig::jstris_100l`，PCG PRNG）**；**官方 Jstris 客戶端 PRNG 種子支援、鍵盤時序與線上回放相容性尚未認證**，不得直接宣稱已取得官方伺服器可接受之存在性證明。

---

### 2.2 Phase 5B：多路徑非預知相容性與精確 §9.2 靜態政策合成（Run `48014701055`）

- **動機與數學假設**：依 GPT-6 Pro §9.1–§9.4，檢驗在相同合法前綴 $(I_0, b_0)$ 下，對 `M_train = 64` 個條件未來各自產出最多 `K = 16` 條已驗證 `<= b_0` 續路（目錄 $\mathcal{P}_\omega$），能否透過精確非預知限制（相同完整合法觀測與自身動作歷史必採相同動作）合成覆蓋多世界之合法政策，以及此靜態政策能否泛化至獨立留出 `M_test = 64` 條件未來。
- **實作細節**：[`wp_phase5b_path_compat.rs`](../blockfish-engine/examples/wp_phase5b_path_compat.rs) 從認證軌跡 `430004`、`500425` 第 1 手連續重播並保留精確 `BagTracker` 相位，截取 6 組實預算入口（`r10`, `r16`, `r24`）。因不同合法觀測形成互不相交的子樹，§9.2 MIP 可由底向上動態規劃 $F(h) = \max_a \sum_o F(h, a, o)$ **精確求解**（零 scenario ID／隱藏資訊外洩）。非 O 充足但有限寬度 beam（`width = 192/256`）未找到可行路徑之世界嚴格標記為 **`UNKNOWN`**，絕不宣稱為不可行。
- **實驗結果（`[E]`，[`phase5b_compat_6pref.csv`](./wp_phase5_compat/phase5b_compat_6pref.csv)）**：

| 入口 | $n$ | $r$ | $b$ | $w$ | `Dead` | `Unk` | `Feas` (`/64`) | `K1` | `K4` | `K16` (`K16/Feas`) | `PolN` | `ShrN` (`Shr/Pol`) | `BC4_tr` | `CAT_tr` | **`BC4_te`** | **`CAT_te`** | `TeHit` (`/64`) | `sec` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: | ---: | :---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `430004_r10` | 145 | 10 | 16 | 6 | 0 | 27 | **37** (57.8%) | 24 | 25 | **25** (67.6%) | 348 | **3** (0.9%) | 14 | 25 | **12** | **12** | 64 | 40.4 |
| `430004_r16` | 136 | 16 | 25 | 9 | 0 | 42 | **22** (34.4%) | 15 | 15 | **15** (68.2%) | 342 | **8** (2.3%) | 0 | 15 | **1** | **1** | 64 | 81.3 |
| `430004_r24` | 124 | 24 | 37 | 13 | 0 | 44 | **20** (31.2%) | 6 | 8 | **9** (45.0%) | 303 | **5** (1.7%) | 0 | 9 | **1** | **1** | 64 | 157.2 |
| `500425_r10` | 148 | 10 | 13 | 3 | 0 | 56 | **8** (12.5%) | 8 | 8 | **8** (100.0%) | 92 | **4** (4.3%) | 0 | 8 | **0** | **1** | 46 | 42.3 |
| `500425_r16` | 139 | 16 | 22 | 6 | 0 | 63 | **1** (1.6%) | 1 | 1 | **1** (100.0%) | 22 | **0** (0.0%) | 1 | 2 | **0** | **0** | 64 | 65.9 |
| `500425_r24` | 124 | 24 | 37 | 13 | 0 | 64 | **0** (0.0%) | 0 | 0 | **0** | 0 | 0 | 0 | 0 | **0** | **0** | 0 | 123.5 |

- **發現與停止判定**：
  1. **`[E]` 多路徑確實減少單教師任意衝突**：在 `430004_r24` 上，將每世界目錄由 `K = 1 → 4 → 16` 使訓練集精確合法覆蓋由 `6 → 8 → 9`（`+50%`）。
  2. **`[E]` 觸發 §11.2 B 停止門檻（僅針對靜態離線精確 `ObsKey` 查表原型）**：`shared_nodes / policy_nodes` 僅 `0.9%–4.3%`；每步揭露新方塊（`~4–7` 種）× 新垃圾洞（`~9` 種）造成精確 `ObsKey` 約 `~40×` 展開，測試世界在 1–2 步後即脫離靜態查表掉回後備政策，導致獨立測試集 `CAT_te = 15/384` vs `BC4_te = 14/384`（幾乎零樣本外增益）。**判定**：停止擴大靜態離線精確 `ObsKey` 查表政策；但此結果不構成「非預知資訊障礙證明」（所有未解世界屬 `UNKNOWN`，且目錄為有限寬度子集）。

---

### 2.3 Phase 5C & 5D：線上真實預算可行性控制器與對 `FastAI_Formal` 的嚴格公平頭對頭（Runs `48015716774`, `48020474067`）

- **動機**：針對 Phase 5B 靜態查表無法泛化的问题，Phase 5C（[`wp_phase5c_online_budget.rs`](../blockfish-engine/examples/wp_phase5c_online_budget.rs)）測試在**每一步線上即時**抽樣 `M_online = 16` 個條件未來、以共用多根預算 beam（`beam_w = 160/128`）求得可行根集合 $S_w$ 並選擇 $a^* = \arg\max_a |\{w : a \in S_w\}|$（嚴格合法 Next-5）。
- **Phase 5C 初步結果與混雜審計（[`phase5c_online_budget_4pref.csv`](./wp_phase5_compat/phase5c_online_budget_4pref.csv)）**：
  - 對輕量 3-ply `legal_bc4_move` 基線，在 `r <= 16`（`N = 192`）達 `39/192 (20.3%)` vs `13/192 (6.8%)`（配對 `28W/2L`, McNemar $p = 8.68 \times 10^{-7}$）；但在 `430004_r24`（`b = 37`）退回 `1/64` vs `1/64`（單一 `width = 128` 共用 beam 無法穿透 37 步）。
  - **自我審查（依 §11.2 C）**：Phase 5C 的基線是弱化 3-ply `legal_bc4_move`，並非具備 `endgame_solver` 的正式版 `FastAI_Formal`。因此在宣稱任何目標函數增益前，立即以 Phase 5D（[`wp_phase5d_fair_head2head.rs`](../blockfish-engine/examples/wp_phase5d_fair_head2head.rs)）對正式版 `FastAI_Formal` 進行嚴格公平頭對頭，並分臂計量精確 CPU core-seconds（§11.4）。
- **Phase 5D 嚴格公平頭對頭結果（`[E]`，[`phase5d_fair_h2h_r16.csv`](./wp_phase5_compat/phase5d_fair_h2h_r16.csv)）**：

| 入口 (`N=64`) | $r$ | $b$ | $w$ | **`FastAI_Formal`** | `Online_Budget` | 兩者皆勝 | 配對 (`Onl W / FA W`) | 精確 McNemar $p$ | `FastAI` CPU (`s/mv`) | `Online` CPU (`s/mv`) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | :---: | ---: | ---: | ---: |
| `500425_r10` | 10 | 13 | 3 | **11 (17.2%)** | **11 (17.2%)** | 9 | `2W / 2L` | `1.000` | `2584.6s` (`3.90s`) | `1725.0s` (`2.59s`, `-33.3%`) |
| `430004_r10` | 10 | 16 | 6 | **22 (34.4%)** | 20 (31.2%) | 19 | `1W / 3L` | `0.625` | `3326.4s` (`3.71s`) | `2074.5s` (`2.39s`, `-37.6%`) |
| `430004_r16` | 16 | 25 | 9 | **15 (23.4%)** | 6 (9.4%) | 3 | `3W / 12L` | **`0.0352`** | `6247.8s` (`4.40s`) | `5736.6s` (`4.39s`, `-8.2%`) |
| **總計 (`N=192`)** | — | — | — | **48 (25.0%)** | **37 (19.3%)** | 31 | **`6W / 17L`** | **`0.0347`** | `12158.8s` (`4.08s`) | `9536.1s` (`3.36s`, `-21.6%`) |

- **結論與停止判定**：
  1. **`[E]` 依 §11.2 C 停止獨立共用 beam 二元可行性投票原型**：Phase 5C 的 3.0× 差距確為弱化基線混雜所致；對上正式版 `FastAI_Formal` 時，此窄寬度共用 beam 二元投票原型顯著落後（`37/192` vs `48/192`, $p = 0.0347$），特別在 `430004_r16`（`6/64` vs `15/64`）。**適用範圍**：停止此特定窄寬度共用 beam 二元投票實作，**不否定**更一般之真實預算控制家族。
  2. **`[E]` 提高上游（`r = 100 → 16`）研究優先度的關鍵實證**：現有嚴格合法 Next-5 `FastAI_Formal` 在已認證入口 `430004_r16` 與 `430004_r10` 上已分別達成 **`23.4%`** 與 **`34.4%`** 的樣本外 `<= 161` 轉化率；但從第 1 手開局，`FastAI_Formal` 平均於 `g = 66.5–68.4`（`r ≈ 32–34`）即觸發 `U_nonO == 0`，從未自然抵達 `r = 16, w >= 9`。**嚴格限定**：此結果支持提高上游優先度，但**尚未證明** `r <= 16` 殘局轉化已接近理論合法最優上限。

---

### 2.4 Phase 6A & 6B：嚴格合法 Next-5 上游搜尋架構與寬／深擴張拆解（Runs `48026808618`, `48029479057`）

- **動機**：Stage 3C 在 100% 全資訊下測得 `F_both (H10/B36, 180.84) → A2_oracle_16 (H16/B256, 171.50)` 有 `-9.34` 顆差距。Phase 6A 與 6B 在同 16 顆完整未中斷 Official 180° 種子（`430001..=430016`，嚴格合法 Next-5，同 `BC-4`）上直接測試該架構差距有多少可在嚴格合法條件下回收。
- **Phase 6A 缺陷與修正紀錄（獨立程式碼審查檢出）**：
  - **Defect P6A-1（已修正，v1 Run [`48025941901`](https://github.com/jush0147/DigKiwi/actions/runs/48025941901) 已於 4m26s 取消）**：初版 `wp_phase6a_legal_scale.rs` 誤將 `cvar=+25` 實作為「取成本最低的 75% 世界平均」（風險尋求方向），與 [`beam.rs:1510-1526`](../blockfish-engine/src/ai/beam.rs#L1510-L1526) 正式定義「`75% × 全世界均值 + 25% × 最差四分位（高成本端）均值`」方向相反。
  - **Defect P6A-2（已修正）**：初版 `step_seed` 混入隱藏遊戲 `seed`。於 commit `26d7e05` 改為 [`legal_obs_crn_seed`](../blockfish-engine/examples/wp_phase6a_legal_scale.rs#L392-L416)，完全由可觀測合法狀態雜湊生成，並以 v2 Run `48026808618` 重跑全部 8 shards。
- **Phase 6A v2 與 Phase 6B 完整配對結果（`[E]`，[`phase6a_legal_scale_16g.csv`](./wp_phase6_upstream/phase6a_legal_scale_16g.csv)、[`phase6b_formal_scale_16g.csv`](./wp_phase6_upstream/phase6b_formal_scale_16g.csv)）**：

| 組別（`N=16`, `430001..=430016`, 嚴格合法 Next-5） | 架構 | 完賽 | 均值 | Min / Max | `dead_g` | 均耗時 | $\Delta$ vs `B0`（95% CI, $t$） | 配對 (`W/L/T`) |
| --- | --- | ---: | ---: | :---: | ---: | ---: | :---: | :---: |
| `B0_cvar_p25`（基線） | 正式版獨立根 `H10/B36/F10/W16` | 16/16 | 183.25 | 176 / 192 | 68.4 | `685.1s` (`1.00×`) | — | — |
| `S1_H12_B160_W10`（6A v2） | 共用根剪除補值 `H12/B160/W10` | 16/16 | 187.25 | 173 / 196 | 63.4 | `397.2s` (`0.58×`) | **`+4.00 ± 3.45`** | `4W / 10L / 2T` |
| `S2_H16_B256_W10`（6A v2） | 共用根剪除補值 `H16/B256/W10` | 16/16 | 188.88 | 181 / 200 | 63.6 | `711.7s` (`1.04×`) | **`+5.62 ± 3.18`** | `2W / 14L / 0T` |
| `W1_H10_B72_F14`（6B） | 正式版純加寬 `2×B, 1.4×F, 2×Stage0` | 16/16 | **182.62** | 177 / 187 | **69.2** | `1260.4s` (`1.84×`) | `-0.62 ± 2.47` ($t = -0.50$) | `6W / 8L / 2T` |
| `H1_H14_B36_F10`（6B） | 正式版純加深 `H10 → H14, B36` | 16/16 | 186.00 | 176 / 197 | 64.6 | `925.2s` (`1.35×`) | **`+2.75 ± 2.21`** ($t = +2.44$) | `5W / 10L / 1T` |

- **結論與停止判定**：
  1. **`[E]` 停止共用根剪除補值 PIMC（6A）**：對齊 `A2_oracle_16` 的 `H16/B256` 反而退步 `+5.62` 顆（`2W/14L`）。
  2. **`[E]` 停止單步全知 PIMC 超過 `H=10` 之加深（6B `H1`）**：排除共用 beam 剪除後，於正式版內部純加深 `H=10 → 14` 仍顯著退步 **`+2.75 ± 2.21`**（$t = +2.44$）。**`[A]` 機制歸因**：單世界全知展開 8 步未見未來引發 PIMC Strategy Fusion（過度偏好依賴已知未來的脆弱續路）；此歸因與現象高度吻合，但因尚未與「真正觀測一致的深樹」直接配對對照，因果歸因仍標記為 `[A]`。
  3. **`[E]` 停止 `H=10` 單步 PIMC 純加寬（6B `W1`）**：`1.84×` CPU 僅得統計上不顯著的 `-0.62 ± 2.47`（$t = -0.50$，`6W/8L/2T`），證實現有 `BC-4 + H=10` 單步 PIMC 在寬度上已近飽和。

---

### 2.5 Phase 7A & §9.5 幾何介面重用率審計（Run `48041084197` ＋ 本地量測）

- **Phase 7A：完整 `H ∈ {6, 8, 10, 14}` U 型視界曲線（`[E]`，[`phase7a_h6_h8_16g.csv`](./wp_phase6_upstream/phase7a_h6_h8_16g.csv)，不啟用 `root_pimc_d2_top_k`）**：

| 視界（正式版 `FastAI_Formal`, `B=36, F=10, W=16`, `N=16`） | 未見步數 | 均值 | Min / Max | `dead_g` | 均耗時 | $\Delta$ vs `H=10`（95% CI, $t$） | 配對 (`W/L/T`) |
| --- | ---: | ---: | :---: | ---: | ---: | :---: | :---: |
| `H0_H6_B36_F10` (`H=6`) | 0 | 189.56 | 183 / 209 | 62.9 | `346.8s` (`0.51×`) | **`+6.31 ± 2.79`** ($t = +4.43$) | `0W / 14L / 2T` |
| `H0_H8_B36_F10` (`H=8`) | 2 | 183.88 | 175 / 194 | 66.6 | `543.6s` (`0.79×`) | `+0.62 ± 2.38` ($t = +0.51$) | `8W / 8L / 0T` |
| `B0_cvar_p25` (`H=10`, baseline) | 4 | **183.25** | 176 / 192 | **68.4** | `685.1s` (`1.00×`) | — | — |
| `H1_H14_B36_F10` (`H=14`) | 8 | 186.00 | 176 / 197 | 64.6 | `925.2s` (`1.35×`) | **`+2.75 ± 2.21`** ($t = +2.44$) | `5W / 10L / 1T` |

  - **`[E]` 結論**：`H=8..10` 為單步 PIMC + `BC-4` 之明確 U 型內部最優（`H=8` 與 `H=10` 統計持平且省 `21%` CPU，對 §11.4 單位時間種子通量具參考價值）。

- **§9.5 精確低 Cap 幾何介面重用率量測（`[E]`，本地確定性量測於兩份認證見證 CSV）**：
  - `cap <= 3` 返回率：`430004` 為 `70.8%`（`114/161`）、`500425` 為 `75.0%`（`120/160`）；`cap <= 4` 為 `87.0%` 與 `93.1%`（最大離域 `6–8` 手）。
  - **但即使完全剝除 Hold、Next-5、bag 與垃圾洞，僅保留 `cap <= 2` bitmap 並摺疊左右鏡像對稱**：`430004` 唯一率 `72/75`（`96.0%`）、`500425` 唯一率 `60/61`（`98.4%`），**跨局重疊僅 `2 / 130`（`1.5%`）**（幾乎僅空 cap 與單格 cap）。
  - **判定（依 §9.5）**：靜態精確低 cap 介面片段庫未通過狀態壓縮門檻，不展開此類片段庫開發。（注：§9.5 另提及的「跨世界共用物理轉移快取」與「成功集合支配關係」尚未量測，並未被此處否定。）

---

### 2.6 Phase 7B：真實預算動作價值證書、`non_top10` 審計與三預算排序（Runs `48043340760`, `48058378236`）

- **動機**：依 GPT-6 Pro §10.1、§10.3 與 §11.2 C，在 3 組認證實預算入口（`430004_r10`, `500425_r10`, `430004_r16`）檢驗：(a) 現行最終匯出前 10 名之外（`non_top10`）是否遺漏更優合法動作；(b) 每個認證動作的可執行合法成功區間 $[\hat{p}_a, U^{\text{non-O}}_a]$ 與精確 Clopper-Pearson 95% 雙尾下界（`CP95L`）；(c) 固定合法續政策下，最優動作是否隨預算（$b$, $b+2$, $b+4$）反轉。
- **實作與執行說明**：
  - [`wp_phase7b_action_certs.rs`](../blockfish-engine/examples/wp_phase7b_action_certs.rs) 修正了初版 `last_top_candidates()` 座標比對欄位（改對齊 [`beam.rs:2045`](../blockfish-engine/src/ai/beam.rs#L2045) 之 `norm_i, norm_j`）。
  - Run `48043340760` 中 `430004_r16` 的 `s4/s5`（每 shard 4 動作）於 90 分鐘逾時；拆分為 4×2 shards 後於 Run `48058378236` 全部 PASS，收齊 `36/36` 動作（共 `1,152` 局獨立 `FastAI_Formal`）。
- **嚴格範圍限定（三項界線）**：
  1. `last_top_candidates()` 僅匯出排序後的最終前 10 名（`beam.rs:2041`），不等同實際 PIMC 前置門檻；`non_top10` 僅表示「不在最終匯出 Top-10」，不代表確定未被 PIMC 評估。
  2. `cert_b / 32` 為有限樣本經驗估計，與精確統計信賴下界（`CP95L`）及嚴格數學下界分開標示。
  3. 三種預算（$b, b+2, b+4$）之排序嚴格限定為**固定合法續政策 `FastAI_Formal`** 下之結果，非全體合法政策最優值 $V_a^*(I, b)$。
- **完整結果摘要（`[E]`，[`phase7b_action_certs.csv`](./wp_phase7_certs/phase7b_action_certs.csv)、[`wp_phase7_certs/REPORT.md`](./wp_phase7_certs/REPORT.md)）**：

| 入口 (`r, b, w`, 總合法根數) | **`a_FA` (`<= b`, `CP95L`)** | **`a_FA` (`b+2` / `b+4`)** | 其餘 5 個 `top10` (`<= b` / `b+2`) | 6 個 `non_top10` (`<= b` / `b+2`) | 配對 vs 次佳 (`p_mc`) | 全動作 $U^{\text{non-O}}_b$ |
| --- | :---: | :---: | :---: | :---: | :---: | ---: |
| `430004_r10` (`10, 16, 6`) | **13/32 (40.6%, 23.7%)** | **31 / 32** | `0–2/32` (`0–14`) | **`0/32`** (`0–4`) | `1W / 12L` (`0.003`) | `1.000` |
| `500425_r10` (`10, 13, 3`, `68`) | **2/32 (6.2%, 0.8%)** | **27 / 31** | **`0/32`** (`0`) | **`0/32`** (`0`) | `0W / 2L` (`0.500`) | `1.000` |
| `430004_r16` (`16, 25, 9`, `51`) | **6/32 (18.8%, 7.2%)** | **20 / 30** | **`0/32`** (`0–3`) | **`0/32`** (`0`) | `0W / 6L` (`0.031`) | `1.000` |

- **結論與停止判定**：
  1. **`[E]` 停止在 `r <= 16` 擴大 `non_top10` 候選保留（§11.2 C）**：三組入口共 18 個經 Stage-1 篩出的最佳 `non_top10` 動作於 `<= b` 全部為 **`0/32`**（`0/576` 局）。
  2. **`[E]` 降低固定續政策下於 `r <= 16` 做預算根重排之優先度（§10.3）**：三組入口於 $b$, $b+2$, $b+4$ 下皆由 `a_FA` 壓倒性居首，無預算誘導之動作反轉。
  3. **`[E]` 非 O 上界在 `w >= 3` 時不具根動作辨別力（§10.2）**：36 個動作之 $U^{\text{non-O}}_b$ 全為 `1.000`，確認其定位為低 `w` 早停零界而非高 `w` 根剪枝器。

---

## 3. 程式缺陷、審查修正與證據有效範圍總表

| 編號 | 發現來源 | 缺陷內容 | 處置與修正 Commit | 受影響結論與範圍 |
| --- | --- | --- | --- | --- |
| **D6** | Phase 5D 自我審查 | Phase 5C 基線為弱化 3-ply `legal_bc4_move`，誇大 `Online_Budget` 相對優勢 | 以 Phase 5D（`39079ef`, `1dac659`）對正式版 `FastAI_Formal` 公平重測 | Phase 5C `3.00×` 不可視為超越正式版；Phase 5D 確認該原型顯著落後正式版 |
| **D7** | 獨立程式碼審查 | Phase 6A v1（Run `48025941901`）`cvar=+25` 寫成最低成本 75% 均值（與 `beam.rs` 方向相反），且 RNG 混入隱藏遊戲 `seed` | 立即取消 v1；commit `26d7e05` 改對齊 `beam.rs:1510-1526` 與 `legal_obs_crn_seed`，重跑 v2（Run `48026808618`） | v1 完全作廢；所有 Phase 6A 結論皆來自修正後 v2 |
| **D8** | 獨立程式碼審查與本地檢查 | (a) `wp_phase7b_action_certs.rs` 初版比對 `tf.0/1` 而非 `beam.rs:2045` 的 `norm_i/j`；(b) `last_top_candidates()` 僅匯出最終 Top-10，非前置 PIMC 門檻 | (a) 推上雲前已於 `67609fe` 修正；(b) 報告嚴格改標為 `non_top10` 並限定結論範圍 | Phase 7B 原始數據無欄位錯誤；結論限定於最終匯出 Top-10 之外 |
| **D9** | GH Actions 90m 逾時 | Run `48043340760` 中 `430004_r16` `s4/s5`（每 shard 4 動作）於 1h30m 逾時 | 拆分為 4×2 shards 於 Run `48058378236` 補齊 | `36/36` 動作全數完整收齊，無缺漏 |

---

## 4. 停止判定與精確保留範圍（區分特定原型失敗 vs 方向否定）

| 研究項目 | 本輪決策 | 精確有效範圍（已否定的特定實作） | 尚未被否定的更一般數學方向 |
| --- | --- | --- | --- |
| 靜態離線精確 `ObsKey` 查表政策（5B） | **停止**（§11.2 B） | 精確全觀測 key 離線查表（`Shr/Pol <= 4.3%`，測試無泛化） | 抽象觀測／在線非預知搜尋／多解相容作為診斷與標籤工具 |
| 精確低 cap 靜態片段介面庫（§9.5） | **停止**（§9.5） | 以精確 `cap <= 2..4` bitmap 當跨局查表 key（跨局重疊 `1.5%`） | 跨世界共用物理轉移快取（depth `1..6`）、成功集合支配剪枝 |
| 獨立窄共用 beam 二元可行性投票（5C/5D） | **停止**（§11.2 C） | `M_online=16, beam_w=160` 共用 beam 二元投票（`37/192` vs `48/192`） | 具足夠寬度或連續餘裕／平滑門檻估計之真實預算控制 |
| 共用根剪除補值 PIMC（6A） | **停止** | 單一共用 beam 跨世界剪除並以 `worst+50` 補值（`+4.00/+5.62`） | 無剪除獨立根評估或非全知樹搜尋 |
| 單步全知 PIMC 加深 `H > 10` 或純加寬 `H=10`（6B/7A） | **停止** | 固定 `BC-4` 下 `H=14`（`+2.75`）與 `2×B/1.4×F`（`-0.62`, `1.84×` CPU） | 改變價值函數、或改變搜尋結構以消除 Strategy Fusion |
| 固定 `FastAI_Formal` 續政策於 `r<=16` 擴大 `non_top10` / 預算根重排（7B） | **降優先／停止該閘門擴張** | 固定 `FastAI_Formal` 續政策在 3 組 `r<=16` 入口的單步根重排 | **上游（`r = 100 → 16`）** 決策錯誤、候選篩選與預算敏感度（完全未測） |

---

## 5. 尚未回答的核心問題與開放研究方向（不預設限定少數路線）

經 Phase 5A–7B 系統性排除多個局部與擴張原型後，目前最核心的未解事實非常明確：
- 在已認證的 `r <= 16` 入口，`FastAI_Formal` 已能轉化 `17%–41%` 獨立條件未來為 `<= 161` 完賽，且在固定續政策下未見 `non_top10` 漏掉更優根動作；
- 但在**完整 100L 上游（`r = 100 → 16`）**，`FastAI_Formal`（`BC-4 + H=8..10, B=36`）均數停滯於 `~183–185` 顆，與 `A2_oracle_16`（`171.50`）仍有 `~12` 顆落差、與 `161` 目標仍有 `~22` 顆落差，且單純擴張單步 PIMC 寬度與深度已證實無效。

以下列出仍具研究價值且**彼此正交的開放方向**（供第四次獨立審查評估優先序，不預設僅存其中一二）：

1. **上游（`r = 100 → 16`）決策差距定位與動作證書審計**：
   - Phase 7B 僅審計了 3 個 `r <= 16` 殘局入口；**上游（如 `r = 90, 75, 60, 45, 30`）** 是否存在現行 `FastAI_Formal` 排序錯誤、`fine_roots` 漏掉高價值動作，或長程 `w` 預算敏感度（§10.3），目前完全沒有實證數據。
2. **真正觀測一致的非前瞻多步規劃（True Observation-Consistent Belief Search）**：
   - Phase 6B 顯示單步全知 PIMC 在 `H > 10` 退化 `+2.75` 顆，但既有 `root_pimc_d2_top_k` 強制所有世界共享第 2 手，並非合法觀測一致規劃。若嚴格依第 1 手後新揭露的可觀測事件（Next-5 新尾塊與新洞）分群再選第 2 手（或以資訊鬆弛對偶估計小域非預知損失），才能真正隔離 Strategy Fusion 在上游造成的損失量。
3. **小域真資訊損失證書與更強幾何必要上界（§9.4 結果 C 與 §10.2）**：
   - 在 `w >= 3` 時，7-bag 非 O 上界均回傳 `1.000`。能否結合格數守恆、洞位阻塞深度與必須非 O 種類，構造在實預算入口仍具收緊力的可靠上界，或於受控小域建立非預知資訊損失證書，仍待研究。
4. **On-Policy Official 180° 價值表徵診斷（§11.2 D）**：
   - 現有 `BC-4` 訓練於 Legacy（無 180°、`4/9` 補行），而 Stage 4 僅失敗於 off-policy 全知 Oracle 蒸餾；尚未在嚴格對照（固定特徵、資料量、選模）下檢驗 Official 180° on-policy 合法軌跡能否系統性改善上游 `H=8..10` 葉節點評價。
5. **跨世界共用物理轉移快取與純 CPU 吞吐最佳化（§9.5 & §11.4）**：
   - 依 $\mathbb{E}[T_{\text{first success}}] = \mathbb{E}[T]/p_\pi$，在 `H=8..10` 的前 6 步（方塊完全已知）量測跨 `W=16` 世界的共用物理轉移快取命中率，並結合 `U_nonO == 0` 無損早停（`~1.5×` 鎖數節省），尚未量測端到端 CPU core-seconds 吞吐上限。
6. **官方 Jstris 客戶端／PRNG 相容性核對（§11.2 A 未完成項）**：
   - 若研究目標最終需對齊官方 Jstris 100L 紀錄，需另行核對官方 Jstris PRNG 與本模擬器 PCG 的分布／種子相容性，明確區分模擬器認證與官方環境認證。

---

## 6. 重要檔案與模型固定路徑清單

- **凍結基準模型（未動）**：[`models/spatial_bc4.txt`](../models/spatial_bc4.txt)
- **Phase 5 認證與相容性**：
  - 程式碼：[`wp_phase5a_witness_cert.rs`](../blockfish-engine/examples/wp_phase5a_witness_cert.rs)、[`wp_phase5b_path_compat.rs`](../blockfish-engine/examples/wp_phase5b_path_compat.rs)、[`wp_phase5c_online_budget.rs`](../blockfish-engine/examples/wp_phase5c_online_budget.rs)、[`wp_phase5d_fair_head2head.rs`](../blockfish-engine/examples/wp_phase5d_fair_head2head.rs)
  - 報告與數據：[`wp_phase5_compat/REPORT.md`](./wp_phase5_compat/REPORT.md)、[`cert_430004_161pcs.csv`](./wp_phase5_compat/cert_430004_161pcs.csv)、[`witness_500425_160pcs.csv`](./wp_phase5_compat/witness_500425_160pcs.csv)、[`cert_500425_160pcs.csv`](./wp_phase5_compat/cert_500425_160pcs.csv)、[`phase5b_compat_6pref.csv`](./wp_phase5_compat/phase5b_compat_6pref.csv)、[`phase5c_online_budget_4pref.csv`](./wp_phase5_compat/phase5c_online_budget_4pref.csv)、[`phase5d_fair_h2h_r16.csv`](./wp_phase5_compat/phase5d_fair_h2h_r16.csv)
- **Phase 6 & 7A 上游搜尋擴張與視界曲線**：
  - 程式碼：[`wp_phase6a_legal_scale.rs`](../blockfish-engine/examples/wp_phase6a_legal_scale.rs)、[`wp_phase6b_formal_scale.rs`](../blockfish-engine/examples/wp_phase6b_formal_scale.rs)
  - 報告與數據：[`wp_phase6_upstream/REPORT.md`](./wp_phase6_upstream/REPORT.md)、[`phase6a_legal_scale_16g.csv`](./wp_phase6_upstream/phase6a_legal_scale_16g.csv)、[`phase6b_formal_scale_16g.csv`](./wp_phase6_upstream/phase6b_formal_scale_16g.csv)、[`phase7a_h6_h8_16g.csv`](./wp_phase6_upstream/phase7a_h6_h8_16g.csv)
- **Phase 7B 動作價值證書與三預算診斷**：
  - 程式碼：[`wp_phase7b_action_certs.rs`](../blockfish-engine/examples/wp_phase7b_action_certs.rs)
  - 報告與數據：[`wp_phase7_certs/REPORT.md`](./wp_phase7_certs/REPORT.md)、[`phase7b_action_certs.csv`](./wp_phase7_certs/phase7b_action_certs.csv)
- **先前階段交接文件（完整保留未覆蓋）**：[`PHASE4_SUMMARY_FOR_GPT6PRO.md`](./PHASE4_SUMMARY_FOR_GPT6PRO.md)、[`PHASE_SUMMARY.md`](./PHASE_SUMMARY.md)
