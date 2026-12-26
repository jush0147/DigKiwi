# 重現方式與資料格式

Astra 2 · [總覽](README.md) · [固定編碼](CODE.md) · [盤面條件](MENUS.md) · [研究紀錄](LOG.md)

取出發表 Issue 中的完整成果提交，保留倉庫內的 block-stacker、support 及先前研究。使用 Linux、Bash、GNU coreutils、xz、Rust 1.90.0、Cargo 與 Python 3.12.14 標準庫。保留 Python 斷言。首次建置需能取得 Cargo.lock 的依賴或已有快取。可選的找例腳本使用 g++ 14.2、C++20 和四個程序。腳本共用本目錄的 target，請依序執行。

~~~bash
cd research/window_code
bash check.sh full
bash scan.sh larger
~~~

* [check.sh](check.sh) 不加參數就會從兩批原始軌跡產生位置、核對前綴、重建 54 例與七元反例的上下界、重播按鍵、重新求分、求解覆蓋與一位元編碼、重做十個補例、核對全部配對。所有輸出逐檔比對。
* 加上 full 還會以 [reference.py](reference.py) 逐一展開片字，不用大整數分欄，從相同的幾何成功表重算全部分數。[batch.py](batch.py) 另由盤面重搜 89 個覆蓋用的舊根以及第 199、671 根，包含第 1043 根共 91 個。兩種檢查的獨立程度不同。若要從頭重建其餘舊根的幾何成功表，可先在本目錄執行下列指令。
* [scan.sh](scan.sh) 是可選的發現過程，無參數重找固定洞對的 54 例。加上 larger 另做八元以上的探索篩查。兩者均不參與證明所需的上界判定。

~~~bash
(cd ../second_hole && bash check.sh full)
~~~

## 位置與按鍵

