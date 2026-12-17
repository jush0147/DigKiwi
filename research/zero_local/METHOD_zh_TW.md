# 零訓練完整 100L 配對試驗設定

## 研究單位與停止條件

每個原始 seed 各打一局 A、B、C，以研究分支 ba4134b 的相同 release 組態、同一份 BC-4 模型與 Stacker 計分。固定 8 組，以「少用幾顆、每局花多少 CPU、每核心小時能打幾局」共同解讀。seed 為 SHA-256 對 ASCII 字串 `DigKiwi/zero-local/20261209/{index}` 的前八個位元組（大端序），index 為 0 至 7。事前指定 seed，未依歷史難易或表現挑局。單進程最多 3,000 CPU 秒，每局最多 260 顆。每個 seed 的三個單執行緒程序在同一主機執行。兩批索引 0 的 A 共用同一筆原始量測；遠端各批按同 seed 重跑 A。索引 0 使用 Cloud Linux，其餘使用 GitHub Actions Ubuntu 24.04；每個遠端分片最多 65 分鐘。對局屬獨立樣本單位，同局落子彼此相依。

三組沿用官方規則模擬器（180°、20 列含 deadline 判定、官方 9/3 補行、rounded 洞位核、首袋限制、分開的垃圾與方塊生成流）。初始九列，100 列完賽。每手的觀測有完整盤面、Current、Hold、Next-5 與觀測歷史可推得的袋相位。A 保留原版 BC-4 的空 Hold 行為。主試驗 B、C 確定交換後，用新揭露的 Next-5 和更新的袋 mask 再搜尋一次落點，只禁止該次根動作再次 Hold，下個鎖定後恢復正常。首次決定是否 Hold 時不讀取新增預覽，由環境在已承諾 Hold 後產生合法觀測。兩次搜尋的節點及 CPU 都計入同一落子。獨立的時序控制批次 5eb4a01 採用原版巨集動作，三組皆承諾交換與落點後才在下一鎖使用新資訊。兩批共用相同八個 seed，不能合併為 16 個獨立來源。環境私有 seed、實際未來方塊和未生成洞位均未傳入策略。

## 三個規劃器

G 為盤面可見垃圾列數，R 為 100 減去已實際挖除列數，E 表示 R = G 且 G > 0。本模型中每個有效決策狀態皆有 1～9 列。環境側負責算 E，B 的搜尋器在真殘局前只收到「抑制專用分支」布林值，沒有收到 R 數值。C 的選招不依賴 E。R 另外記在觀測檔供離線核對。

| 項目 | A 原版 | B 局部常規搜尋 | C 局部含有限行求解器 |
|---|---|---|---|
| 根任務、模擬節點的剩餘量、模型特徵 | R，後續扣模擬 dig | G，後續扣模擬 dig | 同 B |
| 主 beam 補行、PIMC 的未生成供應 | 啟用；最多 R−G | 關閉；0 | 同 B |
| 專用 DS 搜尋、wide 與額外有限行分支 | 正式參數、原有條件 | E 才允許 | 每手符合局部有限條件即可 |
| 一般搜尋自身找到任務終點 | 以完整任務判定 | 以當前有限任務判定 | 同 B |
| 環境執行與下一手 | 每次落子執行真正的補行並重新規劃 | 同 A | 同 A |

正式設定共用同一個 Rust 設定函式。主 beam 寬 80、每根最多 16，root PIMC H10/B36、16 個世界、fine roots 設定 10、CVaR 25%。其餘包含 exact MLP bound、袋尾唯一方塊延伸、no_hallucinated_goal。模型 `models/spatial_bc4.txt` SHA-256 為 `d99ae1f07e629e95e115f30fb3e46fecee20eb3d14c5b9e2a94dc52da1238412`，沿用其凍結權重與同一數值預處理。

主試驗的 A/B 同時涉及局部任務和空 Hold 揭露時序；時序控制批的 A/B 保持原版動作時序，用於分離局部限制的效果。同一批內 B/C 的時序完全相同。B 於 E 前同時關閉 DS、衍生的 pure-endgame/wide、額外試最後一顆的終局檢查、以及「R 小於已知手數」引起的根 PIMC 捷徑。常規已知佇列 beam 若自行發現局部清空，可以按原演算法採用該解，因此 B 不保證每手都會進入 PIMC。這項任務終點是實驗處理的一部分。模擬內的一般終點評分、模型的 finite 特徵及基於盤面／規劃剩餘量的隨機世界抽樣均以各組自己的任務為準。所以 A/B 是整個局部化組合的效果，不能從本實驗單獨估計「不知道 R」、「沒有補行」或「局部終點獎勵」的各自效應。

