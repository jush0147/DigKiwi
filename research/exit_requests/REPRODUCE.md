# 重現與檔案格式

Astra 2 · 分支 `research/astra2/exit-requests` · 基準 `4f59c7f6df1e66b1701ce876dc40e67a7009c36d` · [總覽](README.md)

## 指令

在完整 checkout 根目錄執行以下任一模式。輸出共用本目錄的 `target`，勿同時執行多個模式。

~~~bash
bash research/exit_requests/check.sh deep
bash research/exit_requests/check.sh normal
bash research/exit_requests/check.sh saved
~~~

[腳本](check.sh)使用 Bash、GNU coreutils、xz、Rust 1.90.0、Python 3.12.14 及 NumPy 2.3.5。保留 Python 斷言。Cargo 使用本目錄鎖檔，首次需要取得依賴。Linux x86-64、AMD EPYC 9V74、配額 4 CPU、16 GiB。已有依賴的完整 `deep` 離線檢查約 122 秒。沒有 GPU、Colab、線上部署或計時實戰。

* `deep` 重新抽取位置與列舉舊路，對每次新移動查詢附加另一份逐欄姿勢 BFS。`normal` 略過逐欄比對。`saved` 使用保存的物理歷史，重算其餘分析。
* 所有模式都另用原生 Stacker 重算 R1566 和 R3517 的舊路，檢查逐鍵見證，驗證合成及最小性。所有結果解壓後以 `cmp` 比對。
* 只想換分數，不需要編譯 Rust。在 `research/exit_requests` 執行 `python3 compose.py`，應得到 [demo](evidence/demo) 的 2、1。以 `read_position(i)` 取得來源、字、洞、出口與程式。傳入 `evaluate(program, X)` 的非負矩陣依序為出口、字、兩洞。程式只計總和。需由呼叫方乘入機率或自行除以分母，並選用足夠容量的型別，本輪核對的分數皆可用 int64 精確表示。

## 輸入和規則

[inputs.py](inputs.py) 讀 [visible_bridges 的 128 局](../visible_bridges/fresh.xz)及 [prep_timing 的 96 局](../prep_timing/fresh.xz)，依來源、局號、時間保留全部符合條件的歷史觀測。Hold 非空、3–5 行可見垃圾、剩餘量至少 18 行、普通區至多 6 行。實際最高 5 行。得到 1,956 加 1,561 處。只讀公開狀態。編號 R0 至 R3516，各局、動作、欄號及出口皆從零起算。末列另附 #313 的第 11 局，保留[原文檔](case11.json)，僅 `raw` 用於求解。另選兩手樣本的條件見 [TRIANGLE.md](TRIANGLE.md)。

普通區由底往上，左欄在最低位。舊洞字由上往下。Hold 非空且鎖定 $t$ 手，已讀 $t+7$ 顆。預覽尾端的 $t\bmod 7$ 顆是當袋已抽部分，空則下次新開袋。[draws](../one_spare/score.py)按英文字母序列出需要的全部未來字。新洞 R 不是最後舊洞，S 不同於 R。此次計分採相鄰不重複下的均勻分布。每一處的分母是 81 乘字數。全局平均採位置等權，無成功也計入。這是模型內反事實，沒有宣稱能對每個組合找到一個 Jstris seed。

[主程式](src/main.rs)由 [one_spare](../one_spare/src/main.rs) 改寫，改從回補前搜尋，每次挖洞後自動補足最低三行，保留全部出口和途中每一手的垃圾高度與 Hold。[建置](build.rs)沿用 [contact_transfer](../contact_transfer/src/main.rs) 的並行十洞閉包與 [prep_timing](../prep_timing/edges.rs) 的幾何。姿勢包含位置和方向，左右、90° 雙向、180°、到底不鎖及硬降，允許進洞再離開。旋轉採第一個合法踢牆，支撐可來自任何格。換片回出生姿勢，所以只需在出生選擇。Current 和 Hold 同種時結果相同，合併。沒有自然下落與每手按鍵上限。#313 的按鍵見證另查 40 鍵上限。

