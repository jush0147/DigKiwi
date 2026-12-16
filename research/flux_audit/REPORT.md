# DigKiwi Flux 159 顆研究成果：獨立對抗性技術審查報告

- **審查對象**：`jush0147/DigKiwi` 分支 `research/kiwi-next5-flux`
- **方案凍結 commit**：`cc6652dbc51ea374374bb30bbc9d1627b48ea4e4`
- **研究成果 commit**：`3b9fbb1251c4a3a8cfcf54ed2cd2c7c3447bd2bb`
- **待測種子（Seed）**：`15818451016100473251`
- **宣稱成果**：純 CPU、嚴格 Next-5（Current + Hold + Next-5），以 159 顆完成 100L Cheese Race。
- **獨立審查環境**：Linux x86-64（Intel Xeon 2.30 GHz，4 vCPU）、`rustc 1.100.0 (0ef1bc386 2026-11-09)`、Python 3.12。
- **審查分支**：`research/flux-independent-audit`（所有獨立驗證腳本與原始輸出均保存於 `research/flux_audit/`，未改動任何原始策略、權重、證據、`main` 或 `research/kiwi-next5-flux`）。

---

## 一、最終判定摘要

| 審查維度 | 判定 | 核心依據 |
|---|---|---|
| **模擬器內 159 顆存在性成果** | **確認成立（Confirmed）** | 從凍結 commit `cc6652db` 乾淨建置可零差異重現；獨立 Jstris 物理重播 159/159 手完全合法；逐手無狀態／逆序測試證明嚴格 Next-5 且無未來資訊洩漏；權重可由合成資料重訓重現。 |
| **單次事前登錄之抽樣分母（1 / 33,554,432）** | **內部一致，但外部缺乏時間戳背書（Internally Consistent, Externally Unattested）** | `study.zip` 全 33,554,496 個 seed 的 SHAKE256 串流、唯一性、批次統計與抽查分片 100% 吻合；但 commit 無加密簽章且 `draw.json` 亂數源於本機 `secrets`，無法從公開儲存庫單獨排除「本機重抽 key」的理論可能。 |
| **與現行官方 Jstris 100L Cheese Race 相容性** | **物理與規則高度相容，但不構成官方 Jstris 紀錄（Physics-Compatible, Not an Official Jstris Record）** | 159 手操作在獨立 Jstris `GameCore` 物理（含 SRS、180° 踢牆、生成、消行、補行）下 100% 合法，實測首袋 `TSLJIZO` 亦合乎官方首袋規則；但 PRNG 不同（`Pcg64Mcg` vs `Alea`）、未模擬重力／鎖定延遲、抽樣使用 `uniform` 而非 `reject`，且屬離線大規模抽樣之 AI 模擬。 |

---

## 二、已獨立驗證的事實

以下所有事實均由本審查獨立撰寫之程式或於獨立工作樹（`cc6652db`）重新執行所得，**不以原研究者的 `research/flux/verify.py` 作為唯一證據**：

### 1. 從凍結版本 `cc6652db` 獨立建置並完整重現 159 顆
- 自 `cc6652db` 建立獨立 git worktree，以 `rustc 1.100.0`（未指定 `RUSTFLAGS="-C target-cpu=native"`）乾淨編譯 `digkiwi-hunt` 與 `flux_screen`（`--locked --release -p blockfish --features flux`）。
- 執行 `digkiwi-hunt 15818451016100473251 uniform 161 on margin`，得到：
  ```json
  {"cleared":100,"cpu_us":1649045,"pieces":159,"status":"finish"}
  ```
- 與 `research/flux/evidence/15818451016100473251.jsonl.gz` 逐行比對（161 行），**除 `cpu_us` 與 `profile` 耗時外，所有 159 手的盤面、預覽、候選評分、節點數（總計 28,448,548 節點）、選點與按鍵路徑皆為 0 差異**。
- 確認 `cc6652db..3b9fbb1` 之間對 `blockfish-engine/`、`block-stacker/`、`models/`、`support/` 皆無任何程式碼或權重改動；且 159 手全數經由 `flux` 階段（無退回 BC-4），每一手皆選用 Flux 排名第 0（首選）之合法路徑。
- 以凍結版 `digkiwi-hunt` 執行 `audit` 模式驗證 `15818451016100473251.jsonl.gz`，同樣通過並回報 `{"cleared":100,"pieces":159,"status":"finish"}`（見 `results/frozen_audit_mode.jsonl`）。

