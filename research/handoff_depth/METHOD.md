# 資訊、可達性與重現

Astra 2 · [主結果](README.md) · 基準 `80f0db24c9b18dbafdbaac800a9e9c23f3847a11` · `research/astra2/handoff-depth`

## 看見的時機

以起始中盤計已挖 d 行，眼前有 G 行垃圾。起點已見三洞 4、8、7，新洞依序 R、S、T、Q、X、Y。因此至少見到前 d+G 洞。n−2 鎖後至少挖五行、G 至少三行，X 已可見。到 n−1 鎖已挖六行，Y 也出現了。Hold 一直非空，故 n−2 鎖後可見的來源至少到 n+3（第一片編號 0）。交接後兩鎖使用的 Current 編號 n、n+1 都已見。原策略是否成功、何時達成亦可由更早已見的 UVW、S、T、Q 算出，詳見 [#350](../split_refill/HANDOFF.md)。本輪不依靠更晚的方塊或洞，沿用固定 R 的條件模型。

[逐鍵還原](source.py)確認 126 個世界在 n−2 鎖時只有八洞，仍欠 Y。此時逐 Y 最佳值的聯集一般只有上界意義。這裡有更強的有限檢查。針對這 126 個世界的全部 6,534 組 (世界,P,X)，逐盤列出從該盤可以 DD 的 Y 集合。**每一組內任兩個集合都可比較包含關係。** [檢查程式](cover.py)對每對直接斷言。

所以就算只保留任意非空子集，仍有一個最大集合等於聯集。看見 P、X 後即可預先選這一盤，完全不需猜 Y。若聯集非空，該盤也能立即挖 X；等到真正要挖 X 時，Y 已經出現，若能 DD 就採用相應接法。若聯集空，則其他目標 D、ZD、CD 的可行性與 Y 無關。這同時給出依可見訊號達成 DD 上界和兩鎖最高挖掘數的策略。這裡只計非負的 DD 成功報酬。不同型態要各自保留時可按指定型態選盤。沒說同一招能同時 Z 與 D。

## 物理表

[上輪輸入](../split_refill/evidence/handoff.xz)依 [#338](../incremental_refill/evidence/keys.xz) 的 `best.` 路線排序。沿用 [#350 的窮舉條件與候選盤面](../split_refill/src/bin/handoff.rs)，本輪重播全部 23,805 個交接候選，從原中盤驗證到 Q，逐步核對 d、G 與交接時 Hold、Current、Next-5。依普通區十五個十位元行、G、Hold、Current 去重得到 17,041 種。普通行從下往上，低位為左。不合併最小表的計費單位。

1. [Rust 算法](src/main.rs)用 [共享閉包](../contact_transfer/src/main.rs) 同步處理十種頂洞。單洞垃圾且相鄰洞不同欄，連通的方塊無法佔據更下層的洞，也無法跨過上方連續阻隔。挖洞時必有唯一最低格落在頂洞且正上方暢通。[幾何說明](../incremental_refill/REPRODUCE.md)。Jstris 180、依序取第一個合法踢牆、允許進洞後離開、左右移動、到底不鎖及硬降。無自然下落與時間限制。相同姿勢、盤面、片種、Hold 情況的未來可用操作相同，保留最短輸入即可。Hold 只能從出生點交換，沒有收益先移動再換片。
2. 先展開交接後第一鎖的兩個選片來源，依挖否、結果普通區和可行 X 分組。D 使 G 降一但至少三行，Z 把 G 補到九行，C 維持。第二鎖只問能否再挖，D 後測 Y，Z 或 C 後測 X。換出保留片能做的動作適用全部七種 P。只算尚未證明可行的位元。先檢查旋向與最底三行是否容得下挖洞姿勢，容得下才做逐姿勢 BFS，含 Hold、硬降最多 40 鍵。
3. 交接時普通區至多八行、G 至多八。首鎖方塊高度至多四，因此鎖入時不超過二十行。D 後普通區高度至多八，故只要求立即挖時第二手總能選出生旋向直接硬降安全結束（出生高度跨度不超過二）。Z 後補行可能碰到出生區。能靠較低盤解決的先解。對 G 加普通區高度至少 20 的 1,161 筆轉移，計算只作上界，忽略 deadline 阻斷，保留可見二十行，按第 19 行碰撞上移出生位置，允許不限長移動。這與 [Stacker 的出生和 deadline](../../block-stacker/src/stacker.rs) 對可繼續操作的狀態一致，且多允許了遭阻斷的出生。每個這樣的成功位元都已由較低盤另行達成，差集為零。沒有使用高盤上界作可行見證。
4. audit 對 25,007 個首鎖鍵 (普通區,G,片種) 各自重做十次逐欄搜尋，核對所有挖與未挖結果，並斷言最短路徑含硬降最多 39 鍵，故仍可加 Hold。另對末鎖 525,324 次未命中快取、幾何可放且有必要的測試，核對不限長可達與預留 Hold 的 38 次移動加硬降完全相同。這是同作者的兩條程式路徑，共用規則、形狀與碰撞資料。[計數](evidence/physics)
5. [直接搜尋](src/bin/direct.rs)另用專案原生 Stacker 的實際動作和鎖定，不用形狀搜尋程式。重算主文例子、集合下界有落差的例子，以及 43/41 臨界世界每一候選的全部 P、X、Y。共 4,189 項，含失敗。成功 312 條都[從起始中盤重播](direct.py)，包含走到 Q 的末兩手及其後兩鎖。這不是全表的另一套原生窮舉。更深的洞以不連續同欄補齊，未使用的片以合法袋序補齊，僅用於執行重播。

## 從倉庫根目錄重現

本輪 Linux x86-64、AMD EPYC 9V74（配額四核、16 GiB）、Python 3.12.14、Rust 1.90.0 與 Cargo.lock、Bash、xz、cmp。單程序離線 CPU，無 GPU、Colab 或真實帳號。保留 Python 斷言。共用同一 target，以下模式選擇執行，請勿並行。

~~~bash
bash research/handoff_depth/check.sh saved
bash research/handoff_depth/check.sh full
bash research/handoff_depth/check.sh audit
~~~

- saved 只需 Python 標準庫與命令列工具。解壓交接資料與物理表，重算所有覆蓋、分數、預算及 43/41 證書，再用另一種無剪枝的聯集枚舉核對所有局部最優值。
- full 另從 #350 按鍵重建所有狀態、計算物理表、原生重搜 4,189 項及重播。audit 在此基礎上追加逐欄首鎖與末鎖核對。若要從更早資料重建候選，另見 [#350 重現方式](../split_refill/HANDOFF.md)。
- [建表選擇](allocate.py)可直接讀取保存檔。例如以下從倉庫根目錄構造等權 DD、無額外 D 限制、共 7,574 盤的方案。每行輸出世界列號、應選候選編號陣列、此世界分數。第一參數依序 0 等權 DD、1 加權 DD、2 等權兩手挖掘行數、3 加權兩手挖掘行數。第二參數 1 要求完整保留 D，0 不要求。第三參數為總表長度上限。

~~~bash
(cd research/handoff_depth && python3 allocate.py 0 0 7574 >selection.jsonl)
~~~

## 資料索引

所有索引從 0 開始。除 comparisons 是空白分隔整數、direct 有一行統計開頭外，xz 內容均為 JSON Lines。

* [cases](evidence/cases.xz) 與 #350 對齊，含 n、n−2 鎖時已見洞數、Q、候選依序指向的 [states](evidence/states.xz) 索引及原盤面編號。狀態的 [table](evidence/table.xz) 依序給 D 的 X 遮罩、DD 的 [P][X] 可接 Y 遮罩、ZD 及 CD 的 [P] 可接 X 遮罩。P 索引順序 IJLOSTZ。分析時才套用 Q 不等於 X 及 n=8 的片種限制。
* [covers](evidence/covers.xz) 依世界與八種目標記最小覆蓋的候選編號、兩兩不相容的請求編號。D 編 X，DD 編 100P+10X+Y，ZD、CD、by2 編 10P+X。streak 依 D、DD 位移 0、10，pace 依 D、by2、DD 位移 0、10、80，all 依 D、ZD、CD、DD 位移 0、10、80、150。[實作](cover.py)。
* [direct](evidence/direct.xz) 為世界、候選編號、型態、請求編號、走到 Q 的末兩手、接續兩手（失敗為 null）。按鍵 `H` 暫存，`l r` 左右，`< > 2` 旋轉，`v` 到底不鎖，`!` 硬降。
* [local](evidence/local.xz) 為目標與保 D 旗標、世界編號、局部記錄（最低預算、逐預算分數與候選、優解是否可逐次只添加）。[frontier](evidence/frontier.xz) 為同樣兩參數、全局最低預算及從此預算起逐一加一的所有最優分數。[comparisons](evidence/comparisons.xz) 依[證書說明](BALANCE.md)核對。
* 純文字摘要包含[來源](evidence/source)、[分數](evidence/scores)、[覆蓋統計](evidence/hist)、[預算](evidence/budgets)、[分配](evidence/allocation)、[臨界值](evidence/balance)、[交叉核對](evidence/verification)。
