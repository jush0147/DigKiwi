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