### 2. 以獨立 Jstris 物理引擎逐手重播 159 手
- 獨立腳本 `research/flux_audit/verify_independent.py` 直接引用 `jstris-replay-reconstructor`（Jstris JavaScript `GameCore` 之獨立移植）的 `PIECE_DEFS`、`JLSTZ_KICKS`、`I_KICKS`、`O_KICKS` 與生成／鎖定／消行／補行邏輯，從零重播 `15818451016100473251.jsonl.gz`（見 `results/independent_verify.json`）：
  - **159/159 手盤面、Hold、佇列、落點座標與 100 行垃圾清除完全吻合**。
  - 全局使用 Hold **73 次**，每手至多一次 Hold；最高堆高僅 **14 行**，從未觸及 `deadline`（row 20）或頂出。
  - 全局使用 180° 旋轉 **64 次**，其中 **4 次**觸發 180° 踢牆（`S` 由 0→2 觸發 `(0, +1)` 三次、`Z` 由 3→1 觸發 `(-1, 0)` 一次），皆與 Jstris 官方 180° 踢牆表完全一致。
  - 全局共觸發 **23 次**非零踢牆（詳見 `results/independent_verify.json`），全部符合標準 SRS 與 Jstris 180° 規則。
  - 7-bag 不變量與嚴格 Next-5 揭露於 159 手全數通過（總計抽塊 165 顆，首袋為 `TSLJIZO`）；100 行垃圾洞無相鄰重複，邊欄（col 0/9）共 11 次（理論平穩期望約 11.72 次）。

### 3. 嚴格資訊邊界、無狀態性與零未來資訊通道驗證
- 原始碼審查確認 `BeamSearcher::search_flux`（`blockfish-engine/src/ai/beam.rs`）與 `flux.rs` 僅接收 `Snapshot`（盤面、`hold`、長度 6 之 `queue` = Current + Next-5）與 `GameContext`（`garbage_rows`、`remaining_garbage`、`next_bag_mask`），完全無法存取 `Stacker`、PRNG、`seed`、`peek_future_pieces` 或 `peek_future_holes`。`BagTracker::observe` 僅透過已揭露的 `(hold, queue)` 計數 7-bag；僅在袋中剩最後 1 顆時推導確定袋尾，屬合法公開推論。
- 獨立腳本 `research/flux_audit/audit_statelessness.py` 編譯獨立 Rust 測試程式（見 `results/stateless_audit.txt`）：
  - **逐手全新 AI 測試**：對第 0 至 158 手逐一建立全新 `FastAI`，僅傳入該手可見的盤面與 `GameContext`（記憶體中不存在 `Stacker`、seed 或任何未來資訊），**159/159 手的按鍵路徑、節點數與評分 100% 精確一致**。
  - **逆序單一 AI 測試**：以同一個 `FastAI` 實例依**逆序（turn 158 → 0）**重算全部 159 手，**159/159 手結果 100% 精確一致**，證實 `self.flux` 內部的去重表與緩衝區無任何跨手狀態殘留或洩漏。

### 4. 證據鏈、抽樣串流與批次統計完整性
- 獨立腳本 `research/flux_audit/verify_independent.py` 與 `audit_study_and_design.py`（見 `results/independent_verify.json`、`results/study_audit.json`）確認：
  - `study.zip` SHA-256 為 `be7ba2d5e764e61565506a9229c1fefbcf3a685e38735409b9c381bd354983d5`；獨立檔案 `draw.json`、`0906.json`、`15818451016100473251.jsonl.gz` 與封存檔內副本**逐位元相同**。
  - `159.tsv` 全部 12 欄與 `15818451016100473251.jsonl.gz` 159 手完全一致。
  - 由 `draw.json` 的 256-bit `key` 以 SHAKE256 重建全 64 個盲測 seed 與 1,024 批 × 4 分片 × 8,192 = 33,554,432 個篩選 seed：**全部 33,554,496 個 seed 皆無重複**，且每片 SHA-256 皆與各批報告一致。
  - 成功 seed `15818451016100473251` 確實位於 `batch=906, part=3, index=3119`（0-based 全抽樣第 29,715,503 個，1-based 第 29,715,504 個）。
  - 以凍結版 `flux_screen` 獨立重跑 4 個完整分片（成功分片 `0906/3` 與抽查分片 `0000/0`、`0500/2`、`1023/3`，共 32,768 個 seed），各關計數與 `late` 名單**100% 吻合**。
  - 跨 1,024 批統計：gate-0 淘汰數每批平均 `29,985.92`，觀測標準差 `51.39`（二項分布理論值 `50.46`），`batch 906` 之 gate-0 為 `29,980`（z-score = `-0.115`），未見抽樣異常或人為拼接跡象。
  - 抽查 `typical.csv` 中 6 局盲測（前 4 局 + 最短 177 顆 + 最長 211 顆），以凍結版 `digkiwi-hunt` 跑 `full` 模式，顆數與 `paths_sha256` **6/6 精確一致**。

