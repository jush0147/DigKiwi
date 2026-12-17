# 正式 BC-4 的實際走法與完整 9L 比較

沿用已公開的開發題和驗收回放做事後分析。全部均為模擬器有限 9L。原版答案見 ../paired_training/dev/ 及 ../paired_training/final/ 內的 base 檔。每個動作串結束後 hard drop。

- original-pairs.json 逐題核對 200 題正式 BC-4 與 1,000 筆版從開局各自玩到清完的來源序列、7-bag 和逐顆回放。兩邊共同揭露的來源片種每一顆一致。先完賽或使用空 Hold 可造成揭露長度不同。74 題出現不同盤面或手牌，記錄首次分歧時的實際兩手及雙方後續全路線。13 題省顆、167 平、20 題多用。這是上一輪的同一批結果。
- forks.json 從 12 題開發局原版實際走到的每個局面，讓輕量搜尋接手到清完。41 個當下落點或手牌有變化的接手點，對正式原路線 2 勝、17 平、22 負。control_route 為照走原版當下那一步才交給輕量搜尋的對照。observation 依序為盤面、垃圾列數、Current、預覽、Hold、袋遮罩、頂線與累計揭露數。turn 從零起算。
- 對上面事後挑出的兩條較短解，額外確認從接手後下一顆起改用正式 BC-4 重算整條剩餘路線會怎樣。formal-3.jsonl.gz 第 2 顆用 Hold 將 I 換成 L，16 → 13。formal-9.jsonl.gz 第 3 顆用 Hold 將 J 換成 Z，17 → 16。兩題都在空 Hold 前決定動作，落鎖後讀取新預覽。這是可重播答案，事後選擇哪題何時換手不能用來估計部署收益。
- streams.jsonl.gz 為舊訓練資料的獨立稽核。重新生成 207 局輕量版來源，從開局核對每袋與觀測，依已揭露袋餘額重建每組 54 顆延伸。兩手從同一個模擬器狀態複製，逐一比對佇列。4,000 組共 8,000 次輕量續局的顆數均重現。這批合成後續只供比較舊候選手，與上面正式原局分開。

從 repository 根目錄按 ../paired_training/design.md 編譯兩個 example。依序執行 python research/actual_moves/audit.py target/release/examples、python research/actual_moves/compare.py target/release/examples、python research/actual_moves/one_move.py target/release/examples。自訂 CARGO_TARGET_DIR 時替換執行檔目錄。
