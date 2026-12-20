# 7-bag、堆疊與準備手能把安全停損提前多少

**值得保留的是洞序、堆疊與準備手的聯合判定。** 在 1,696 局已由舊 Bound 停下的 4 PPS 實戰上，把目標改為 159 重播，新判定平均提前 **4.81 顆**，中位數 5 顆。扣除新增計算後，每局估計省 **1.289 秒**。同樣的幾何方法只放寬未揭露非 O 的身分，仍能提前 4.65 顆。精確袋內身分的邊際價值約 **0.154 顆、42 毫秒**，包含縮小搜尋樹的效益。

研究以 Windows 部署提交 `ff9b9571` 為基準。只增加獨立 Rust example 與離線研究資料。沒有改策略、控制台、預設值或正式執行檔，沒有啟動線上對局。建議將 Combo 列為後續部署候選，這一輪到此結案。若只想用極少運算，Fragments 單獨已有大部分收益。無需為了停損而重做整個 9L 物理解算器。

[零誤殺證明](PROOF_zh_TW.md) · [判定器](bound.rs) · [延後核算準備手的切片枚舉](fragments.rs) · [逐局比較程式](bench.rs) · [獨立驗證案例](case.py)

## 先核對過的工作

* `main` 的 `0bc5b2fd` 與本研究基點在 [full_bounds](../full_bounds/README.md)、[known_window](../known_window/REPORT_zh_TW.md)、[finish_probability](../finish_probability/REPORT_zh_TW.md) 三處相同。分別研究有限 9L 的固定來源最短解、有限窗口可證的挖行數及兩行特例的機會分支。已知來源耗盡、幾何找到解或部分未來無解，都不能直接證明持續補行的整局失敗。[stall_roof](../stall_roof/) 的封洞缺格成本也不能直接疊加到非 O 缺額上。
* 在 `research/gemini-roadmap` 的 `81a43b9d` 讀取 [Phase 10 小域](https://github.com/jush0147/DigKiwi/blob/81a43b9d/research/wp_phase10_exact_local/REPORT.md)、[Phase 10–12 交接](https://github.com/jush0147/DigKiwi/blob/81a43b9d/research/PHASE10_TO_12_SUMMARY_FOR_GPT6PRO.md) 和 [P1 修正契約](https://github.com/jush0147/DigKiwi/blob/81a43b9d/research/p1_contract/NEON_P1_CONTRACT_AND_AUDIT.md)。採信 P1 修正後的 130 FOUND、52 UNSAT、18 UNKNOWN，另有 4 題未取得。52 個負證書中 6 個靠 LB_src，46 個靠物理排除。離線 clean9 的 12 題沒有閉合。這支持採用模板與負證明，不足以把有限題目答案外推至 100L。
* [P1 結案提案](https://github.com/jush0147/DigKiwi/blob/81a43b9d/research/p1_shared/P1_CLOSURE_AND_NEXT_PROPOSAL.md) 已提出可見洞 LB_src 加未知尾段。[E7 原始程式](https://github.com/jush0147/DigKiwi/blob/81a43b9d/blockfish-engine/examples/wp_phase11a_e7_100l_challenger.rs) 中盤記錄 `trace_mid.push((pcs, rem_g, rem_g, mid_cpu_ms))`，原 16 局的 27.9% 衡量相對跑完整局的 CPU。這次逐手對照 [ff9b9571 的 Bound](../../blockfish-engine/src/decision.rs)，只計超過現有非 O 上界的增量。未合併歷史分支。

## 方法與適用範圍

舊 Bound 計算剩餘 B 鎖可從 B+1 個來源取得的最大非 O 數 N，並取 U = min(B, N)。U 小於未清垃圾 R 時立即停。新判定只在 U − R 為 0、1、2 時啟動，總目標 T 由參數提供。每個節點區分 B − R 和 N − R。用 O 準備只耗鎖數，非 O 準備同時耗一份非 O，挖洞不耗任一餘額。若抽到原先可排在預算外的 O，才修正非 O 供應。

追蹤垃圾上方最低 11 列，因為垃圾至多 9 列。補行不改變相對位置。普通行清除後已知範圍隨之縮小，不偷看 deadline。每次從 Hold 與待用片二選一，未知來源按餘袋無放回展開。只要求有某一種可能未來能存活。挖完可見洞就放寬整段未知後續，不填假想洞。任一可行分支、搜尋超限或不確定的邊界都不能當作負證明。

* **Source** 重建 LB_src 的片種、Hold、牆邊洞相容性，並延伸到未知袋，忽略 cap。
* **Bag** 允許所有有支撐的幾何落點，包含物理上可能不可達的位置。**Fragments** 另外放寬準備手的落點，只在必須移掉某普通行時，檢查之前的準備手能否用相容的水平切片補滿它。
* **Combo** 先試 Fragments，未證明才試 Bag。每個證明獨立成立。均最多檢查 14 鎖。每種搜尋各自最多 8,192 個工作節點，包含切片覆蓋遞迴。單一方法的快速對照設 2,000 個節點，兩種節點的工作量不同。
* **Known** 在二選一將讀到首個未知來源時就放行。**Wild** 保留餘袋大小和 O 位置限制，但每次未知非 O 都可任選六種，即使同袋重複也可以。ComboKnown、ComboWild 在兩個引擎分別套用相同限制。

## 實戰日誌結果

本機快照取有相對時間戳、4 PPS、原目標 166 且最後有 Bound 結果的完整前綴。包含 V2 Wide 994 局、原 Wide 623 局、Convert 79 局。另 38 份符合策略與設定但無單一已確認 Bound 結果的紀錄排除。對每局重算原版首次停損，1,696 局全部與實際第 166 目標的停點一致。逐手核對 234,932 次轉移的來源、Hold、餘袋、可見洞保序，以及給定片種與座標存在符合實際結果的 cap 轉移。

|總目標|提前局數|原平均停點|Combo 平均停點|平均提前|每局額外計算|每局淨省估計|占原耗時|
|---:|---:|---:|---:|---:|---:|---:|---:|
|159|1,694|120.22|115.41|4.807|3.72 ms|1.289 s|3.76%|
|161|1,689|123.21|118.47|4.731|3.75 ms|1.269 s|3.62%|
|166|1,691|138.52|133.75|4.775|3.62 ms|1.283 s|3.27%|

目標 159 的第 10、50、90 百分位為 3、5、7 顆，最多 11 顆。1,694 個新增停點全部發生在還有未揭露垃圾時，排除了「只加快有限尾局」的解釋。V2 Wide 單看 994 局，提前 4.819 顆，淨省 1.289 秒。若以此批 1,696 局等量計，目標 159 的估計總節省約 36.4 分鐘。

**時間口徑。** 每局以原停點與新停點的 request 時間戳差計算可略過的區間，再扣掉從開局至新停點所有額外判定的 Release 牆鐘時間。計入未觸發時的檢查、超限與失敗搜尋，不重算共同的舊 Bound。形狀與切片表採常駐重用，未計首次建表、檔案解析或額外診斷。159 的平均毛省 1,292.51 ms，每局額外計算 P95 為 8.56 ms。原耗時從 session 到相應舊停點 request，含本局開場。未測重開流程改變、排程重疊與停損後介面延遲。這是實機時間戳的反事實估計，尚未做新舊版線上 A/B。

原目標 166 是挑戰 167 顆紀錄的直接比較。159 和 161 使用同一份軌跡，在更早的原 Bound 首停點截斷。策略在未停前不讀目標改選招。樣本只代表被原 166 Bound 截停的這批局，無法據此估算所有開局、每小時成功率或破紀錄機率。三個目標也不是三批獨立對局。

[各策略與目標完整統計](local_summary.csv) · [條件片種對照](local_identity.csv)

## 哪些資訊真正增加了排除力

|目標 159 的方法|平均提前顆數|平均額外 ms／局|
|---|---:|---:|
|Source|0.0006|0.007|
|Known|3.423|0.391|
|Wild|3.890|1.263|
|Bag|3.968|1.013|
|Fragments|4.114|0.289|
|ComboKnown|3.843|0.846|
|ComboWild|4.653|4.682|
|Combo|4.807|3.721|

Source 在 159、161、166 分別只提前 1、3、2 局，沒有節點超限。這個便宜的純來源方向可結案。把兩個 Combo 版本的未知非 O 身分拿來比較，159 時有 218 局因精確袋而更早停，沒有反向個案。平均增量 0.154 顆。兩者扣成本後相差約 42 ms／局。

在這 218 個 Combo 首停盤面，把放寬片種的兩種搜尋都加到 20,000 節點，再區分原因。

* **46 局**兩個放寬模型都留有未排除的分支，顯示條件片種確實能加強這個有限投影。
* **108 局**放寬模型多給運算也能證明無解。原差距包含條件片種縮短計算的價值。
* **64 局**仍有超限，無法歸因。不能把所有 218 局都稱為數學上嚴格更強。

### 一個可重算的分離案例

V2 Wide 公開模擬種子 `12156953420883861284` 的第 114 鎖後，目標 159，剩 45 鎖和 40 行。Hold O、Current T、Next J L I I O。從上往下的洞為 0、5、9、2、4、3、4、7、5。餘袋為 J、L、S、T、Z。舊 U = 40，不能停。放寬模型存在清完可見九洞的幾何路徑，最後五個來源可以是 L I L I I。合法餘袋已經沒有 I。

[case.py](case.py) 從 guideline.json 旋轉四格座標，逐格檢查碰撞與支撐，每個子狀態重算供應。無節點上限，條件袋搜尋 226,375 個快取狀態後排除所有分支，放寬版本找到 11 鎖的九洞路徑。Rust 回歸測試也驗證這個差異。舊 Bound 到第 122 鎖才停。該放寬路徑只用來分離兩個模型，不代表物理可操作。

## 公開驗證與成本取捨

* [完整 100L 配對面板](public_summary.csv) 用固定雜湊產生 64 個種子，V2 Wide 與 Convert 各跑 64 局，無提前停止。Combo 在 159、161、166 平均提前 4.625、4.945、4.789 顆。159 的條件身分增量為 [0.164 顆](public_identity.csv)。樣本曾用於診斷，沒有把它宣稱為預註冊盲測。
* [Neon 修正版封存](archive_summary.csv) 取 [corrected.zip](../neon_baseline/results/corrected.zip) 的 300 個舊種子，每種子有 Flux、Kite、Tilt 三局。軌跡截於 161 鎖，只比較 159、161，逐局確認舊停點在截斷前。900 局分別平均提前 4.824、4.772 顆。159 的條件身分增量為 [0.156 顆](archive_identity.csv)。
* 另以公開配對局加 V2 Wide 165、Convert 167、Flux 159、實機 Flux 195 共 132 條完整成功路徑，將目標逐局設為其完賽顆數。八種模式各核對 24,248 觀測，無一提前切掉成功。這是實作回歸，數學保證來自[涵蓋性證明](PROOF_zh_TW.md)。
* 在 128 局公開配對面板把每種搜尋提高到 50,000 節點，159 的提前量從 4.625 變 5.086 顆，額外計算從每局 3.75 變 16.50 ms。仍有收益，邊際下降。8,192 是本輪偏重低延遲的候選值，沒有證明它是部署最優點。

## 重現

在研究分支根目錄使用 Python 3.11 與 Rust 1.100.1，需有 Cargo.lock 對應的離線依賴。命令只在 target/bag_cap 寫入暫存與重跑統計，不啟動客戶端。

```powershell
python research/bag_cap/case.py
python research/bag_cap/run.py archive
python research/bag_cap/run.py public
```

也可直接判定單一公開盤面。完成任一 run.py 命令後，在 Windows PowerShell 執行以下範例。第一個參數後的數字可換成任意 u16 總目標。輸入每行只接受一筆部署格式的 Observation，額外欄位或無效資料回傳 Invalid 且 stop 為 false。

```powershell
python -c "import json,sys; sys.path.insert(0,'research/bag_cap'); from case import OBS; print(json.dumps(OBS))" | target/bag_cap/build/release/examples/bag_cap.exe --check 159
```

範例結果為 upper 40、remaining 40、StrongStop。upper 始終表示舊版上界，判定結果另列。

public 預設編譯離線 `digkiwi-play`。也可使用 `--play` 指定既有執行檔。本次 Windows 驅動 SHA-256 為 `486cc4ae7fe483b5235b9c7b095198a7376a431f7f9024e547c18dc82a126708`。重新產生不同版本的軌跡時請使用乾淨的研究工作目錄，既有 gzip 檔會沿用。

私人日誌沒有納入分支。有本機資料時可執行 `python research/bag_cap/run.py local --logs <日誌目錄>`。本機資料隨新對局增加，樣本數可能改變。不要公開 target 內的明細。

`bench.rs` 的位置參數依序為面板、逗號分隔的目標或 finish、方法、啟動餘額、節點上限、深度上限。CSV 的 limit_count 計回傳 Limit 的觀測，Combo 採第二階段的最後狀態。p99_peak_us 是每局最慢一次增量檢查的第 99 百分位。所有時間皆受機器負載影響。