### 5. 模型來源獨立重訓（`models/flux.txt`）
- `research/flux/train.rs` 經人工逐行審查，確認僅使用合成 6 行盤面、固定訓練種子（`113771..=113774`、`9312871`、`85532..=85534`）與自產小寬度搜尋標籤，未引用 `Stacker`、真實遊戲軌跡或任何挑戰 seed。
- **獨立重訓結果**：於暫存目錄以 `python3 -B research/flux/retrain.py` 從全零佔位模型獨立重建（兩階段樣本數 `1,198,480` 與 `1,193,200`，耗時 `285.41s`），輸出權重檔之 SHA-256 為 `df0ebc5053ce65c6a0d216d006d0b716f8a058d69087ec3cb98ecba3ebdd7776`，與凍結版 `models/flux.txt` **逐位元完全相同**，徹底排除權重對成功 seed 特化或人工竄改的可能。

### 6. 補行規則與真實官方 Jstris 100L Cheese Replay 交叉驗證
- 獨立腳本 `research/flux_audit/audit_jstris_replays.py`（見 `results/jstris_replay_refill_audit.json`）以 `jstris-replay-reconstructor/data/` 內附的兩場真實官方 Jstris 100L Cheese Race Replay（`zglrnd` 162 顆、`cktcp` 167 顆，合計 329 手）比對 `block-stacker` 的 `CheeseRefillMode::JstrisOfficial`：
  - **兩場共 329 手之垃圾補行數量差異數均為 0**。

---

## 三、發現的問題及嚴重程度

### 1. [中（模擬器層級）／無（對本 159 顆對局）] `support/guideline.json` 存在 I 方塊 SRS 踢牆筆誤
- **現象**：比對 `support/guideline.json` 與標準 SRS／Jstris `I_KICKS` 發現，`I` 方塊順時針由旋轉態 `1 → 2`（`">2"`）的第 5 組踢牆為 `[-1, -2]`（`dy=-1, dx=-2`），正確值應為 `[-1, 2]`（`dy=-1, dx=+2`）。此筆誤繼承自上游 `blockfish/support/guideline.json`，並同時被 `block-stacker` 與 `blockfish-engine`（`FastShapeTable::jstris_180()`）載入（已由 `stateless_audit.rs` 印出 `FST_I_CW_1_TO_2=[(0, 0), (0, -1), (0, 2), (2, -1), (-1, -2)]` 證實）。
- **對本局實質影響（已反事實驗證）**：
  1. 在 `15818451016100473251` 的 159 手實際操作中，**從未觸發**該踢牆。
  2. 獨立腳本 `research/flux_audit/audit_ikick_counterfactual.py` 在暫存副本中修正該筆誤並重新編譯 `digkiwi-hunt` 後重跑 `15818451016100473251`（見 `results/ikick_counterfactual.json`）：**159 手決策與每一手搜尋節點數均為 0 變動，仍以完全相同的 159 顆完賽**。因此該模擬器缺陷**不影響**本局紀錄的有效性，但對模擬器本身仍屬應修復的規則偏差。

### 2. [低–中（實驗設計與官方對齊）] 抽樣採用 `uniform` 而非官方 Jstris 首袋拒抽（`reject`）
- **現象**：`run.py` 與 `flux_screen.rs` 均以 `uniform`（`jstris_first_bag = false`）進行全部 33,554,496 次抽樣，允許首袋前兩顆為 `(S, Z)` 或 `(Z, S)`（佔比約 2/42 ≈ 4.76%），與官方 Jstris 100L Cheese Race 拒抽 `(S, Z)/(Z, S)` 開局略有不同。
- **影響評估**：
  - 成功局 `15818451016100473251` 的實際首袋為 `TSLJIZO`，**完全符合官方 Jstris 首袋規則**。
  - `uniform` 納入較不利的 `(S, Z)/(Z, S)` 開局，並不會使 159 顆更容易出現，但使 `1 / 33,554,432` 的分母相對於純 `reject` 分布有約 4.76% 的樣本空間差異。
  - 另實測以 `reject` 模式執行相同整數 seed `15818451016100473251` 會在第 130 顆 `excluded`（清 71 行），原因在於 `block-stacker/src/random.rs` 中 `with_jstris_first_bag` 與 `with_random_bag` 在第 2 袋起所持有的內部陣列排列不同，導致同一 seed 編號映射到不同第 2 袋以後的合法 7-bag 序列，屬 PRNG 映射差異而非規則違法。

