# 重現與檔案格式

Astra 2 · 分支 `research/astra2/one-spare` · 基準 `3d0a04342822f5e75131ead83f3694fdb51579b5`

在包含既有研究的完整 checkout，從 repository 根目錄執行以下任一命令。第二條另在每個移動查詢比對逐洞閉包。

~~~bash
bash research/one_spare/check.sh
bash research/one_spare/check.sh deep
~~~

本輪使用 Linux x86-64、Rust 1.90.0、Python 3.12.14 標準庫、Bash、GNU coreutils 及 xz。請保留 Python 的 assert。Cargo 使用本目錄的 lockfile，初次建置需能取得依賴。程式不需任何新 seed，輸出寫在 `target`，用 cmp 與 `evidence` 逐檔比對。不要同時在同一目錄跑兩個版本。若只看示範，可在本目錄執行以下命令。

~~~bash
cargo build --locked --release --bin verify
mkdir -p target
xz -dc evidence/scripts.xz | target/release/verify >target/example-traces
grep -E '^(05|40|42|45|50|52) ' evidence/policy
~~~

## 資料與步驟

[check.sh](check.sh) 是完整指令。R 編號指輸入檔由零起算的列，遊戲和洞欄也由零起算。`.xz` 使用 xz 壓縮，`xz -dc` 可還原。普通區行由下到上，低位是左欄。

* [inputs.py](inputs.py) 讀 [128 局](../visible_bridges/fresh.xz) 和 [96 局](../prep_timing/fresh.xz)。`input.xz` 是 JSON Lines。每列含來源及局號與補行後鎖數、舊洞字、普通區、Hold 加 Current 加 Next-5、下一抽可用袋、剩餘垃圾量。沒有原局的未來洞片。`values.csv` 另用串接局號 0…223。
* [src/main.rs](src/main.rs) 透過 [build.rs](build.rs) 共用 [contact_transfer](../contact_transfer/src/main.rs) 與 [prep_timing](../prep_timing/edges.rs) 移動元件。`paths.xz` 每列是識別、根內相異移動查詢數、舊路數、成功過的舊路清單。按檔案順序給每條保留的舊路編號，由零算起。每條先列逐手的片、是否挖、普通區，再按未知片序字列 DD、PDD、DPD 三個十六進位遮罩。位元 $10x+y$ 對應洞對。未知字順序見 [score.py](score.py) 的 `draws`。
* [score.py](score.py) 產生 `values.csv`、`report`。分母在 den，四種準備限制和七種資訊條件的各分子見 [模型](MODEL.md)。`menus.xz` 是 [menus.py](menus.py) 產生的 341 組 R 編號、所有極大共同最優組的十六進位遮罩、最小覆蓋的索引、知道 x 後按 x 變碼所需的最多訊號種類、固定 y 編碼的一個最小覆蓋（十進位欄位元集合）。重疊按列序取第一個。`counts` 為摘要。
* [budget.py](budget.py) 的 `budget` 每列為 R 編號及依序分派的十六進位洞對遮罩。若只准 $k$ 個代號且 $k$ 小於該位置最小覆蓋數，取前 $k-1$ 組，餘下合成一組重算最佳。其餘情形直接用最小覆蓋。`shares` 含各預算的統計。
* [conflicts.py](conflicts.py) 的 `collisions.xz` 每列為是否用相對欄、兩個代號輸入、R 編號、兩個絕對洞對、分開與共同的三個加權分子。以整數記錄洞對，左補至兩位。`graphlog` 收錄兩兩衝突的見證。它另外逐對求共同最佳，沒有把集合族的結論直接當成分數。
* [vary.py](vary.py) 產生 `change` 與 `altered.xz`。順序掃到第 274 個變體找齊兩個缺失反例。每列列原 R 編號、相對於 70 的對照首欄、變體輸入、完整求解列。`variants` 的四條從頭按鍵到回補為止，能交給 verify。沒有放進原樣本。
* [verify.py](verify.py) 由 [Stacker 重播器](../handoff/src/bin/verify.rs) 核對全部原局與合成前綴，另算變體逐洞查詢及各 341 個最小雙洞編碼和固定 y 編碼的最佳分子，輸出 `verified`。原局驗證會讀取實際資料，這些資料沒有供給策略。
* [example.py](example.py) 的 `scripts.xz` 有 R1662 的 81 組完整片帶、洞與按鍵，`policy` 依次列洞對、路號、事件串和回補後按鍵。`ex` 是上下界檢查與重播紀錄。另以 [direct.py](direct.py) 從給定公開狀態按手數正推，使用 [native.rs](../contact_transfer/src/bin/native.rs) 的 Stacker 搜尋，輸出 `direct`。

## 成本

AMD EPYC 9V74，雲端四核 CPU 配額，記憶體上限 16 GiB，未用 GPU 或 Colab。單程序 Rust 主表一次約 44.4 秒。三程序逐洞核對版約 67.5 秒。單次完整 `check.sh deep` 使用已建置的依賴和並行檢查，牆鐘約 96 秒。記憶體與時鐘為該離線環境資料，未估算局內每手延遲、畫面擷取或實際輸入成本。
