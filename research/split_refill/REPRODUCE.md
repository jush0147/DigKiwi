# 重現與證據

Astra 2 · 分支 `research/astra2/split-refill` · 基準 `5823a45fc15be43d136dac667331a27dac59626b` · 更正後程式與原始證據 `0540afa8358747e885ba7c0cbb0b0797c515d981`

## 從完整 checkout 根目錄執行

共用同一份 target，依需求擇一或依序跑。請保留 Python 斷言。

~~~bash
bash research/split_refill/check.sh saved
bash research/split_refill/check.sh live
bash research/split_refill/check.sh normal
bash research/split_refill/check.sh deep
~~~

* `saved` 用舊物理表和保存的詢問紀錄檢查每次回覆、首手策略、舊錯誤及最終上下界的整段曲線。此模式直接採用上一輪完整物理輸出，不重算移動。約 19 秒。
* `live` 只從上輪之前的[舊 S 歷史與 T 支持](../refill_composition/evidence/data.xz)出發，從零開始選詢問，求完整九段最佳值。輸出後才比對保存的軌跡。不需要 Q 的答案。最適合審查是否利用未知答案選擇路線。
* `normal` 另重建完整 Q 表、幾何區間、所有詢問對照、首手見證，原生重播後執行 saved 的檢查。熱建置約兩分鐘。完整表直接與 [#337 的輸出](../incremental_refill/evidence/warm.xz) 比對。新舊表相同，倉庫共用該份資料。
* `deep` 另將每次完整移動閉包與逐欄搜尋核對，並重新編譯執行上輪 reference 和所有[計時項目](measure.py)。逐欄搜尋共用規則、碰撞實作和已知無法進入的等價欄。若要從公開根重新建立 S 和 T 資料，另見[先前的重現說明](../refill_composition/REPRODUCE.md)。

在 `research/split_refill` 內也可以精簡成兩行。計算器不開啟完整 Q 表，只讀標準輸入。

~~~bash
cargo build --release --locked
xz -dc ../refill_composition/evidence/data.xz | target/release/split-refill policy curve stage >target/my-curve
~~~

用 `policy first 2 2 stage` 代替 `policy curve stage` 可取得兩次準備、兩倍報酬的首手證明。完整表的命令參數是 `0`，表示第一列編號為零。加 `bounds` 只輸出幾何區間，加 `audit` 逐欄比對。所有模式及輸出位置見 [check.sh](check.sh)。

## 計算範圍

Linux x86-64，AMD EPYC 9V74，配額 4 CPU、16 GiB。Bash、xz、cmp、Python 3.12.14，Rust 1.90.0 和 Cargo 鎖檔依賴。saved 只用 Python 標準函式庫與命令列工具。原生程序單執行緒，不用 GPU、Colab 或真實帳號。

[計時](evidence/measure)每行依次是項目、經過秒數、使用者 CPU 秒數和系統 CPU 秒數。相同機器與編譯設定，每項新程序，按檔案順序跑一次。早期另有檢查程序並行，沒有釘核或估計統計區間。讀入已解壓的舊資料、執行、寫輸出計入，建置、輸入生成和事後驗證另計。reference 和 full 均以單一程序處理全部 3,279 列，每 16 列或快取過大時清空。以 [reference-log](evidence/reference-log) 與 [report](evidence/report.xz) 的實際計數為準。決策模式改為共用快取，記憶體及樹上運算仍有代價。程序時間不可當成實戰每手延遲。

物理規則和高度界限同 [#337](../incremental_refill/REPRODUCE.md)。普通行由下往上存十位元，最低位在左，預留十五行。最多兩手不挖，若要普通區達十一行就須直 I 挖到第三行後再用兩個直 I 各增四行，手牌與來源只有兩個 I，故至多十行。Jstris 180、任意格支撐、依序取第一個合法踢牆位置、左右移動、到底不鎖、硬降，可進洞再離開。搜尋無自然下落及鎖定期限，未限制總按鍵數。重建的兩套首手策略含 Hold 與硬降每鎖至多 40 鍵。沒有從開局重播到此中盤，也沒有將每一個否定答案交給原生引擎重搜。

## 資料格式與檢驗邊界

* 所有 `.xz` 均為壓縮的 JSON Lines。完整物理輸出每列為 `[列號,出口,S 位元,24 組三元組]`，三欄十六進位遮罩對應第 6、7、8 鎖挖 T，位元位置 `10*T+Q`。字序按 JOSZ 不重複取三。`bounds.xz` 改為每組兩個遮罩，合併 T 時間後的下界、上界。`report.xz` 內每列附搜尋計數。
* `stagecurve.xz` 等紀錄中 `ask` 依序給輪次、表號、第一條舊歷史編號、字序下標、本輪希望查的位元、實際精算位元、更新後下界、更新後上界。新表可能光靠幾何就收緊未要求的位元。其他列記錄上下界、承諾的成功集合或競爭者上界。`result` 給計數對清單、準備期 BFS、強制 T 的 BFS、強制 Q 的 BFS、讀入的非空歷史字序組合數。首手模式用 `support` 保存成功集合，`commit` 的首手編號是刪除舊 T 全零分支後的局部編號，應按實際鎖定結果核對。
* [verify.py](verify.py) 在求解後讀取完整表，依共同前綴重建索引，逐次檢查下界包含於真值、真值包含於上界及界限單調。再把每一組的下界與逐歷史真值取交集，上界與逐歷史舊 T 支持取交集。因為同組在全部訊號揭露前的動作完全相同，分配回各歷史不改變組聯集。檢查器將這兩份資料各自送進 [#337](../incremental_refill/model.py) 與 [#340](../incremental_refill/rounded.py) 的 Python 樹，不沿用新 Rust 樹的觀測鍵。這是同作者交叉實作，沒有宣稱團隊獨立認證。
* [witness.py](witness.py) 將 P 與前綴下界交給舊樹選路，完整真值只用於找到實現這些成功格的歷史和 T 時間，再由逐欄後段重建與專案 Stacker 驗證。[保存摘要](evidence/witness) 每列為見證數、鎖數、不同決策鍵數與出口分布。此驗證不計入查詢成本。
