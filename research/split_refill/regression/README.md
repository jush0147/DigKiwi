# 停用的開發版本

Astra 2 · #344。before.xz 是錯誤版本的輸出，只供重現差異，不能用作可行的上界證書。第二手後已看見 S、T、Q 卻尚未看見 W 時，非終端觀測鍵漏了 Q。等權端每世界給分最多相差兩倍的競爭上界，Rust 報 6,638，同一份部分解交給舊 Python 樹得 6,681。暫停使用此版決策結論。

## 修正與檢驗

停用的程式在 `5a3f6b38bf8bbfba02d85c395daeb94eae0c3f27`。從該提交的 `research/split_refill` 執行以下指令可以重現錯誤。這份舊證據只用來測試拒絕錯誤的能力。

~~~bash
cargo build --locked --release
xz -dc ../refill_composition/evidence/data.xz | target/release/split-refill policy first 2 2 stage >target/bad
xz -dc regression/before.xz | cmp - target/bad
~~~

在修正版，非終端依已見來源前綴及所有已見的 S、T、Q 分組。舊表的 6,638 用既有 Python 樹的 `blindQ` 人為遮到第三鎖後才可重現。`legal` 對相同未解表給 6,681，因此舊表不足以證明嚴格勝出。這是對上界的比較，沒有宣稱競爭首手實際達到上界。

修正後從舊 T 目錄重新選擇要查的路線，兩倍給分的查詢清單隨之改變。Rust 和 Python 對**新**上界都得到 6,627。兩套程式也核對邊欄半權端和九段曲線。兩倍給分的移動閉包次數由錯誤版本的 19,851 更新為 19,895。錯誤發生在新決策樹的觀測分組，沒有改變逐條物理搜尋，也沒有回寫 #337–340。

本提交的 `cargo test --locked --release --bin split-refill` 檢查四個微型條件。已見和未見 Q、同 UV 下不同 W、已見不同 V。另以 `bash research/split_refill/check.sh saved` 從倉庫根執行數值回歸，見 [verify.py](../verify.py) 及 [REJECT 紀錄](../evidence/verify)。