C 使用現有 `solve_endgame_ds`。它先搜尋已知佇列，必要時對條件袋未來做多世界續搜；只有拿到可執行路徑才會返回。搜尋中的 DS 分桶保留現有行為，實際計分始終是完整 100L。沒有在清空某個局部問題後重設盤面。

## 計量與驗證

- 每手、每階段使用 Linux `CLOCK_PROCESS_CPUTIME_ID`，包含該程序 user 與 system CPU，不計其他程序或排程等待。每局 CPU 含模型載入、環境與記錄。程序峰值 RSS 使用 `getrusage(RUSAGE_SELF).ru_maxrss`，單位 KiB，報表換算 MiB。探測與重播各自以獨立進程執行，不加進部署每局成本。
- 階段分 setup、beam（含根整理與一般後處理）、pimc、ds_known、ds_worlds。JSON 內每列為階段名稱、CPU 微秒、引擎節點增量及五個計數。五個計數依序為單獨線性預測、只算 MLP 殘差、一次完整線性加 MLP、特徵抽取時剩餘量不等於盤面垃圾列數的次數、模擬成功插入的垃圾列總數。後兩者在 B、C 全部要求為零。計數涵蓋主 beam 和根 PIMC 的不同補行實作。BC-4 完整預測包含一次線性與一次 MLP；報表分別以各自加上完整預測統計。兩欄不能相加當成獨立盤面數。節點是引擎原有 nodes_evaluated 指標，exact bound 的線性預篩量可能遠大於節點數。
- 各組實際軌跡按 G 報告耗時、節點、模型呼叫、補行和挖掘。軌跡一旦分叉，相同鎖數通常已非相同問題。為了比較同局面決策，固定取 A 每局第一次遇到的各種 (G,E)，用同一合法觀測與完整袋歷史讓 B、C 各自提案，再沿 A 的實際落子前進。這是 A 軌跡上的分層樣本；每個可見列數的取樣頻率不能當成自然遊戲頻率。
- 獨立重播器從同一 seed 重建每場實局，驗證逐手的盤面、deadline、Current、Hold、預覽、生成量、袋 mask 與終局。對同觀測提案各複製環境執行一次落子，比較鎖定後盤面、Hold、方塊狀態、挖行與補行等結果。等價按鍵路徑可算作相同決策。反事實結果只用於離線分析。
- 簡單配對 bootstrap 以完整 seed 為抽樣單位，固定亂數 100913、有放回 10,000 次，取 2.5% 和 97.5% 分位。支援成對差及 CPU 比值（各 seed 先取對數再平均）。低尾另列全部排序成績、P10 nearest rank、最低顆數和 ≤161 次數。8 局的 P10 等於樣本最小值，這批不能定量預測極端紀錄率。
- 認證限於專案模擬器。官方客戶端 PRNG、鍵盤時序和可提交回放仍待認證。

## 重現

Linux x86-64-v3 CPU、Rust 1.75.0、Python 3、util-linux prlimit。從 repository 根目錄執行。全量重跑會更新 raw 內同名檔案與計時。

```bash
export RUSTFLAGS='-C target-cpu=x86-64-v3'
cargo build --locked --release -p blockfish --features block-stacker,zero-profile --example zero_local
bin=target/release/examples/zero_local
for i in {0..7}; do
  python3 research/zero_local/run_seed.py "$i" "$bin" research/zero_local/raw
  python3 research/zero_local/run_seed.py "$i" "$bin" research/zero_local/react react-all
done
python3 research/zero_local/analyze.py "$bin"
python3 research/zero_local/analyze.py "$bin" --control
```

react 目錄對應主試驗，raw 目錄是原版時序控制，後者的彙總另存 control。每手的 after_hold（如有）保存新預覽與 mask、原落點路徑及第二次搜尋的完整計量。逐手檔名為「來源索引-組別.jsonl.gz」。probe 檔的 proposal 是候選的落子，path 是實際用來沿 A 軌跡前進的輸入。一般對局的兩欄一致，每個 path 最後隱含硬降。summary.json、games.csv、stages.csv、branches.csv、visible.csv、milestones.csv、same_state.csv 由原始檔重建。

補充記憶體探測使用索引 0 的 A 原始 JSONL 作為標準輸入，對 A 使用參數 `10571882846616262710 A probe`，對 B、C 使用 `10571882846616262710 B probe react` 及 `10571882846616262710 C probe react`。memory 下各檔末列的 image_peak_kib 為 VmHWM。reference-f603261.jsonl.gz 由獨立 f603261 checkout、相同 RUSTFLAGS 與 `astra_9l 10571882846616262710 100 0 formal base` 取得。

[正式實驗執行](https://github.com/jush0147/DigKiwi/actions/runs/48200405967) · [相同空 Hold 時序控制](https://github.com/jush0147/DigKiwi/actions/runs/48199739584)
