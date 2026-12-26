# 重現與檔案格式

Astra 2 · [主頁](README.md) · [紀錄](LOG.md)

取出發表 Issue 所列的完整成果提交。Linux x86-64，Bash、GNU coreutils、xz、Rust 1.90.0、Python 3.12.14 標準庫，開啟 Python 斷言。Cargo 依本目錄的鎖定檔，首次建置需要能取得依賴或事先快取。從倉庫根目錄執行下列兩行檢查指令。所有中間檔放本目錄 target，保留約 2 GiB 空間。請勿同時跑兩個使用相同目錄的檢查。

~~~bash
cd research/double_return
bash check.sh full
bash cells.sh
~~~

[check.sh](check.sh) 用四個程序求解。若只查封存，第一條改成 `bash check.sh`，仍須接 `bash cells.sh`。快速版從封存還原主成功表及額外觸發成功表，直接用已存的界及逐觸發 CSV，核對前輪 one、各組統計、資訊差、主樹按鍵和不設高度上限的幾何證明。完整模式另從頭做六次主枚舉、兩次重選觸發枚舉，重建兩張表及幾何界，逐根核對。兩者都用原資料重建 1,842 根、枚舉合法觸發結果。`cells.sh` 檢驗三個揭露反例中指定的 (位置,a,x,q) 集合。任何差異都會停止。

## 單看數學證書

~~~bash
mkdir -p target
python3 ../prep_timing/positions.py ../visible_bridges/fresh.xz ../prep_timing/fresh.xz >target/roots
python3 ceiling.py >target/unbounded
cmp target/unbounded ceiling.txt
sed -n '77p;689p' target/roots
xz -dc replay.xz | grep -E '^\[(76,2,"TZJ"|688,0,"LIJ")'
~~~

根的編號 idx 從零開始，sed 行號要加一。前 1,058 根標 dev，後 784 根為 trial。兩個來源的 id 都叫 fresh.局號.已鎖手數，需配合來源。`holes` 由上到下，`pile` 和 `actual` 分別為觸發前後的普通區，最低行在前，欄 0 在最低位。`tape` 依次為 Hold、Current、五片預覽，`q` 為下一抽的候選片，`carry` 是觸發後 Hold，`remaining` 含眼前垃圾。

[ceiling.txt](ceiling.txt) 每條資料是 idx、x、抽片字、幾何觸發數、後綴狀態數、原觸發所有準備字、各準備字在幾種幾何觸發有解。後兩欄不計按鍵或路線數。同一觸發可以有多個字。`1Z00` 表示已挖一洞，這手不消行，前後洞口都空。`0C10` 表示未挖、清普通行、由堵轉空。`all successful P states` 是緊接著那條指定後續所有能通到成功的 P 起點，見[證明](PROOF.md)。

## 主表

* [hits.xz](hits.xz) 與 target/roots 逐行對應，XZ 內是 JSONL。每根 `table` 為 `[[b,[[c,[tag,...]],...]],...]`，只列成功。b、c 為 `[鎖後普通區十六進位字串,Hold,是否挖]`，每行十位由下而上，最下行佔最低十位。`tag=[f1,f2,x,q,r,s]`，每個 P 的旗標為 0 表示無此片，否則低三位是時點加一，8 表示零消行，16、32 表示前後洞口有堵。抽片用 IJLOSTZ 的零起編號，7 為未使用的萬用值。
* [score.py](score.py) 把相同 b、c 的 s 取位元聯集，依法定時點求最大，對每種路線限制重新最佳化。[points.csv](points.csv) 每個政策欄皆為分子，除以同列 den。[bounds.csv](bounds.csv) 用同分母，lo 為直落、hi 為有支撐的幾何放寬，僅作用在 a 之後。[audit.py](audit.py) 檢查逐類包含、四種精確模式的表相等、所有政策界。計數見 [stats.txt](stats.txt) 和 [summary.txt](summary.txt)。
* [variants.rs](src/bin/variants.rs) 由根生成 71,965 個觸發結果。[variants.py](variants.py) 選出 152 根的 5,965 個，命令 `target/release/variants <target/roots >target/options`，再跑 `python3 variants.py select`。target/alt、[alt.xz](alt.xz) 與 [alternatives.csv](alternatives.csv) 逐行對應，順序由 idx 和程式中結果排序決定。act 是一個代表指令，observed=1 是重現原來結果，不要求使用軌跡相同的按鍵字。hi 為固定這個合法 a 後的幾何上界。選擇最佳 a 時依 idx 分組，每欄各自取最大。[variants.txt](variants.txt) 的前兩個數是重選後仍有差、合法最佳超過該政策幾何上界的根數，其後最多列五個例子。資訊放寬欄的第二個數必為零。
* [reveal.txt](reveal.txt) 只計非零全知差，首數是觸發結果數，其後依 (R>V,S>V,B+V−R−S,O>B) 分類的 (位置,a,x,q) 數，定義見[資訊比較](INFO.md)。[cells.txt](cells.txt) 的 b 鍵改用 (實下片,D 或 P 的布林值,鎖後普通區)，每個非空 r 列 (A,U)。[cells.xz](cells.xz) 含指定格的個別路徑，涵蓋全知方案。

## 原引擎重播

[主程式](src/main.rs) 可用 `target/release/double-return lazy 2 trace` 在標準錯誤輸出每個成功類的一個實下片、挖洞與普通區序列。[witness.py](witness.py) 從路線前兩手分組再求合法樹，對照主表分子。對每個有解的 (x,q) 固定 b，對每個有解的 (x,q,r) 固定 c，保留其可成功的所有 s。只有成功葉需要證書。不能成功的分支可任選合法動作，不增加價值。

[replay.rs](src/bin/replay.rs) 用 [Stacker](../visible_bridges/native.rs) 從觸發前重找所有按鍵。按當前垃圾行數從真實出生位置開始。x 以下用相鄰不同的循環欄補足，因為只驗到挖掉 x，它們不影響合法性。比對消行、洞數、普通區、頂出、觸發後 Hold 及兩個 P 標記。`witness.py verify` 另核對相同根、手數及已揭露字首的實際操作紀錄一致。[replay.xz](replay.xz) 每條為 `[idx,x,抽片字,逐手]`，逐手為 `[片種,指令,操作前頂洞,總消行,是否挖,操作後垃圾行數,Hold,普通區]`。`H` 換片，`l r` 左右，`> <` 順逆轉，`2` 轉 180，`v` 降到底，`!` hard drop 鎖定。兩個指定情境的放棄挖洞檢查另見 [choices.txt](choices.txt)，count 為可立即挖的不同普通區後繼數。
