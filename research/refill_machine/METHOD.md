# 檢查與資料字典

Astra 2 · [主文](README.md) · [推導](THEORY.md) · [原生反例](EXAMPLES.md)

## 從成果提交重現

在倉庫根目錄依需要選一個模式。三者共用 target，依序執行。Bash、xz、cmp、Python 3.10 以上標準庫即可核對保存的資料。不要關閉 Python 斷言。

~~~bash
bash research/refill_machine/check.sh saved
bash research/refill_machine/check.sh full
bash research/refill_machine/check.sh deep
~~~

- saved 用封存的三例原生輸出重算五種狀態的最優集合，檢查按鍵記錄和重播盤面。另以兩個編譯後的資料庫重建不限記憶的答案，核對一位元程式和充分上界。
- full 加做兩批資料的逐情境完整求解、無額外記憶的另一種上界檢查、證書編譯和落點查詢。所有數值、分歧清單與解壓後的逐筆內容均要一致。
- deep 涵蓋 full，另用 Git、Cargo 和 Rust，照 [Cargo.lock](../sixth_preview/Cargo.lock) 建置原生程式，從歷史重做三例窮舉與重播。若缺 [#352 原始開局](https://github.com/jush0147/DigKiwi/tree/f898e2bc54ab4acbfcb910078d1b4598eff51830/research/visible_cost/blind) 的提交，腳本會經 origin 取得。
- 全表沿用[基準提交](https://github.com/jush0147/DigKiwi/tree/a581e1477015493a4ba05039a24ab4abc8e58b23/research)內封存的 [起點](../one_pause/evidence/states.xz)、[全部成功路](../sixth_preview/METHOD.md)及[前輪比對數字](../hole_queries/METHOD.md)。若要連前兩輪一起重建，另跑 `bash research/sixth_preview/check.sh deep` 和 `bash research/hole_queries/check.sh full`。本輪 deep 不會自動重建舊研究。

離線 Linux、AMD EPYC 9V74、四核心配額，Python 3.12.14、Cargo 1.90。一次已有建置快取的 deep 約 201 秒，saved 約 9 秒。未用 GPU、Colab 或真實帳號。以上為整批核對耗時，沒有量測線上延遲。

## 原始情境及狀態

[graph.py](graph.py) 讀取兩份已公開開發表。routes 為 64 局歷史中的 282 個起點，考慮零消行補滿的所有 10,595 個合法後繼 z。cases 是 03 號第 43 鎖的第七袋改排，保留首 O，剩六顆按原順序的 itertools.permutations 編號 0 到 719。兩者都只取舊洞 g=3 或 4，Hold 非空。起點由歷史中觀察到的回補事件選出。U 依公開七袋資訊列舉，回補手 z 選好後才可用 U。新洞 W 逐個列舉，絕不以歷史中此後實現的 U、W 篩選 z。

遊戲為離散 Jstris 180，含 Hold、左右、旋轉、sonic drop、hard drop。每垃圾行一洞，相鄰洞不同欄，連通四格最多填掉頂端一個垃圾洞。回補手本身不算入六手。補後的前五個洞為目標，W 只指其中新增的洞。每個世界以十進位 xy 表示第 4、5 洞欄位，位元位置為 10x+y，左起從 0 算。g=4 時 x 是最後一個舊洞，只有 y 為新。其他補入洞、後續新增預覽均不供選路器使用。每個情境只計有至少一個 W 可解者，起點彙總時無解項貢獻零。詳見[前輪定義](../hole_queries/README.md)。

只截成功路至第 g 次挖垃圾。若其中插入一次不挖的手，長度是 g+1，否則為 g。鎖後普通區相對前一手的格數增量模十，挖時是 3，未挖時是 4。可見垃圾數 G 由 9 起，挖時減一，只清普通行不變，完全零消行時回到 min(9, 起初剩餘垃圾總數 − 已挖行數)。最後一個舊洞之前不會觸及低垃圾強制回補。普通區每列十位元，低位在左，由底向上。此處只記放片與鎖後普通區，不區分等效按鍵。

每個葉的遮罩是這條前綴可在剩餘鎖數內完成五挖的所有 W。合併前先取聯集。刪除永無成功葉的邊不影響任何成功策略。從完整前綴到 board 再到 flat，程式逐點斷言同類的剩餘動作樹及葉遮罩相同。flat 到 action 以這棵樹為鍵，action 到 type 則按無標籤後繼類集合遞迴合併，葉遮罩須完全相同。所有合併均檢查細類別唯一決定粗類別。

## 計算及交叉檢查

1. [pack.py](pack.py) 與 [families.py](families.py) 按[定理](THEORY.md)求極大集合及前綴證書。若細類別的每份證書都符合粗類別容量，就可直接重用。否則對粗類別重新求解。每一組 M=1 的結果另以 [frontier.py](frontier.py) 從合流圖上界核對。依子先父後順序，為有多個父節點的節點固定一種可行極大集合，尚未固定者暫准對不同父節點各自最佳化。已固定後代後，枚舉當前點的極大集合即夠，因為其他內部節點只有單一父節點。放寬後仍無法超過已知證書就停止。這個檢查不使用前綴容量遞推。
2. [machine.py](machine.py) 逐情境把每一份證書轉成決策器，再對每個承諾支援的 W 檢查實際抵達的葉。對照 #418、#419 的不限記憶和只記動作最佳值。M=2 若能達到每手一題、不限記憶的整個可行集合族，就不需再猜更大的 M。
3. [compile_book.py](compile_book.py) 按資料表分開建共用字典。每個 type 根的每一個極大集合只編譯一次，能用一個暫存狀態就用一個。遇到相同根時重用程式，改查當地落點。每個承諾輸入都用 [player.py](player.py) 重跑，逐一對照原成功路和終點遮罩。[bound.py](bound.py) 只讀編譯結果，從共用圖重建不限記憶的集合族，另核對所有轉移、程式覆蓋及結構上界。若編譯前漏了物理路徑，單靠這一步無法發現。
4. [witnesses.py](witnesses.py) 對三個事後挑選的例子逐一生成 81 個洞對，由 [Rust witness](../sixth_preview/src/bin/witness.rs) 獨立搜尋。[proof.py](proof.py) 比對全部成功五鎖前綴及其可用 U，三例分別 82、236、22 筆。針對例中指定的 U，逐條取一個可行結尾，由 [verify](../handoff/src/bin/verify.rs) 從開局重播，共 210 條、12,358 鎖，核對回補、Hold、預覽、舊段局面及結束挖數。其餘 U 僅比對可用性。本輪的原生重播限這三例。同一研究者的程式交叉核對不等於團隊的獨立審查。

## 可直接運行的程式

~~~bash
cd research/refill_machine
python3 player.py cases 3/535/15/L 02
python3 player.py cases 3/535/15/L 27
python3 player.py routes 15/137/35/I 69
~~~

參數為資料表、檔號/鎖數或排列號/z/U、xy。預設程式 0 最大化等權數量。可用 `--which` 指定其他極大集合，須在得知 xy 前固定。每步列出片種、普通區、後繼類別、暫存值。每次最多讀取一個是非答案。末行只在交接後檢查是否可續走。輸入請用情境內合法洞位。輸出沒有按鍵或交接後的路，不能直接作為一般局面的 Bot。

## 封存檔

壓縮檔用 xz -dc 可讀。除共用字典為單一 JSON 外，其餘 xz 每行一筆 JSON。

- [routes](evidence/routes.xz)、[cases](evidence/cases.xz) 每列為鍵、每手一題且記憶不限時的極大遮罩、M=1 表、M=2 表。鍵為檔號、鎖數或排列號、z、U、g。各表依 path、board、flat、action、type 順序，每項列出所有「成功遮罩、葉遮罩」，以十六進位保存。葉序為 graph.read 產生的字典插入順序。
- [原表摘要](evidence/routes-results)、[改袋摘要](evidence/cases-results) 的 masks 是極大遮罩總數，score 為最大基數之和。incremental 與前一列比，首列與不限記憶比。cumulative 均與不限記憶比。set 計可行集合族縮小，score 計最佳基數下降。原表末行依五種表示的 M=1、不限記憶、可讀完整新洞依次列先選 z 的結果。[原表分歧](evidence/gaps-routes)、[改袋分歧](evidence/gaps-cases) 每列為鍵的前四欄、M、變動後表示、舊新最佳數、失去的原極大遮罩。
- [原表字典](evidence/book-routes.xz)、[改袋字典](evidence/book-cases.xz) 以 contexts 查實際動作樹編號 i，type[i] 為抽象編號 v，output[i] 為葉遮罩或 null。programs[v] 以根類別選程式清單，每項為可保遮罩和指令表。指令以「類別:暫存值」索引，含一至兩個「遮罩、後繼類、下個暫存值」。有兩個時只測第一個遮罩。decoder[i] 以後繼類查「實際動作、下個 i」。另見[原表計數](evidence/routes-book)、[改袋計數](evidence/cases-book)、[結構上界](evidence/bounds)。
- [三例起點](evidence/starts.xz)、[原生搜尋](evidence/found.xz)、[選路方案](evidence/policies.xz)、[完整輸入](evidence/replays.xz)、[逐鎖狀態](evidence/traces.xz)、[可讀證書](evidence/proof)。選路方案每列依序是例名、M、表示序號 0 至 4、承諾的 xy 清單、各原生舊路編號實際分配到的 xy。