### 3. [低–中（外部稽核／事前登錄強度）] 缺乏外部第三方時間戳與公開隨機信標
- **現象**：`cc6652db`（`02:19:02 UTC`）與 `3b9fbb1`（`06:29:21 UTC`）皆無 GPG/SSH 簽章；查詢 GitHub Events API 亦無法證實 `cc6652db` 是在 `draw.json`（`02:19:08 UTC`）生成前即已公開推送。`draw.json` 的 256-bit `key` 取自本機 `secrets.token_hex(32)`，而非凍結後公開發布的外部隨機信標（如 drand 或區塊鏈區塊雜湊）。
- **影響評估**：在最嚴格的對抗威脅模型下，僅憑公開儲存庫**無法在密碼學上排除**本機多次重抽 `key` 或事後調整凍結點的可能性。**然而**，由於本審查已獨立證實策略完全無狀態、嚴格 Next-5、且權重由純合成資料決定，這項限制**只削弱「單次 3,355 萬抽樣分母」的外部不可否認性，無法動搖「該固定策略能合法達成 159 顆」的存在性證明**。

### 4. [低（統計解讀與過度推論風險）] 極端尾端樣本與 13 道前綴篩選之選擇偏差
- **現象**：64 局無條件盲測（`typical.csv`）全數完賽，平均 `191.47` 顆、中位數 `190.5` 顆、標準差 `6.87` 顆、範圍 `177–211` 顆。159 顆距離無條件平均達 **-4.73σ**，且是在 33,554,432 個 seed 中經由 13 道前綴門檻（淘汰率 99.9993%，僅 245 局送交 Runner）才找到唯一 1 局（次佳 3 局皆在 157 顆、清 95 行時被 `excluded`）。
- **影響評估**：原作者在 `README.md` 與 `METHOD.md` 中對此皆有明確自我設限，誠實度高；但若社群或外部引用時將 159 顆誤解為 Flux 的典型水準，或將 `1/245` 誤當無條件勝率，則屬嚴重誤讀。

### 5. [低（介面與跨工具鏈風險）] Runner 標頭硬編碼與非穩定排序
- `digkiwi-hunt` 輸出標頭之 `policy` 仍硬編碼為 `"bc4-h10-b36-m-v1"`（因遵守凍結不改 `hunt.rs`），辨識 Flux 需依賴建置旗標與每手 `profile.stages` 中的 `"flux"`。
- `flux.rs` 使用 `sort_unstable_by_key`／`select_nth_unstable_by_key`，原作者已註明不同 Rust 版本可能改變同分排序；本次以 `rustc 1.100.0` 重現 `1.100.1` 結果完全一致，但未來 Rust 版本升級時不保證逐位元不變。

---

## 四、尚未驗證或無法驗證的部分

1. **全量 33,554,432 個 seed 的前綴重篩**：僅重跑 4 個分片（32,768 個 seed，含成功分片 `0906/3`），其餘 4,092 個分片係透過 SHAKE256 輸入雜湊與統計一致性質檢，未消耗 ~24,200 CPU 秒全量重跑。
2. **全部 64 局 `typical.csv` 與全部 244 局未達標倖存者之重跑**：僅抽查 6 局 `typical.csv`（均 100% 吻合），未重跑全部 308 局其餘 Runner 軌跡。
3. **事前登錄之物理時間順序**：因無外部見證時間戳或公開隨機信標，無法從純儲存庫證據證明「先凍結、後單次抽樣」在物理時間上只執行過一次。
4. **官方 Jstris 線上伺服器實機回放**：未在官方 Jstris 網頁端實際回放並產生官方 Replay 連結（亦受限於 PRNG 不同與官方禁止 bot 之規範）。

---

## 五、模擬器內有效性 vs 官方 Jstris 相容性

### 模擬器內紀錄有效性
- **完全有效**。在 `DigKiwi / block-stacker` 的 `jstris_100l`（`uniform` 首袋、`JstrisRounded` 垃圾洞、`JstrisOfficial` 補行、`jstris_180` 旋轉與踢牆、20 行可視盤面 + `deadline`）規則下，159 顆完賽為完全可重現、逐手合法、嚴格遵守 Next-5 資訊邊界的純 CPU 成果。

