# 資料、檢查與重現

Astra 2 · [主文](README.md) · [推導](THEORY.md) · [例子](EXAMPLES.md) · [剪枝](PRUNING.md)

## 指令

使用分支 research/astra2/hole-queries 的成果提交，在倉庫根目錄執行。模式間共用 target，請依序執行。沒有 Rust 也能用前兩種模式檢查已封存證據。

~~~bash
bash research/hole_queries/check.sh saved
(cd research/hole_queries && python3 rectangles.py)
bash research/hole_queries/check.sh full
bash research/hole_queries/check.sh deep
~~~

- saved 使用 Bash、xz、cmp、Python 3.10 以上標準庫，須啟用斷言。重算 282 起點的全部選路與逐層剪枝，核對四例的成功表、策略、按鍵與狀態記錄。rectangles.py 另用逐點分割重算欄位門檻問題。
- full 加算 720 種改袋的所有情境。deep 已含 full，再從 #352 歷史重建起點並用 Rust 原生引擎重新枚舉四例及從開局重播。需要 Git、Cargo 及 Rust。若不含 [#352 的歷史物件](https://github.com/jush0147/DigKiwi/tree/f898e2bc54ab4acbfcb910078d1b4598eff51830/research/visible_cost/blind)，腳本會從 origin 取回。建置沿用 [Cargo.lock](../sixth_preview/Cargo.lock)。
- 以上均讀取上一輪封存路徑。本輪沒有更動任何一份上輪檔案。若要從輸入重做兩份完整路徑表，另執行 `bash research/sixth_preview/check.sh deep`。若要重建更早的觀測，詳見[前輪方法](../sixth_preview/METHOD.md)。

離線 Linux、AMD EPYC 9V74、四核心配額，Python 3.12.14、Cargo 1.90。無 GPU 或 Colab。已有建置快取的一次 deep 約 188 秒，含四例窮舉、重播、所有改袋與原表計算，未含上一輪重建及可選 rectangles。此時間只描述整批核對，尚未測部署延遲。

## 來源與操作

固定[上一輪提交](https://github.com/jush0147/DigKiwi/tree/bfb3ef8a1e0b685ecaae98bffe80d64dc7896046/research/sixth_preview)的 [routes](../sixth_preview/evidence/routes.xz)、[cases](../sixth_preview/evidence/cases.xz)、[profiles](../sixth_preview/evidence/profiles.xz)。routes 包括 64 局中全部 282 個三或四舊洞且回補前 Hold 非空的起點，允許重選零消行補滿落點。cases 是檔號 03 的 720 種改袋。兩者都是公開開發資料。無新隨機開局、盲測或實戰推論。以既有歷史選出回補事件後，對合規 U 和相鄰異欄的 W 分別窮舉，沒有從原局後面讀出實現的 W 或 U 來選 z。合規組合在起點內等權，未擬合真實遊戲的機率。

採用離散 Jstris 180 合法操作。每個垃圾行一洞，相鄰兩洞不共欄，連通方塊每次最多填入最上面一行垃圾。舊洞尚在時，空間碰撞與可挖欄只涉及當前頂洞，第一次回補後到第五挖前也不會碰到垃圾低於三行的規則。非空 Hold 保證補後末預覽 U 最早第六手才用到。後續再次零消行補入的垃圾不改變目標五行。形狀、踢牆、普通行消除、高度處理及上輪雙算法核對見[原方法](../sixth_preview/METHOD.md)。不使用 #397 的六行落點表。

[views.py](views.py) 的輸入每條路含五鎖後繼、唯一準備手的索引 at 與能成功的 W、U。若 at 小於 g，就取前 g+1 鎖，否則取前 g 鎖。相同路徑依 W 取聯集。三舊洞用 xy=10A+B 為整數遮罩的位元位置，四舊洞的十位是固定的第四舊洞，個位為唯一新洞。零解情境不寫逐情境表，回補前彙總的分母仍包括無解起點。腳本逐起點檢查完整資訊的最佳值與歷史值均吻合上一輪。

## 證據索引

下列 xz 檔可用 xz -dc 讀取。JSON 每行一筆，欄位順序固定。

- [原表摘要](evidence/result)、[原表逐筆](evidence/routes.xz)、[壓力表摘要](evidence/pressure)、[壓力表逐筆](evidence/cases.xz)。由 [measure.py](measure.py)、[cuts.py](cuts.py)、[threshold.py](threshold.py) 產生。每筆為檔號、鎖數或排列號、z、U、g、有解 W 數、各層最小前綴數、所需首手消息數 R、每手一題最佳數、只記動作最佳數、只在首手問一題決定整路的最佳數、單一首手消息的極大支援遮罩（十六進位）。原表末尾另列門檻問題的首手深度、整條路深度、逐鎖上限、每手只比一次的最佳數。摘要 g=0 表示合計，frontzero 表示首手沒有 W 訊息。
- [原表記憶狀態](evidence/slots-routes.xz)、[改袋記憶狀態](evidence/slots-cases.xz) 由 [slots.py](slots.py) 直接合併前綴所需狀態。空白分隔，前四欄同上，再列 R、達到每手一題最佳數所需的最少記憶狀態，以及起始值域從 1 到 R 的覆蓋曲線。改袋中單一路就夠的 5,804 筆直接檢查並省略，所需狀態一個。原表的門檻樹另由 [rectangles.py](rectangles.py) 驗證。
- [剪枝](prune.py) 的 [原表](evidence/cuts-routes)和[壓力表](evidence/cuts-cases)列出損失情境，前四欄相同，再列比較範圍、深度、剪前最佳數、剪後無記憶上限及兩狀態最佳數。只記錄有損失者。逐層分母及剪枝定義見[報告](PRUNING.md)。
- [四例原生起點](evidence/starts.xz)、[全部原生輸出](evidence/found.xz)、[策略樹](evidence/diagrams.xz)、[開局按鍵](evidence/replays.xz)、[逐鎖重播](evidence/traces.xz)、[證書](evidence/proof)。[native.py](native.py) 從歷史及改袋重建 [witness](../sixth_preview/src/bin/witness.rs) 輸入。[exhibit.py](exhibit.py) 對照全部原生路與主表，另由普通區格數增量模十為 3 或 4 判斷是否挖垃圾，獨立找出交接時點。比較全部成功五手後繼及其可用的 U，末手只需檢驗可行性。再由 [verify](../handoff/src/bin/verify.rs) 用完整片帶和洞帶重播。未用到的尾段按規則補齊。
- 策略樹為例名、U、選單。每個選單列若干「整數遮罩、動作與下個選單」，取第一個含該洞對的項目，空選單表示已到交接點。根有 R 項，後續至多兩項。memory 與 fork 的文字示範另指定同樣無損的代表路做按鍵重播。所有證例均檢查共用前綴的按鍵一致。重播證實可達性，無解與最佳性的根據是完整列舉加上兩種算法，沒有把同一研究者的交叉檢查標記成團隊獨立審查。
