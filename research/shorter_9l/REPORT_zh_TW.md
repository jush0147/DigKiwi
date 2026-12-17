# 33 題完整有限 9L 的較短解

原版為 frozen BC-4，使用正式搜尋設定。16 個新 seed 由固定字串 digkiwi/full-9l-baseline/v1/ 加上 0–15 的編號取 SHA-256 前八位元組生成，從空堆疊起算。另重播 17 個既有 BC-4 完整九列入口，依 seed 去重。所有 33 題都從九列起算；其中九題各有一至三顆不計分的共同開局。兩邊的上層堆疊、袋相位、垃圾洞排列、Hold 和預覽一致。

|題組|題數|有嚴格較短解|原版總顆數|逐題最佳已知總顆數|
|---|---:|---:|---:|---:|
|新題|16|4|228|220|
|已存入口|17|6|301|284|
|合計|33|10|529|504|

每一題的較短解都能由規則合法、每一步只讀已揭露資訊的指定方法產生。各方法先獨立打完整局，事後才比較顆數、建立解答集。依照此集選出每個 seed 的勝方會用到事後資訊，不能當單一部署策略；例如固定 visible-base 方法單獨對原版是 5 勝、17 平、11 負。原版接上確定窗口的精確尾局求解，33 題都與原版同顆數。

## 可直接查看的答案

[10 題的逐顆按鍵](shorter_answers.json) 收錄共同開局、Current、Hold、Next-5、落鎖前剩餘垃圾與操作序列。每列操作後均 hard drop 一次。[33 題索引](index.csv) 連到原版與最佳回放（路徑相對於 research 目錄），含 seed、起始前綴、第一次輸入分歧、下界與最短認證。按鍵不同未必代表落點不同。

|題名|BC-4|已找到|已證明下界|
|---|---:|---:|---:|
|fresh-04|15|13|13|
|fresh-05|19|15|13|
|fresh-11|18|17|13|
|fresh-13|14|13|12|
|formal-debt-01-base|20|14|13|
|formal-debt-03-base|31|28|14|
|validation-2-bc4|22|20|14|
|validation-3-bc4|27|23|13|
|validation-6-bc4|14|13|13|
|d-base|16|15|13|

共八題的見證長度等於已證下界。上表兩個 13 顆解為嚴格改善且已證最短；其餘六題為原版已達最短。另有 17 題沒有找到改善，最佳性仍未知。結論限於指定模擬器與每題實際方塊序列；沒有新增官方客戶端認證。

## 怎麼找，哪裡窮舉

- 除了 formal 原版，固定測試 visible-base、visible-debt，沿用合法盤面和預覽，每一步重新搜尋。debt 為既有空格評分選項。
- 從每題第一顆的 spawn 出發，對不換與先換 Hold 各自遍歷左、右、順轉、逆轉、180°、sonic drop 的可達狀態，以 hard drop 後四格位置和是否換 Hold 去重。總計 1,537 個起手，各用同一個 quick 續策走完；全部完賽並逐局驗證。quick 使用凍結 BC-4 權重、寬 12、每根最多 3，沿用 visible 模式。編號依公開盤面排序；以任一固定編號為起手的試跑不讀未來。空 Hold 的起手可預先承諾落點，這個方法沒有利用 Hold 後多揭露一顆所能帶來的額外決策優勢。
- 再讓三種固定策略（formal、visible-base、visible-debt）走到首個能從公開窗口找出清空路線的盤面，隨即照見證完賽。適用條件為非空 Hold、空 deadline、場上至多六列。依顆數從剩餘列數遍歷至六顆，在放寬幾何與模擬器可達動作圖上查找；唯有排除完整候選才標 PROVED-UNSAT。每個預算的幾何查詢與物理移動狀態各限 200 萬，超限標 UNKNOWN。所有試跑只讀目前公開觀測。
- 最後單獨做離線下界。從已完成見證的觀測還原共同實際片序；由九顆起逐一檢查能否用少於見證的預算清完。允許瞬間到達幾何落點並預知固定片序，構成合法解的超集合。若負例完整排除，即證該預算不可能；若放寬模型可行或達額度則停止，保留下界。離線片序沒有供給任何落子政策。對已改善且只差一顆、200 萬額度未判定者提高至 800 萬；formal-debt-01-base 的 13 顆仍為 UNKNOWN。

## 重現與成本

使用純 CPU，release、RUSTFLAGS=-C target-cpu=x86-64-v3、features block-stacker,zero-profile，從 repo 根目錄編譯 astra_9l 和 known_window examples。依序執行：

```sh
python3 research/shorter_9l/batch.py target/release/examples
python3 research/shorter_9l/work.py target/release/examples
python3 research/shorter_9l/catalog.py target/release/examples
```

raw 內每題的 .json 與 .result 記錄基準和各固定方法，.openings 含所有起手操作、成績與 CPU；.queries.gz 與 .lower 保存窗口查詢、離線下界與額度。所有列為最佳的解均另存完整回放。16 局新題原版共用 1,058.9 CPU 秒，33 題的兩個 visible 全局對照共用 57.7 CPU 秒，1,537 個起手的續局共用 473.2 CPU 秒。以上為分階段數字，不含重播與其他證明查詢。