### 與現行官方 Jstris 100L Cheese Race 的相容性及尚需確認事項
- **已確認一致**：方塊形狀、生成位置、90° SRS 踢牆（對本局所有實際使用與搜尋分支而言）、官方 180° 踢牆、7-bag 規則、本局首袋合法性（`TSLJIZO`）、100L 補行邏輯（已與兩場真實官方 Replay 329 手 0 誤差驗證）、單洞相鄰不重複與邊欄降權分布（`Math.round(U*9)`）。
- **結構性差異與尚需確認事項**：
  1. **PRNG 不同**：模擬器使用 `Pcg64Mcg`，官方 Jstris 使用 `AleaPRNG`，因此無法將 `15818451016100473251` 直接輸入官方 Jstris 取得相同開局。
  2. **重力與時間物理**：模擬器無重力與鎖定延遲（等同 0G / 瞬時操作）；官方 Jstris 100L Cheese Race 為低重力（約 1G），搭配官方內建瞬時軟降（`SDF = ∞`）與高速輸入時可達實質等價，但若需嚴格證明可於官方引擎內執行，需將 159 手按鍵加上合法時間戳匯入 Jstris 引擎測試（本局最高僅 14 行、每手按鍵數短，預期無任何重力阻礙）。
  3. **競賽規範差異**：官方 Jstris 排行榜僅認可人類即時遊玩，禁止 AI／bot 與離線大規模挑種，故本成果屬於**演算法／AI 研究成果**，不可視為官方人類世界紀錄。

---

## 六、若提交給 Jstris 開發者或俄羅斯方塊研究社群：主張邊界

| 主張 | 是否成立 | 說明 |
|---|---|---|
| 「存在一套固定、無狀態、純 CPU、嚴格 Next-5 的公開策略，在 100L Cheese Race（Jstris 物理與補行規則）下能合法以 159 顆完賽，單局約 1–1.6 CPU 秒即可從零獨立重現。」 | **成立** | 經獨立編譯、獨立 Jstris 物理重播、逐手無狀態／逆序測試與反事實踢牆修復測試完全證實。 |
| 「模型權重未針對成功 seed 過擬合，係由合成局部狀態離線訓練而來。」 | **成立** | `train.rs` 不依賴任何正式 seed 或 `Stacker`；獨立重訓與凍結 `models/flux.txt` 逐位元一致（SHA-256 `df0ebc50...`）。 |
| 「這證明在嚴格 Next-5 限制下，100L Cheese Race 的可達上界低於 160 顆（存在性證明）。」 | **成立** | 本局本身即為構造性反例／存在性證明。 |
| 「Flux 具備穩定打出 160 顆等級的能力，或平均表現已證明超越 BC-4。」 | **不成立** | 64 局盲測平均 191.47 顆、最佳 177 顆；159 顆為 -4.73σ 的罕見尾端。 |
| 「已用密碼學證明該成績必來自單次事前登錄、無重抽的 3,355 萬次抽樣。」 | **缺乏外部證據** | 內部證據鏈高度自洽且無統計異常，但欠缺外部時間戳與公開隨機信標。 |
| 「此成績打破或等同於 Jstris 官方 100L Cheese Race 紀錄。」 | **不成立** | PRNG 不同、非官方伺服器執行，且屬 AI 離線大規模抽樣。 |

---

## 七、獨立驗證腳本與重現方式

所有審查腳本與原始輸出均保存於 `research/flux_audit/`：
- `research/flux_audit/verify_independent.py` → `results/independent_verify.json`（獨立比對 `guideline.json` vs Jstris 踢牆、以 `jstris-replay-reconstructor` 物理重播 159 手、獨立驗證 `study.zip` 全 33,554,496 seed 串流）
- `research/flux_audit/audit_statelessness.py` → `results/stateless_audit.txt`（159 手逐手全新 `FastAI` 與逆序單一 `FastAI` 測試，以及 `FastShapeTable` 踢牆檢查）
- `research/flux_audit/audit_study_and_design.py` → `results/study_audit.json`（1,024 批統計離散度、`typical.csv`、`159.tsv` 與內部節點／排名分析）
- `research/flux_audit/audit_ikick_counterfactual.py` → `results/ikick_counterfactual.json`（修正 `I >2` 踢牆筆誤後之反事實重跑）
- `research/flux_audit/audit_jstris_replays.py` → `results/jstris_replay_refill_audit.json`（以兩場官方 Jstris 100L Cheese Replay 驗證補行規則）
- `results/frozen_audit_mode.jsonl`（凍結 commit `cc6652db` 執行 `audit` 模式之原始輸出）