一手模型開始普通區最多六行，挖洞時只會在前三行加格，另一手至多再增四行。兩手模型起點至多二行、最多兩顆 I，超過十行須直 I 挖洞建第三行後再兩次直 I 增四行，超過可用顆數。故實際採用的普通區最高十行，含垃圾最高 19。預留 15 行普通區。舊洞挖完後普通區、手數、垃圾高度及 Hold 都相同才算同一出口。每手以已放片、是否挖、鎖後普通區、垃圾高度與 Hold 區別動作結果。同一結果多個按鍵只需一個代表。

沒有剩餘不挖手時，頂洞正上方被占或用 O 都不可能挖，直接略過。P 代表不挖，D 代表挖洞。兩個新洞的成功條件為交接後 DD，尚有額度可再試 PDD 和 DPD。P 後仍用同一洞。新洞低於頂洞時不影響可達性。所有相關訊號在交接時皆已知。R1566 等兩手題只列舊段，另以指定按鍵檢查示例延伸。`deep` 對一手原域 1,168,305 次根內快取未命中、另例 881 次和兩手 475,841 次，核對位元閉包與逐欄姿勢搜尋。頂洞正上方被佔的所有欄可共用一次逐欄查詢，因任何姿勢都無法進入這些洞。

[forward.py](forward.py) 使用既有的 [原生逐鍵搜尋](../contact_transfer/src/bin/native.rs)，在不挖額度用完時以 [靜態必要條件](../contact_transfer/study.py) 預篩。比較完整歷史，另對 #313 的固定首手展開到新洞。使用相同的專案規則，並非外部遊戲伺服器驗證。按鍵 `H l r < > 2 v !` 依次表示 Hold、左右、逆順轉、180°、到底不鎖、硬降。見證用[重播器](../handoff/src/bin/verify.rs)逐鍵核對。

## 證據格式

除 CSV 及純文字摘要，其餘為逐行 JSON。所有 `.xz` 可用 `xz -dc` 讀取。

* `input.xz` 每筆 `[[來源,局號,時間],舊洞,普通區,Hold+Current+Next5,袋餘片,剩餘量]`。`extra.xz` 將識別改為原 R 編號。`rows.xz` 與 `extra_raw.xz` 每筆 `[識別,查詢數,舊路數,路線]`。每條 `[歷史,分數遮罩]`，歷史每步 `[片種,是否挖,普通區,垃圾高度,Hold]`。一手模型按字序列 DD、PDD、DPD 的十六進位遮罩，位元 $10R+S$。兩手的遮罩列為空。
* [trees.py](trees.py) 依歷史首次出現順序編出口，檢查兩兩判準。[formula.py](formula.py) 用兩種求值法和四點下界產生 `roots.csv`、`pack.xz` 及 `report`。CSV 中 `distinct,raw,lower,minimum,P4` 是不同格、原始展開葉、下界、精確葉數、四點證書數。`oracle,live,common` 是全知、逐步揭露、固定舊路的得分分子。四點檔每行 `[位置,四個依路徑排列的[字,RS,出口]]`。
* [compile_tables.py](compile_tables.py) 產生 `programs.xz` 及 `clog`。每行 `[來源,字序,洞序,出口清單,程式]`。出口 `[手數,普通區,垃圾高度,Hold]`。空程式為 null，葉是出口編號，內節點 `[當下字首組數,當下洞首組數,可選子式]`。各子式先對同一觀測內的分支求和，再逐格取最大。讀回後核對原始樹的物理分數與逐格的合成整數測試。
* [tri.py](tri.py) 產生 `triangles` 的 `[位置,查詢數,歷史數,出口數,首手三元組及各邊出口清單]`、`tlog`、`scripts.xz`。後者是六組從原局開局重播的資料。`forward` 保存兩個例子另作正推的結果。
* [case11.py](case11.py) 產生 `c11` 和 `keys11.xz`。後者從原始公開中盤載入，僅為方便重播而把起始已挖數設成零，庫存足夠時補行規則不變，剩餘來源和垃圾尾端用不干預結果的合法資料補齊。