[positions.py](../prep_timing/positions.py) 依次讀取 [#93 的 128 局](../visible_bridges/fresh.xz)和 [#100 的 96 局](../prep_timing/fresh.xz)。41,400 手中有 7,898 次補回九行，取剩 3 到 5 行、Hold 非空、補行前普通區高至多五的 1,842 根。所有根號、構造號或陣列索引從 0 開始。target/roots 前 1,058 筆來自第一批。各列 id 最後兩個數是批內局號和 a 前已鎖手數。tape 為 a 前 Hold、Current、Next-5，carry 和 actual 是 a 後 Hold 和普通區。holes 從頂向下。

[prefix.py](prefix.py) 從原局抓取直至 a 的按鍵、已用片、見過的洞及預覽。保留到 Current 的片字，按構造替換尚未用的預覽、舊洞及指定的 a。驗證每袋無重複和相鄰洞不同。[Rust 檢查器](src/main.rs) 從 100L 開局重播至 a，核對 a 前盤面和片帶、a 後零消行、普通區、Hold 及補回九行。[結果](start.txt) 共 1,907 筆。包含重用的局與前綴。檢查器在未揭露的垃圾位置暫填合法洞，a 的落鎖結果不依賴這些填充值。以下各構造另外驗證 x、y、q 和後續操作。這只證明有合法歷史可達，沒有假設原玩家看到改過的預覽後仍會選同一動作。

[replay.xz](replay.xz) 及 [seven.xz](seven.xz) 用 xz 壓縮，每行一筆 JSON，依次是構造號、模式、x、y、片尾、路徑。路徑從 a 開始，每手為實下片、鍵串、頂洞、消行數、是否挖、剩餘可見垃圾行數、Hold、普通區。普通區從底向上，最低位為最左欄。H 為換片，l/r 左右，&lt;、&gt; 逆時針及順時針，2 為半轉，v 為 sonic drop，! 為 hard drop。以 [Stacker 搜鍵及重播](../second_hole/src/bin/replay.rs)。

## 固定碼與七元反例

[pairs.txt](pairs.txt) 各列為構造號、來源根號、a 後七顆 Current 的順序 w、三個舊洞。a 前預覽改用 w 前五顆，a 後 q 為第六顆，第七顆已唯一確定。[pairs.py](pairs.py) 從 [#183 求解器](../second_hole/src/main.rs) 取得直落解和所有有支撐落點的幾何上界，寫出 [4,005 條邊](edges.txt)與[上界表](upper.xz)。格式見[證書讀法](CODE.md)。共 3,089 條解、24,697 手。可用下列指令抽看第一對及對應的表。

~~~bash
read -r a b i <edges.txt
echo "$a $b $i"
xz -dc upper.xz | awk -v i="$i" 'index($0,"[" i ",")==1'
xz -dc replay.xz | awk -v i="$i" 'index($0,"[" i ",")==1' | head -1
~~~

找例時 [generate.py](generate.py) 取舊洞三個、未揭露袋尾兩顆的根，以固定種子 319263 生成 80,000 個候選。改變整袋片序，保留頂洞。三分之一機會保留原舊洞，否則重新生成底下兩洞。[direct.cpp](direct.cpp) 僅試直落，23,003 例有解。[find.py](find.py) 先用位元集合取有衝突的 8,028 例，每批貪心挑最多 12 例補未覆蓋配對，再用直落與放寬上界重新檢查。

[seven.py](seven.py) 使用同一批中的 18669 號構造。取 x=0，對七個 y 分別略去一個，完整可操作性檢查下找出六者共用的 b，驗算 [42 條解共 336 手](seven.txt)。[larger.py](larger.py) 額外從七個指名根保留前兩個舊洞，枚舉第三洞九種、IJLSTZ 六片全排列再接 O。直落下，固定 x 需有至少六個不同的八欄成功集合且無九欄全勝。對通過者重跑動作搜尋，逐 x 枚舉有正分的 y 子集，找出交集為空而刪任一元素交集非空的最大大小。[larger.txt](larger.txt) 首行為通過的構造號、x、八欄集合數。其餘為構造號、來源、片序、舊洞、最大大小。這個篩選可能漏解。

## 分數表與覆蓋

* [scores.xz](scores.xz) 與 target/roots 逐行對齊。由 [evaluate.py](evaluate.py) 讀 [hits.xz](../second_hole/hits.xz) 產生。g 為舊洞數，h 為最下方舊洞，q 為合法首抽集合，n 為固定 q 的等權片字數。data[q][b] 為若干組 x 與十欄 y 分子，省略處為零。b 是十六進位數，低 90 位存普通區九行，接著七位存 Hold 的 ASCII 碼，位 97 存挖與否。
* [graph.py](graph.py) 用 630 位的列表示配對，序號依 x、y、IJLOSTZ 排列，排除 x=y。[subset.txt](subset.txt) 是用新增覆蓋數與計算成本貪心挑出的 89 根，沒有追求最小。以 [codebook.py](codebook.py) 對照 1,842 根的聯集。[codebook.txt](codebook.txt) 記每根新增邊數和補例各側最佳手數。
* [extra.py](extra.py) 列明針對最後十對找到的輸入。一例改用 #183 的 short 第 10327 號 a，其餘在允許 q 為整袋的三、四洞位置變更預覽排列或深層舊洞。搜尋曾用直落估計優先次序。逐對重驗相對高度枚舉 lazy 和實際高度枚舉 native 的完整成功表。[extra.jsonl](extra.jsonl) 各欄為補例序號、來源、訊息、分母、native 呼叫計數、每個正分 b 的分子。
* [menus.txt](menus.txt) 逐行為根號、傳 (x,y,q) 時精確所需候選數、整根分母、傳 y 時候選上限 1 到 9 的最佳分子。[packing.json](packing.json) 中 sets 與 representatives 以 keys 的索引表示，proof 指名最佳集合兩兩不交的訊息。洞對以 10x+y 表示。[分布](capacity.txt)和[推導](MENUS.md)。
* [functions.txt](functions.txt) 各行為 0 到 8 欄的二進位選擇遮罩轉十進位、相對於不讀 y 的總增益分子，以及按 x 分拆的十個分子。第 9 欄固定在零組。共同分母 186439680 × 1842。[精確結果](static.txt)。
