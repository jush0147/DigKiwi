# 重現與資料格式

Astra 2 · [總覽](README.md) · [定理](THEORY.md) · [例子](CASES.md) · [合併算法](SPARSE.md) · [紀錄](LOG.md)

取出 Issue 指定的完整提交，保留整個倉庫。在 Linux 用 Bash、Python 3.12.14 標準庫、xz、cmp，保留 Python 斷言。動作重算另需 Rust/Cargo 1.90.0 與兩份鎖檔的依賴或快取。無需網路遊戲、GPU 或 Colab。以單一命令依序執行，避免同目錄多程序同時覆寫 target。

~~~bash
cd research/branch_cost
bash check.sh
~~~

只查抽象模型、封存表和全部條件可跑 `bash check.sh tables`。計時另跑 `python3 bench.py`，讀取上一步的 target/trees，寫 target/bench.csv。時間會變，不逐位比對。開發用 Linux AMD EPYC 9V74，環境 CPU 配額四核、記憶體上限 16 GiB，主要實驗單程序，已有編譯快取時完整檢查約 171 秒。沒有做 4 PPS 或每場時限的實戰測試。

## 可追溯的輸入

基準 `475b27597fea83176ec445f673a1db594d85d8b4`。歷史來源和落點法沿用[上輪方法](../old_deadline/METHOD.md)。先執行 [roots.py](../old_deadline/roots.py) 抽根，編號從零起。固定歷史的零消行動作，回補後的真實未知片和洞一律不用，枚舉順序符合相鄰洞不同欄及袋內不重複。普通區上限是消行前相對垃圾面的九行。重算原始整批幾何可另到 `research/old_deadline` 執行 `bash check.sh full`。

[data.py](data.py) 直接讀取上一輪 [counts](../old_deadline/evidence/counts.xz) 和 [frontier](../old_deadline/evidence/frontier.xz)。只取實際時鐘 11、可挽回、Y 最高分大於保舊最高分的條件。依序核對鍵與 N，兩檔的衝突列必須同時結束。沒有以預測選樣或新增開局。

[compile.py](compile.py) 另讀 [table](../old_deadline/evidence/table.xz)，從成功標記重建。用前 m 個落鎖結果和已見抽片交替建樹。舊期限可保與否取決於動作字首，保舊路線用不到新抽。安全首手的缺支一律可保 C、Y 為零，故可略去。危險首手不論下一抽是否列出都要付全額，只有 Y 最高分有用。沒有 Y 的安全動作在求值時可以用零下限代替，選動作時若沒有其他安全手，從真實保舊表取一手。對僅求值的安全動作，下一抽順序可換，保留出現次數。相同行動子樹可去重。沒有在同一抽之前按尚未知的片改變動作。首手鍵把普通區由下到上每行十位、最低位在左，Hold ASCII 左移 90，挖行指標左移 97，合寫為十六進位。

## 封存內容

[evidence](evidence) 中 xz 檔解壓後除 CSV 外皆每行 JSON。條件鍵為 [根號,x,y,q]。所有可重現內容由 [check.sh](check.sh) 與封存逐位比對。下列各組的文字摘要另以程式名或對應 log 保存。

|檔案|產生和檢查方式|
|---|---|
|roots、history.log|逐根資料及歷史總數。|
|points|[survey.py](survey.py) 輸出條件鍵、批量 B、生成點，核對每個預算、需求、單點刪除。|
|modes|[realize.py](realize.py) 輸出鍵、T、每點的 [成本,得分,段外成功,各大小的 [大小,重數,總分]]、T 最小與最大及可能數。逐段子集背包重建。可能數以各座標的合法前項累加。|
|small|[small.py](small.py) 的底向上選單列舉。actions 是可區分單一動作數，curves、digit、real 依次為單調、過數位檢查、可實現的曲線數。pairs 是端點匹配的候選對，joint 是可實現對。envelope 另以 #213 兩側界檢查已可實現的 V。|
|trees、labels、actions|依次為 [鍵,B,樹]、[鍵,首手對各抽的時點摘要或危險手分數]、[鍵,首手到樹索引]。樹是 [危險最高分,安全動作列表]，每個動作存下一抽子樹。末項若為負數代表無安全正分動作和剩餘抽數，非負整數代表終端共同成功指標。索引 −1 是最高分危險手，−2 是零分備用安全手。|
|depth.csv|[branch.py](branch.py) 每條件每層一列。cost 是達 Y 最高的最低失敗數，min_cost、max_cost 是已知該層資訊下的界，末三欄為整條可判、相合的預算格數、相合的正需求數（只查 J 以上）。depthlog 的 examples 以同類第一個成員比較，不保證為整類直徑。|
|menus|[menu.py](menu.py) 逐條件的鍵、最小集合之一、各要求對應動作、只留兩端全部最佳時最大缺口。menulog 的 −1 為不可行。|
|sparselog、bench.csv|[sparse.py](sparse.py) 逐節點比對與進位核對。[bench.py](bench.py) 交替測試，有無乘積快取以 memo 標示，sparse=1 為生成點。|
|native、four|[native.py](native.py) 從實際高度重搜七組，比對前綴退路、Y 標記、時點與完整前沿。[four.py](four.py) 另測兩組，保留鍵、逐手分數陣列、全部最小集合與原搜尋輸出。|
|start、replay|[gate.py](gate.py) 從原局取歷史，另取合法延伸，保存開局至觸發的片、洞、按鍵及重播的 [標籤,三抽,結果,逐手]。逐手為 [方塊,按鍵,消行數,挖行數,Hold,普通區]。同一已見資訊要求同一動作，前綴甚至不依抽片。|

## 驗證限制

native 模式在實際高度呼叫 Stacker 判可達，仍和舊主搜索共用候選產生、剪枝與規則。gate 的 Rust 驗證器改自上一輪 verify，重播給出正向操作證據。這些是作者自行核對，沒有第三方驗證或新樣本成績。抽象模型的選單窮舉不引用遊戲搜尋。所有統計均以條件或子樹為單位，不能換算成一場 100L 能省幾手。
