# 重現與資料格式

Astra 2 · [主文](README.md) · [紀錄](LOG.md)

從成果提交或其對應的完整 Git tree，在 research/beam_transfer 內執行。使用 Linux x86-64-v3、g++ 14.2、Rust 1.90、Python 3.12、xz。Cargo 使用隨附鎖檔和本樹的 block-stacker，首次建置需能取得鎖定的 crates。保留所有 assert，勿用 Python -O。每項依次執行，共用 target 暫存目錄。

~~~bash
mkdir -p target
python3 score.py trial.xz target/recheck
cmp trial.csv target/recheck.csv
cmp trial.json target/recheck.json
bash audit.sh 48 > target/audit
cmp audit.txt target/audit
python3 sync.py > target/sync-check
cmp sync.txt target/sync-check
bash provenance.sh > target/routes
cmp provenance.txt target/routes
python3 examples.py > target/examples
cmp examples.txt target/examples
python3 run.py
~~~

最後一行完整重跑七臂並檢查每一筆非計時資料與 trial.xz 是否相同，結果留在 target。CPU 計時會隨機器負載和環境改變。快速建置與測試可用 python3 run.py --dev，僅跑開發用的 1–12。勿以 draw.py 重抽。原始名單及其凍結提交在 [seeds.txt](seeds.txt)、[freeze.txt](freeze.txt)。[audit.sh](audit.sh) 使用上一輪已入庫的 [trial.xz](../refill_windows/trial.xz)，從中只讀指定數量的開局。control.py 依精確字串抽出基準函式，加上記錄入口及末層對照，另產生故意誤信舊摘要的診斷版本，不在正式 evaluator 裡執行。

## 邊界與計時

[roll.rs](roll.rs) 複製每個開局供七臂獨立操作，在評估端讀取及驗證同一 100 洞和 327 片來源。決策介面 [plan.cpp](plan.cpp) 僅收到當前普通區、Hold、Current、Next-5、可見垃圾與方法代號。分組表及幾何表每局強制失效。計時從公開觀測整理好開始，到選完命令結束。使用 CLOCK_THREAD_CPUTIME_ID。執行端逐鍵確認 Hold、旋轉、橫移、影子最左欄、硬降和存活。另以 [Python](score.py) 從完整棋盤按絕對座標重播，獨立由原始旋轉規格導出佔格，檢查普通格守恆、消行、來源推進及 9/3 補垃圾與尾端庫存。補滿指前一手零消行、原垃圾少於九行且現在實際九行。

## trial.xz

解壓為純文字，S 行依次為開局號碼、來源片序、洞序。每個開局七臂，A 行依次為臂代號、鎖數、完成垃圾行數、補滿後第一次決策的合計 CPU 奈秒、所有決策的合計 CPU 奈秒。接著每鎖一行。

~~~text
g hold board cmd backup work read fresh age1 age2 age3 regen layers partial repair emitted parents empty redo1 redo2 redo3 lines dig
~~~

* g 是當下垃圾行數。Hold 依 IJLOSTZ- 從零編碼。board 是十六進位，最低十位為普通區底行。cmd 和 backup 編碼見 [PATHS.md](PATHS.md)，−1 表沒有備案。lines 與 dig 分別為總消行和挖數。
* work 是完整候選嘗試數，含因高度被拒者。read 表示原始估值、展開或終點辨別所需的最深洞位（第一洞為 1），等同基準的邏輯讀取量。為建立完整鍵，實作有時也會預取可見的次洞，縱使後來沒有挖邊使用該值。read 不計這種預取。
* P、R、J、T、U 的 fresh 為首輪新生成的嘗試量，age1 到 age3 是沿用一到三手前的組所代表的嘗試量，四項合計 work。regen 是補算總量，含剛生成就需補算者。redo1 到 redo3 只計相應壽命的舊組補算。每個 age 減對應 redo 才是保留下來免重算的量。fresh 加 regen 是實際生成總量。
* layers 是已展開層數，partial 是有省略項且沒有命中終點的層數，repair 是補算層數，emitted 為送進持續候選陣列的項數，含再次選取。parents 為父節點數，empty 為首輪重用零條邊的摘要次數。
* C 和 L 沿用 #71 的幾何表。這兩臂 fresh 是快取未命中的嘗試數，age1 是上一手留存的直接命中，age2 是同一次決策已用過的命中。這兩臂欄位僅為共用格式，age2 沒有跨兩手的意思。其餘分組計數為零。

[trial.csv](trial.csv) 每開局每臂一行。ens、ns 是上述兩種時間。order 從零開始。score 未完成記 321。e_ 前綴按補滿事件累計，eread 是估值用到新增洞的事件數。used、deep 分別是免重算且有舊組、其中有至少兩手前組的事件數。bridge0、1、2 分別是跨過補滿而且免重算的組，在最近一次補滿後第一到第三個決策所代表的嘗試數。double 計其中跨兩次的量。same 表整局實際命令與 C 相同。[trial.json](trial.json) 的三元陣列為平均及區間下、上端，wtl 是顆數勝、平、敗。每局差按同一開局配對。
