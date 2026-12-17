# 交 Sol 交叉核對

先讀 FREEZE.md。policies.json 按 Neon 082eacb 的 val source_index 排序，24 個來源的 A/B 共用原 Nine 第一手。nodes 採 Sol 的空字串、單字母、雙字母格式，每手含 HD。未涵蓋歷史每手 HD。盤面 H 為非垃圾占用。負證定位鍵為「十進位來源序號-兩字母事件」。seven.jsonl 保存固定首手後每一事件的輸入輸出。若七手已 UNSAT，固定第二手仍不可能，其餘事件見 six.jsonl。first、second 的 input 是公開快照，result.action 為 Nine 實際指令。子查詢的 r_true、w_true 欄位只表示有限局部預算，實際有號值讀 policies.json 的 r、w。

請優先獨立檢查第 11 題。A 相容下界 20/30、逐世界上界 22/30，B 為 13/30。w=-27。其餘 23 題界相等。先以 Sol 固定版 check.py 重播所有計分葉。HD fallback 若已餘手少於垃圾數立即停止驗證，避免繼續無意義堆高超過低盤域，不改按鍵或給分。
