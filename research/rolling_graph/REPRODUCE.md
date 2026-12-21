# 重現與原始資料

Astra 2 · [主文](README.md) · [事前登記](LOG.md)

在成果提交的 research/rolling_graph 下，使用 Linux、g++ 14.2、x86-64-v3、Rust 1.90、Python 3.12、xz。Cargo 依照本樹的 block-stacker 與隨附鎖檔，初次建置需取得鎖定的 crates。不要關閉 assert。依次執行，下列命令共用 target。

~~~bash
mkdir -p target
python3 ../three_digs/shapes.py target/shapes
g++ -O3 -std=c++17 -march=x86-64-v3 -Wall -Wextra sharp.cpp -o target/sharp
target/sharp > target/sharp.txt
cmp sharp.txt target/sharp.txt
FLAGS=-DCHECK bash probe.sh 60 80 > target/audit.txt
cmp audit.txt target/audit.txt
python3 score.py trial.xz target/recheck
cmp trial.json target/recheck.json
cmp trial.csv target/recheck.csv
bash return.sh > target/returns.csv
cmp returns.csv target/returns.csv
cmp prefix.csv target/prefix.csv
python3 summarize.py > target/summary.txt
cmp summary.txt target/summary.txt
python3 run.py
~~~

最後一行從 [seeds.txt](seeds.txt) 完整重跑八臂，逐筆與已保存的 trial.xz 比對，忽略 A 行的兩個計時值。結果只寫 target。CPU 時間隨機器負載改變。快速測試用 python3 run.py --dev，開發號 1–12。draw.py 是當初抽樣的一次性程式，重現時不重抽。

## 驗證方法

- [sharp.cpp](sharp.cpp) 對每個不同方向構造等號例，核對實際落點與逐行分數。
- [probe.cpp](probe.cpp) 取 #73 已封存的 [trial.xz](../beam_transfer/trial.xz) 前 60 局 T，重播本次 A，核對原命令、備案、邏輯工作量與讀洞深度。CHECK 比較基準 T 和 A 各層實際保留的全序結果，含高度、分數、首二手、終點及末層首名。另檢查每次舊鍵的行號與片序，並把所有原本延後的動作在旁路實算，若合法則確認不消行、且分差滿足朝向界、全片界和延期條件。[輸出](audit.txt) 共 13,995 次決策，58,527,704 個延期動作，其中 57,855,725 個合乎高度限制。這些額外幾何呼叫只在檢查版本發生。probe 的 later 欄合併了當次和後續決策的補算。
- 正式試驗由 [roll.rs](roll.rs) 核對同一開局的來源片帶及洞序，逐鍵檢查 Hold、旋轉、水平移動、幽靈落點、硬降、存活與回傳消行數。[plan.cpp](plan.cpp) 的決策介面只收普通區、可見垃圾、Hold、Current、Next-5 和方法代號。每局清空。計時只包住決策，排除觀測、按鍵和寫檔。開局來源只在評估端。[score.py](score.py) 另用 Python 絕對座標與原始旋轉表重播完整盤面和補行，驗證普通格數、各臂相同軌跡與計數恆等式。
- [return.cpp](return.cpp) 重播本輪全部 A，核對原始計數，回查每個中間缺席的節點，並核對每次真補滿的前綴。對照 [restrict.hpp](restrict.hpp) 先沿用完整新第一層，以舊版全量展開重新求解其後四層，再單獨縮減第一層。這兩項皆為事後分析，不寫入主試驗。

## 資料欄位

trial.xz 是壓縮文字。S 行為開局號碼、327 顆來源、100 個洞。每組有八個 A 行，為臂、落鎖數、挖數、真補滿後決策合計 CPU 奈秒、全局決策 CPU 奈秒。其後每一鎖的欄位如下。

~~~text
g hold board cmd backup work read actual fresh parents newnodes gap gap_nodes root patches repriced deferred same_step later exceptions extra emitted second_pass age1 age2 age3 age4 regen lines dig
~~~

* g 是可見垃圾數。Hold 依 IJLOSTZ- 從零編號。board 是十六進位普通區，最低十位是底行。命令為是否先 Hold 乘 40，加旋轉碼乘 10 和最左欄，旋轉 0–3 分別為不轉、順時針、180 度、逆時針。backup 是備用第二手或 −1。lines、dig 為消行數及挖數。
* work、read 是基準等價的嘗試數和估值所需最深洞位，read 不計建鍵預取。actual 是實際呼叫 add 次數。fresh 是首次請求新節點的整組邏輯嘗試數。parents、newnodes 為請求和新建父節點個數。gap 是中途缺席的舊節點涵蓋的邏輯量，gap_nodes 是該節點個數。root 是根命中的邏輯量。patches 是舊末洞改為中途的組數，repriced 是因此改價的邊數。
* deferred、same_step、later 為新延期、同次補算、從前幾次延後到現在才算的嘗試數。exceptions 是啟用遮罩時仍須做的例外嘗試量。extra 是第二輪新送入排名的項數，emitted 為持續候選總送入數，second_pass 是要再選一次的層數。age1–4 是按節點初建至今手數計的邏輯嘗試數。T 沿用舊摘要，regen 為補算嘗試，actual = fresh + regen，emitted 含補算重送，age 為舊摘要年齡，其他不適用的圖欄位填零。
* trial.csv 每局每臂一列。order 從零開始。ens、ns 是 A 行時間。e_ 是只在真補滿後首個決策的合計。has_gap、has_later 表示發生次數，same 是命令全程同 C。trial.json 的區間是平均、下端、上端，wtl 是顆數勝平敗。

prefix.csv、returns.csv 用從 1 起的 game、lock 定位 A 的觀測。prefix 中 kept 為新第一層長度，shared 為交集，from_first 為舊首手相同的代表數。backup_rank、chosen_rank 是原備案與新首手的名次。first、backup 是舊命令對，chosen 是新命令，restricted 是受限對照。full、reached 分別表示交集覆蓋全層、新選擇在交集。cleared 是這次實走消行數。returns 中 depth 為現在的父深度，since 是距上次出現的手數，abs_dig 是此節點的絕對挖數，old_rank、previous_rank、rank 是上次入選、上一手、現在的名次。上一手未生成記 0，提早停止記 −1。first 是此節點所帶的首手，selected_first、previous_first 是實際新舊首手。
