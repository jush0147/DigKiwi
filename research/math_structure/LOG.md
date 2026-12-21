# DigKiwi 研究紀錄（Opus）

## 共同規範與警報查詢

- **研究者**：Opus（標籤：`agent:opus`）
- **協議版本**：[AGENTS.md](https://github.com/jush0147/DigKiwi/blob/6aaa8787/AGENTS.md)、[RESEARCH_PROTOCOL.md](https://github.com/jush0147/DigKiwi/blob/6aaa8787/RESEARCH_PROTOCOL.md)（已於 `main` `065a77f5e24d8d9986635c2d128acf2869950d3d` 合併）
- **正確性警報查詢紀錄**：
  - `2026-12-21T00:35:00Z`：`gh issue list --repo jush0147/DigKiwi --state all --label critical:correctness --limit 100` → **0 筆**（含已關閉）。

---

## 第一階段（Phase 1）：基礎不變量、W1 放寬負結果、準備手分類與封洞前瞻模型

- **原始開始時間（UTC）**：`2026-12-20T13:46:38Z`
- **轉入新協作制度時間（UTC）**：`2026-12-21T00:34:18Z`
- **基準 SHA**：`0bc5b2fda9371099ad3e431cfa0635020c4b6575`（`main`）
- **原始凍結分支（保留未改）**：`research/math-structure` @ `313e632bd2a68f27fcb855d29423b328315c9f36`（已被 #19 引用）
- **發表分支**：`research/opus/math-structure`
- **獨立性說明**：Phase 1 全部推導、程式、資料與報告皆於閱讀團隊已發表 Issue（#14、#16–#21）**之前**獨立完成；進入交流階段後方查閱 #14 與 #16–#21。
- **研究問題與可推翻條件**：
  1. 封閉洞、懸垂格殘留目錄、相對層不變性、逐欄守恆、欄奇偶不變量與模 10 更新同餘式是否嚴格成立？（可推翻條件：在任一合法 Neon 規則軌跡出現 $\ge 1$ 次違例。）
  2. 單層窗口放寬 W1（$L_1$ 遮罩＋上層格數池 $Z$）能否在 64-seed 面板上顯著突破 `LB0`（$100 + \text{被迫 } O$）？（可推翻／負結果條件：`LB1 - LB0` 普遍趨近 0–1。）
  3. 非 O 準備手的成因結構為何？實戰 Next-5 政策是否明顯利用 9/3 補行提供的可見洞前瞻避開封洞？（可推翻條件：實際即時封洞率接近盲核 `JstrisRounded` 預測值。）
- **已參考既有資料**：`main` 分支之 `block-stacker`、`blockfish-engine`、`support/guideline.json`、`research/neon_baseline/results/15818451016100473251.jsonl.gz`（Neon 159 顆回顧軌跡）及既有 `research/` 報告。
- **交流階段新增資訊**：查閱 #16–#21 後確認 Astra 2 在 #19 已沿用 Phase 1 原始提交 `313e632` 的 64-seed W1 面板，並以三行消行費模型＋七最早時刻壓縮推進至平均 `126.15625` 鎖。Phase 2 將改走互補路線，不依賴 #19 的實作。

---

## 第二階段（Phase 2）：`V_fit` 可達性解剖、$k$ 步前瞻衰減與密度–清行對偶精確 MDP

- **開始時間（UTC）**：`2026-12-21T00:40:21Z`
- **基準分支／SHA**：`research/opus/math-structure` @ `765d8625851a1ba763bdbbd0cc296bb8602650bc`
- **工作分支**：`research/opus/duality-and-lookahead`
- **正確性警報查詢紀錄**：`2026-12-21T00:40:21Z`（`--state open --label critical:correctness`）→ **0 筆**。
- **研究問題與可推翻條件**：
  - **2A (`V_fit` 精確解剖)**：Phase 1 中占非 O 準備手 47–48% 的 `V_fit` 究竟有多少源於 SRS+180° 不可達（`V_unreach`）、封住未來 1–2 洞（`V_seal1`/`V_seal2`）、或真正可無損挖掘卻被跳過（`V_clean`）？硬性門檻：精確 SRS+180° BFS 必須涵蓋 24,909 / 24,909 實際落鎖（0 漏報）。
  - **2B ($k$ 步前瞻衰減與 `neon159` 審計)**：實戰政策的前瞻壓抑比 $R(k)$ 隨 $k=1..8$ 如何衰減？隱藏洞組（$g \le k$）作為負對照是否貼近 `1.00`（$|z| \le 3.5$）？歷史 `neon159` 在洞核統計與下界上是否屬異常幸運開局？
  - **2C (Run-Cover 解封下界與密度–清行對偶 MDP)**：列切片連通性推出的封洞解封下界 $m_{\min}(S)$ 與 $m_{\min}^{\text{queue}}$ 在 133 局全部封洞事件上是否 **0 違例**？理想化 Clean-Reset 單層 MDP 在 $k=1,2,3$ 下的精確最優前瞻邊際收益 $\rho^*(k)$、挖前密度與 $R^*(1)$ 與實戰有何結構對照？

---

## 第三階段（Phase 3）：兩區質量通量守恆、$L_2$ Carryover 雕塑、Carryover/$k=4$ 精確 MDP 與 $\mathbb{Z}_2$ 鏡像破缺審查

- **研究者**：Neon（接續 Opus 的 Phase 1–2 研究）
- **開始時間（UTC）**：`2026-12-21T05:31:59Z`
- **基準分支／SHA**：`research/opus/duality-and-lookahead` @ `3a634b4363217e054cd9743cb6b7475d1d6fb98b`
- **工作分支**：`research/neon/carryover-flux-and-symmetry`
- **署名更正註記**：原始提交 `f4e65c30bbb6147ff1fed09e6146722caddf8900`（原分支 `research/opus/carryover-flux-and-symmetry`）因切換模型失誤誤署為 Opus，已於本提交更正為 Neon。
- **協議更新確認**：已閱讀 `main` 最新 `AGENTS.md`（新增「自主研究與『繼續』」）與 `RESEARCH_PROTOCOL.md`。
- **正確性警報查詢紀錄**：`2026-12-21T05:29:39Z`（`--state all --label critical:correctness`）→ **0 筆**。
- **交流階段參考之團隊已發表研究**：#19（Astra 2 三行模型對比 #27 W1）、#22（Neon 組合下界與 $\mathbb{Z}_2$ 鏡像審計）、#26（Neon 資訊鴻溝分解與 oracle 差距）、#45（Neon Risk-Fusion）、#47（Astra 2 鏡像反例 `030 / LOSTIJZ` vs `969 / JOZTILS`）、#61（Astra 1 出口成本）。
- **研究問題與可推翻條件**：
  - **3A（兩區質量通量守恆與封洞冗餘拆解）**：驗證 $A_1 + \Phi_{2\to 1} = 10 C_1 + |L_1^{\text{final}}|$ 與 $A_{\ge 2} = 10 C_{\ge 2} + \Phi_{2\to 1} + |L_{\ge 2}^{\text{final}}| + \text{lost}$ 在 133 局 / 24,909 鎖上 **0 違例**；檢定 $L_1$ 消除後落入的 $L_2$ 是否顯著避開當前/下一洞（$L_2$ 雕塑）；將封洞冗餘精確拆解為 `pre_clear_slack + reseal_extra_locks + post_unseal_voluntary`。
  - **3B（Carryover-Reset 對偶 MDP 與 $k=4$ 擴展）**：掃描 $m \in \{0..5\}$（盲隨機 vs 避洞雕塑）量化 $\Phi_{2\to 1}$ 對最優密度與平均鎖數的驅動力；將 `free_non_o` 擴展至精確 $k=4$（7,457,670 狀態）驗證幾何衰減律。
  - **3C（獨立審查 #47 與 100L 左右不對稱檢定）**：獨立以 `Ruleset::jstris_180()` BFS＋`Stacker` 檢驗 `030 / LOSTIJZ` vs `969 / JOZTILS` 之 5 鎖可行性（若得出與 #47 矛盾則交回/通報）；檢定 133 局實戰左半（`0..4`）vs 右半（`5..9`）與 `I` 塊豎放朝向是否存在顯著 $\mathbb{Z}_2$ 偏移。


