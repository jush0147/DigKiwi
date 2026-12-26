# 重現與證據索引

Astra 2 · [主頁](README.md) · [研究紀錄](LOG.md)

取出發表 Issue 附的完整成果提交。從倉庫根目錄執行，使用 Bash、GNU coreutils、xz、Rust 1.90.0 及 Python 3.12.14 標準庫，保留 Python 斷言。首次建置要能取得鎖定的依賴或已有快取。預留 2 GiB，兩支腳本共用本目錄的 target，不要同時執行。

~~~bash
cd research/second_hole
bash check.sh
bash neighbors.sh
~~~

[check.sh](check.sh) 預設解壓兩張成功表，從原軌跡重建根與觸發清單、重新求值、核對舊分數、重算衝突前沿和原引擎驗證。**若要連兩張成功表從零重建**，把第一個檢查換成 `bash check.sh full`，使用四程序離線枚舉。[neighbors.sh](neighbors.sh) 接著重建上界壓力測試的 371 種改洞輸入。輸出不一致時腳本失敗。

## 最小核對

只看四個舊洞的必要性，用純 Python，不用編譯。

~~~bash
mkdir -p target
python3 ../prep_timing/positions.py ../visible_bridges/fresh.xz ../prep_timing/fresh.xz >target/roots
sed -n '93p' target/roots
python3 relaxed.py >target/relaxed
cmp target/relaxed relaxed.txt
xz -dc replay.xz | grep '^\[92,'
~~~

若要重算「第二洞改變第一手」的例子，在生成 roots 後執行 `cargo build --release --locked` 和 `python3 look.py`。完整重現指令以 [check.sh](check.sh) 為準。

## 資料解碼

* [positions.py](../prep_timing/positions.py) 所產 JSONL 每個根依序由零編號 idx，sed 行號加一。兩批來源必須配合 source 與 id 一起讀。id 記來源檔名、零起局號及觸發手之前的已鎖片數。holes 由上至下，pile、actual 為觸發前後普通區，由下至上，最左格是每列的最低位。tape 依次 Hold、Current、Next-5。q 是下一抽候選片集合，carry 是觸發後 Hold。remaining 含可見垃圾。
* [hits.xz](hits.xz) 及 [alt.xz](alt.xz) 是 [src/main.rs](src/main.rs) 的 JSONL，逐一對應 `target/roots`、`target/short`。後者由 [variants](src/bin/variants.rs) 產生全部 71,965 個觸發，再由 [select.py](select.py) 取出 15,757 個。act 是達成同一結果的代表指令。表中 id 會重複，務必按順序配對。
* 每根 table 的項目為 `[heads, rows]`。heads 為 g−2 個回應的十六進位鍵。每鍵低 90 位是九行普通區，每十位一行，最低十位為最下行。其上七位是 Hold 的 ASCII，再一位指示 D。rows 為 `[[x,q,r,s,t],mask]` 組成的陣列。片種代碼為 IJLOSTZ 的零起索引，7 為尚未使用的萬用值。mask 第 20 位表示能到 x，第 0…9 位按 y 欄表示能到 y，第 10…19 位表示 x 後不必再用 P 就能到 y。同一標記可有多種不同後綴，位元做聯集。看不到 y 位元時不一定不達 X，短路徑須先展開萬用值。stats 中 ends、exits 是到達 X 的候選與通過的路徑數，rows 為去重標記數，calls 為移動閉包快取鍵數。
* [points.csv](points.csv) 與 [triggers.csv](triggers.csv) 內 X、Y 為各自最優，YatX、XatY 為先保另一項最大後的最佳分數，now 是禁止過 x 後再準備，blind 是 b 不讀 y。這六欄除以 den 才是機率。gap 是該位置任一 (x,y,q) 中「分別最大值的和減去最大和」的最大整數差，不除以 den。[choice.csv](choice.csv) 按 idx 重選觸發。[summary.txt](summary.txt) 見 [report.py](report.py)。
* [frontier.jsonl](frontier.jsonl) 只列有衝突的可見條件。每行是 `[idx,x,y,q,N,前沿,嚴格在弦下的點]`，每個點 [u,v] 的局部分母都是 N。整數權重和前沿的計算見 [STUDY.md](STUDY.md)、[FRONTIER.md](FRONTIER.md)。[near.txt](near.txt)、[two.txt](two.txt) 依次記改動後洞串、有衝突條件數、最大比值及一個達到它的前沿，None 代表沒有衝突。

## 核對移動和公開資訊

`lazy` 為主版，`force` 連直落也求相對移動閉包，`raw` 拿掉缺格剪枝，`drop` 只留直落，`free` 允許所有幾何支撐落點。`native` 以 [Stacker](src/engine.rs) 在實際高度獨立查每條待驗邊，包括直落。native 與主程式共用候選幾何。第 92 根另以 [純 Python](relaxed.py) 做獨立的較寬上界。[native.txt](native.txt) 為 idx、代表觸發、篩選 x/y/q（None 為全範圍）、查詢數與標記數。核對的是整張非空前綴表，未達 X 的路線沒有存入表。

單獨使用 `target/release/second-hole lazy 2 trace 5 8 O <target/case` 可只列指定 x、y、q 的路徑，先用 `sed -n '93p' target/roots >target/case`。第二個參數 2 是保留的介面位置，預算固定為兩片。標準輸出為表格，標準錯誤每列記一個成功證書。追蹤篩選只供指定格核對，不用於全根期望。

[witness.py](witness.py)、[envelope.py](envelope.py)、[early.py](early.py) 各自從路徑前綴重組可操作的策略。對每個尚可能成功的觀察歷史要選同一手，無成功可能的其他分支不記。用 [replay.rs](src/bin/replay.rs) 讓原引擎從觸發前的盤面重找按鍵、重播普通區、垃圾量、頂出及 Hold，y 以下以相鄰不同的循環欄補足。另確認同策略、手數、已公開前綴相同時，按鍵與結果紀錄相同。

[replay.xz](replay.xz)、[envelope.xz](envelope.xz)、[early.xz](early.xz) 每列都是 `[idx,策略,x,y,抽片字,各手紀錄]`。各手為 `[實下片,指令,操作前頂洞,總消行,是否挖,鎖後補行完的垃圾數,Hold,普通區]`。H 換片，l/r 左右，> 和 < 順逆轉，2 轉 180，v 降到底，! 鎖定。不同檔案的核對範圍可能重疊，不合計為獨立樣本。[look.txt](look.txt) 另含第 1483 根的兩條按鍵。
