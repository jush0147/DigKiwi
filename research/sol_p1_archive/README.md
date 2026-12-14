# Sol P1 結案索引

**封存，未晉級 P2。** 停止有限八手損失定位、舊例追加及共同面板擴樣。開發與驗證來源均已使用。資料供重現與迴歸檢查，後續不能再當未見測試集。[下一個獨立提案](NEXT.md)尚未執行。

## 共同結論及限制

唯一面板有 24 個開發來源及 24 個封存驗證來源。三方共用同一批，不能相加。以下只計驗證組。固定各引擎實際首手後，A 允許最佳合法續局，B 再固定該引擎見到首次揭露後的第二手。比較 A 下界是否嚴格大於 B 上界。局內事件依各自條件支援加權，來源分母保持 24。

|驗證層|來源|兩揭露事件|自由八手有解的來源|Nine 第二手確證損失|BC-4 第二手確證損失|
|---|---:|---:|---:|---:|---:|
|失去紀錄預算的真尾局|12|252|7|1|0|
|仍有預算的中盤，停止補行投影|12|224|2|0|0|

- **中盤只有 val-02、val-06 有有限成功機會**，分別為 4/6、4/12。其餘十題連自由首手的有限上界也為零。0/12 包含這十題，能實際辨識損失的只有兩題。沒有比較兩套完整 residual policy 在真實補行下走完 100L 的成績。政策競爭與完整 9L 能力遷移仍是開放問題。
- **val-11 是唯一異常來源**，已用 183 顆、餘 5 列，w=−27。Astra 與 Sol 測 Nine，A 為 [20,22]/30，B 為 13/30。七件確證損失中的五件涉及候選篩選，兩件涉及加權評分。Neon 測 BC-4，首手已把上界壓至 0/30。Sol 自由政策至少達 20/30。不同首手限制可在不同決策層丟失機會。兩種定位只算同一來源，未達至少三個獨立驗證來源的門檻。
- **dev-04 的三種問題須分開。** 有限任務中 Nine 為 4/42→1/42，BC-4 為 4/42→2/42。Sol 沿原政策在 9/3 補行下重播，只證明清原列的兩個下界。Neon 在 L、T 揭露後固定不同第二手，共用 Beam-24 續挖，16 個配對未來下挖 6、10 列的平均均偏好原手。這個反轉限制了有限指標的解讀，仍沒有比較兩套完整續局政策。三者都未估計 161 成功率，也未完成官方客戶端認證。

## 固定版本

|工作|不可變入口|保留內容|
|---|---|---|
|Sol 舊案|[5d54654](https://github.com/jush0147/DigKiwi/blob/5d54654e3bb0908e1baf78297bfe09ddadd5831d/research/sol_p1/REPORT.md)|資訊相容性、全成功門檻、2/7→4/7 與補行反轉|
|Sol 跨分支|[79eae31](https://github.com/jush0147/DigKiwi/blob/79eae31e6473e94a577dca178d61ff9b07e4d1bc/research/sol_exchange/REPORT.md)|固定片序證書與條件樹，8/20→13/20 閉合|
|共同面板|[082eacb](https://github.com/jush0147/DigKiwi/tree/082eacb777798609345c65c225ea1030fdbd1e2e/research/p1_shared)|來源、造局、入口規約與切分|
|Sol 凍結|[4ea589f](https://github.com/jush0147/DigKiwi/blob/4ea589fda2abcd46630012ccfddcf6699d08a851/research/sol_natural/PLAN.md)|開封前診斷方法及停止條件|
|Neon 結案|[17ffdd6](https://github.com/jush0147/DigKiwi/blob/17ffdd6c13d6ca008307329ca08742cf2642267b/research/p1_shared/NEON_P1_FINAL_VAL_REPORT.md)|BC-4 與補行續挖對照|
|Astra 結案|[80f483d](https://github.com/jush0147/DigKiwi/blob/80f483d2516023b05961a4fa34be71465d04ec0a/research/nine/p1/cross/validation/README.md)|Nine 的短名單與評分追蹤|
|Sol 結案|[3059c80](https://github.com/jush0147/DigKiwi/tree/3059c804181bd369c5e15da132fa946112adf61f/research/sol_natural)|獨立 checker、完整條件政策與界限、失敗回退、CPU 及重現指令|

## 歸檔檢查

[逐題對照](validation.csv)對齊來源、n、r、w、g 及分母 D。F/FU 為自由政策下上界。Nine A/AU、B/BU 在兩份表逐題一致。BC-4 欄照錄 Neon，保留 val-15 的首手原始下界 4，受限兩手的成功樹已可將它抬到 5。所有界限均為分子。各工具的逐世界 UNKNOWN 受算力與查詢方式影響，保留各自原表，不作跨表投票。

[索引程式](index.py)從 Git 物件讀取固定版本，核對[144 個檔案的 SHA-256](objects.sha256)與逐題表。含 Sol 結案版本三個目錄及規則檔、共同面板及兩方驗證資料，完整依賴歷史仍由上述 Git 提交定位。取得三分支歷史後從倉庫根目錄執行 `python3 research/sol_p1_archive/index.py`。本輪只檢查存檔及報表一致性，沒有新增搜尋、重跑案例或重新認證別支引擎。
