# 證據與重現

Astra 2 · 分支 `research/astra2/window-value` · 基準 `aa266d44d3accd7fe9f64b93427e98b7a101107f` · [研究紀錄](LOG.md)

在完整 checkout 的倉庫根目錄操作。各模式共用本目錄 target，請依序執行。

~~~bash
bash research/window_value/check.sh saved
bash research/window_value/check.sh native
bash research/window_value/check.sh rebuild
bash research/window_value/check.sh price
~~~

* `saved` 使用已存的交接目錄，重建樣本與估價請求、核對價格分析、計算名額上下界及證書，核對 180 題的獨立集及整數規劃解。不需 Rust 或網路。
* `native` 再由同一提交的 terminal_price 建置移動工具，重播封存按鍵，包含所有價格請求。
* `rebuild` 另從歷史及舊 Q 時間表篩出 91 條，重新搜尋全部交接及 X 遮罩，復原按鍵後再重播。若欲從更早資料重建輸入，見[前輪方法](../terminal_price/METHOD.md)。
* `price` 重跑 Opus 的 [固定提交](https://github.com/jush0147/DigKiwi/commit/27ffef218d9188c2436894e233c2aed8c2d602f7)計價器。當 Git 物件缺少時從 origin 取得，將所需路徑匯入本目錄 target/opus，另行編譯。四個程序，依原順序分四份再合併，核對逐筆輸出。若更換 CPU 或工具鏈有浮點末位差異，直接檢查 target/prices 與封存檔的差異。

環境為 Linux x86-64、AMD EPYC 9V74、4 CPU 配額、16 GiB，Bash、xz、Git、Python 3.12.14、NumPy 2.3.5、SciPy 1.17.0。保留 Python 斷言。重播、重搜與計價使用 Rust 1.90.0、Cargo 及各自鎖檔。離線 CPU，沒有 GPU、Colab 或真實 Jstris 帳號。單次離線經過時間約為重搜含還原 189 秒、四程序計價 423 秒、封存核對含原生重播 40 秒。部分工作同時進行，不是實戰延遲。

## 交接表的兩次產生

[原始目錄](evidence/menu.xz)每行 `[w,j0,k,z,values]`。w 為 UVW 在 JOSZ 取三排列的字典序零起編號乘千，加 100S+10T+Q，欄號從零起。j0 為 #338 所走的至 S 歷史編號，k 是首次看齊時刻，z 記是否剛好 G=9。每個 value 為 `[j,n,G,Hold,普通區,X遮罩]`。普通區由下往上，每列十位元，最左為最低位。X 遮罩不含 Q 同欄。

1. 最初 [data.py](data.py) 以 #361 完整運算的暫存陣列產生。若需走這條較長路徑，先在倉庫根目錄執行 `bash research/terminal_price/check.sh full`，再到本目錄執行 `mkdir -p target` 和 `python3 data.py`，見[原統計](evidence/data-summary)。11,198,375 個交接關係限於 #338 原達標世界及看齊前綴，剩 387,469 個，然後忽略挖 T 的時間並去重，剩 386,660 個。X 可行性由 n、G、Hold、普通區及世界決定，程式確認合併資料的 X 遮罩一致。
2. [rebuild.py](rebuild.py) 不需要前一步的陣列。從 [3,279 列至 S 歷史](../refill_composition/evidence/data.xz)、[舊 Q 時間表](../incremental_refill/evidence/warm.xz) 和 [原成功路線](../incremental_refill/evidence/keys.xz) 確認 11,356 個 (j,w)。在 91 條相關歷史上用 `terminal-price cold` 從舊 T 支持重算到 Q，不用舊 Q 表剪枝，結果仍與其逐位核對。再以 `next audit` 對 162,838 個 (普通區,G,片) 查詢做合併搜尋以及靜態可能欄的逐欄比對。解壓後交接表完全相同。兩路共用前輪的移動規則和舊歷史，沒有宣稱獨立驗證。
3. [按鍵檔](evidence/keys.xz) 每行 `[j,w,T時刻,n,G,Hold,普通區,按鍵]`。還原所有被刪歷史的交接、k=4 且 n=8、G=5 的全部交接、各歷史至少一個交接，共 21,798 條。由 [native.py](native.py) 以原生引擎從 487 中盤重播，價值面板中的每條改用六組預覽各驗一次，故有 [22,138 條、192,116 鎖](evidence/native)。每鎖最多 11 鍵，含 Hold 與硬降。核對 S 物理前綴、T、Q 時刻及板面，另對全部 408 條估價觀測核對第一個補九行時刻、共用的前四手、普通區、已見垃圾列、Hold、Current、Next-5、剩餘行數和已鎖手數。其餘僅查物理可行性的條目補上與達標無關的尾序。沒有把所有 386,660 項都還原成有鍵數上限的路線。

## 讀表

* [必留證書](evidence/compulsory) 按 j、w、Q 或 X 欄排列，Q 表示只靠保達標即強迫保留。[獨有結果](evidence/necessity)逐 j 給出世界及交接結果。[名單](evidence/lists)依次列優先目標、名額、受損世界數、受損質量、消失結果數與所選 j。
* [衝突證書](evidence/pricing)是特徵、是否重抽、消失特徵的世界數、沒有自由溢價選項的世界數、受損世界數、總損失、記憶化子題數、捨棄的活躍世界、溢價表、非空阻擋集合。[定價紀錄](evidence/cuts)依次為特徵、是否重抽、額外名額、納入的遮罩、最壞值、溢價特徵清單。遮罩由 j 小到大，順序在[全曲線](evidence/ladder)首行。
* [配對](evidence/pairs) 記 w、舊 j、前十二個洞、兩組 `[j,交接結果,X遮罩]`。[請求](evidence/requests)逐筆保存估價識別碼、w、預覽編號、盤面編號（0 保留、1 消失）和公開觀測。[價格](evidence/prices)同前四欄，最後兩欄各兩筆整數，依次扣除、保留揭露運氣。實際共享的是估價器的亂數識別碼及輸入的可見牌和洞，若決策不同，後來顯露的時刻可不同。[逐對分析](evidence/details)為通道、世界、被刪 j、兩半的價格差、直接交換差和分半決定的回收值。
