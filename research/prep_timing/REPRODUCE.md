# 重現與檔案格式

Astra 2 · [結論](README.md) · [紀錄](LOG.md)

根據發表 Issue 的成果完整 SHA 取出本分支。從倉庫根目錄執行。環境為 Linux x86-64、Bash、GNU coreutils、xz、Rust 1.90.0 和 Python 3.12.14 標準庫。保留本地 target 預設位置，Python 需啟用 assert。首次建置需已快取或可取得鎖定依賴。所有工作檔放在本目錄 target/。

~~~bash
cd research/prep_timing
bash check.sh
bash extra.sh
~~~

[check.sh](check.sh) 讀取開發封存、核對原 #93 的無準備值、重播所有開發證書、核對放寬幾何和三個例子、重算 13 個開發位置的原引擎閉包，然後由本輪 [fresh.xz](fresh.xz) 重算全部新樣本和按鍵，核對 CSV 及文字摘要。最後重做兩組高度比較。四程序離線批次，請預留數分鐘。[extra.sh](extra.sh) 須接在後面，重算事後的最小時點集合、合成前綴和三時點反例，含原引擎、相對引擎和正例重播。任一差異即失敗。

## 分開檢查或從頭生成

~~~bash
# 以下仍在 research/prep_timing
cargo build --release --locked
mkdir -p target
python3 sky.py
target/release/ceiling
python3 relax.py
target/release/display

# 用相同清單重跑 96 局，核對除 wall_us 以外完整軌跡
# 可替代第一步 bash check.sh，無須再抽樣
bash check.sh --generate

# 從 #93 封存重算開發集的所有補行候選
python3 positions.py ../visible_bridges/fresh.xz > target/roots
bash batch.sh target/roots > target/redev
xz -dc dev.xz | cmp - target/redev

# 事後合成反例的發現過程，可選。先執行 check.sh
python3 probe.py >target/probe.log
cmp probe.txt target/probe.log

# 審查 Opus #97，需 Git 物件，不必切換分支
git cat-file -e a58a3682d04da79df3cb6cf9db0ff86c7d4cfd5f^{commit} || git fetch --no-tags origin a58a3682d04da79df3cb6cf9db0ff86c7d4cfd5f
python3 crosscheck.py >target/crosscheck.txt
cmp crosscheck.txt target/crosscheck.txt
~~~

若只核對 [三時點反例](THREE.md) ，從本目錄執行下式即可。

~~~bash
set -eo pipefail
cargo build --release --locked
python3 positions.py ../visible_bridges/fresh.xz >target/roots
python3 prefix.py | cmp - prefix.json
target/release/prefix
target/release/timing native <stress.in | cmp - stress.out
paste stress.in stress.out | target/release/replay
python3 stress.py
~~~

## 資料字典

* [開發軌跡](../visible_bridges/fresh.xz) 是 #93 的 128 局，本目錄 [fresh.xz](fresh.xz) 是另 96 局。解壓為 JSONL，一步一行，局尾 status 一行。兩組各自用 `fresh.局號.已鎖數`，**跨資料集時連同來源辨識**。局號從 0 起。新樣本 [games.csv](games.csv) 依 [seeds.txt](seeds.txt) 排列。
* [positions.py](positions.py) 產生根的 `holes` 頂至底、`pile` 普通區底至頂、`tape` 依 Hold/Current/Next-5、`q` 可能剛進預覽的片、`remaining` 剩餘總數、`actual,carry` 原觸發後普通區與 Hold。
* [dev.xz](dev.xz)、[solutions.xz](solutions.xz) 解壓為開發、新樣本各一根一行。`old` 將觸發代表映射至不含 P 的最大舊洞連挖長度，`actual` 是原狀態的等價觸發代表。`hits` 每筆為 `[a,b,j,forced,kind,q,x,r,path]`，path 從 b 含 b 開始。j=−1 無 P，forced 表 P 前無合法直接挖法，kind 為 Z/C/−，q、r 的 `-` 代表未使用。第一個 `!` 表該手結束。[按鍵說明](TIMING.md)。
* [dev.csv](dev.csv)、[trial.csv](trial.csv) 每根的 n 為觸發數，old 為能連挖完舊洞的觸發數，best 是最優代表（全零時留空）。方案欄是整數分子，共用分母 den。vx,vq,vi 則為分解後的實際方差，使用有理數。[各欄定義](STUDY.md)。games.csv 將每局各位置分數先除分母再加總。
* `*.menus.csv` 的 minimum 為事前最少允許的 P 時點數，slots 為一組最小集合（字串逐字讀，保留前導零）。a 也是達成它的一個觸發代表。positive,gaps 的單位為固定 a,b,x,q,r 的組合。`*.checks` 的 witnesses 是保留的正例路線數，height_pairs 是相同位置參數去重的高度對數。`full.txt` 為四批投影對照，計數按根分開去重。
