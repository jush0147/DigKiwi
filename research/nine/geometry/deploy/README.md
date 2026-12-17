# A4｜BC-4 可選落點快取與合法左尾測量

[事前設定](PLAN.md) · [實際執行檔雜湊](data/sha256) · [原始記錄](data/) · [A3](../bc4/README.md)

## 使用

從 repo 根目錄，Rust 1.75、Linux、Python 3.12，CPU 支援 x86-64-v3。正式搜尋沿用 [formal](../../../../blockfish-engine/examples/support/formal.rs) 及同一份 BC-4 權重，H10/B36、16 世界、CVaR +25、#13A，9/3 補行、180°。新 [digkiwi-hunt](../../../../blockfish-engine/src/bin/hunt.rs) 和舊 digkiwi 是不同程式。舊 CLI 規則和預設不變。

```bash
a=research/nine/geometry/deploy
source "$a/env.sh"
cargo build --release --locked -p blockfish --features block-stacker,zero-profile --bin digkiwi-hunt
bin="$CARGO_TARGET_DIR/release/digkiwi-hunt"
# 單次嘗試。最後一個參數可省略，預設 off。用 full 取代 161 可停用預算早停。
"$bin" 1234567 uniform 161 on > attempt.jsonl
# 一批新來源。輸出目錄必須不存在，family 需自行區分，重複名稱會重播同來源。
python3 -B "$a/tail.py" /tmp/bc4-panel --collect "$bin" --family demo-v1 --count 2 --source uniform --limit 161 --cache on
# 只重算歸檔，不重新搜尋
python3 -B "$a/experiment.py" "$a/data"
python3 -B "$a/tail.py" "$a/data"
python3 -B "$a/test_tail.py"
# 重跑完整驗收，需已有離線 Cargo 依賴
bash "$a/reproduce.sh" /tmp/a4-new
```

[tail.py](tail.py) 在執行前寫入來源清單和執行檔 SHA256。每個來源一個 CPU 子程序，上限 1500 CPU 秒、位址空間 2 GiB。保留從開局起的盤面、deadline、補行進度、袋遮罩、Hold、預覽、候選、實際按鍵（每筆最後隱含 HD）、分支、節點、評估次數與判界。環境 seed 用於重播，不傳給策略。以 kernel、門檻與快取模式分開彙整，不合併配對分母。輸出的 tail_count_bounds 是每個門檻下確定成功數到可能成功數，並非信賴區間。例外、逾時、找不到動作不當成物理不可行。超出停止門檻的未觀察結果保留未知。要測多個門檻可把預算改為其中最大值或 full；成本分母仍只代表實際執行的停止規則。

## 契約

- 在 [FastAI](../../../../blockfish-engine/src/ai/mod.rs) 用 set_landing_cache 設定 LandingCache 的 Off、On 或 Verify。預設 Off。每次 BeamSearcher::search 僅使用建構時固定的私有 FastShapeTable，搜尋入口重設表，所有正常返回含 None 都在外層釋放。無全局表、不讀 GEO_MODE。固定工作，不依牆鐘選手。
- [A1](../../../../blockfish-engine/src/ai/fast/landing.rs) 限定垃圾高 1～9、盤高低於 19、單洞連續垃圾且相鄰洞不同。頂洞以下的空格孤立，連通四格無法合法占入。保留絕對高度、頂洞和所有上方格子後，欄高、碰撞與生成器的堆疊遍歷順序相同。完整鍵比對、8192 槽，超過 64 落點不存。保留同色抑制、Current 優先和 Hold 旗標。其他盤面走原版。只重用落點，不共享子盤、補行或評分。保留既有生成器行為並不證明官方可達集合完備。
- 嚴格 Current + Hold + Next-5。空 Hold 維持原版先承諾落點，下一手使用新預覽，袋相位推進兩顆。若尚餘 B 鎖，非空 Hold 最多使用手牌加前 B 個來源，空 Hold 最多取前 B+1 個來源。已知片逐顆算，殘袋優先非 O，每完整袋六顆非 O，尾袋至多六顆。上限另受 B 限制。因相鄰洞不同、每鎖最多一挖且 O 不能挖，只有上限嚴格小於剩餘垃圾才判 excluded。Python 再從不可避免的 O 數逆算逐手覆核。沒有幾何剪枝、veto 或估值式棄局。
- [規則報告](../../../wp_jstris_rules/REPORT.md) 的 v3.3 重播沒有首袋 SZ／ZS 交換。uniform 關閉模擬器 jstris_first_bag，reject 保留舊拒絕核，後者只用於 A3 回歸。兩者仍使用模擬器 PCG 與分離的垃圾流，未確認當前客戶端版本、Alea 或官方重播一致性。不得當成官方成績或官方成功率。

## 實測結論

**A1 通過本機的可選部署驗收。** 預設保持關閉。新來源每次挑戰平均 558.21 → 532.55 CPU 秒，兩局合計少 51.32 秒（4.60%）。同工作分布下換算每 CPU 小時可多跑約 4.82% 次。兩個來源不足以估跨機器或跨局的穩定幅度，也沒有證明單局成功率上升。

|來源|停止時已鎖|已挖|剩餘列|非 O 上限|off CPU 秒|on CPU 秒|節省|
|---|---:|---:|---:|---:|---:|---:|---:|
|0|133|74|26|25|581.47|559.25|3.82%|
|1|123|66|34|33|534.95|505.85|5.44%|

[左尾帳本](summary.json) 的兩種模式為相同兩來源，兩邊都 0/2 達成 ≤161，兩局都由必要條件排除。133 與 123 是停點，不是完賽顆數。沒有取得完整局平均或 165 等較寬門檻的真實結果，沒有估算官方 p161。暫不做大規模挑戰或未校準的加權分裂。

- 兩組皆從頭獨立執行，256 手及 2 個停止狀態逐項比對。除模式及時間外全部相同，包含候選順序和分數、實際按鍵、公開盤面、袋遮罩、各階段節點與評估次數。舊軌跡回歸使用 reject，重播全部按鍵前綴，僅八處重新搜尋。off 和 verify 各自與 A3 對應記錄核對，verify 在這些搜尋逐次雙算全部有序落點。舊對局沒有計為新來源。
- 單一 release 執行檔，AMD EPYC 7763，四個單執行緒程序並行，不綁核。整程序計時含啟動、模型讀取、表生命週期、判界和 JSONL 輸出，不含 Python 壓縮及分析。兩來源的牆鐘各為 592.54 → 570.85、545.85 → 517.29 秒。子程序 ru_maxrss 最大值 11,288 → 15,092 KiB，受啟動程序高水位影響，不作表格精確配置量。來源測試編譯與開局局部重疊。雖然同 image 排除了分開編譯，時鐘負載和快取競爭仍可能干擾小差距。未以舊整局或 Nine 收益外推。
- release 函式庫 73 項、runner 2 項和左尾分類測試通過。包含 A1 邊界 12,604 次、殘袋遮罩及預算枚舉。0～2047 測試來源的首兩片 SZ/ZS 為 uniform 98 次、reject 0 次，兩核初始垃圾相同。這只是首袋程式驗收，不作官方分布檢定。
- [建置與測試](cpu.jsonl)、A3 回歸及四個挑戰程序共約 2,414 CPU 秒，約 40.2 CPU 分鐘，不含 Python 分析。data 的 gz 為原始 JSONL，配套 json 為每程序資源。主試執行版本 5d80239，後續只加 runner 測試、分析工具與歸檔。
