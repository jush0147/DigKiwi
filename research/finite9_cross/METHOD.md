# 如何重現完整 9L 的分歧交叉試驗

[方案](PLAN.md)在 b1fc5db 固定。基線及獨立搜尋見[前次報告](../finite9_cover/REPORT.md)。使用原來兩種政策與權重，不訓練、不調整搜尋參數。此試驗只檢查完整有限九列中兩種政策的配合。

## 決策與隨機實驗

- 每題只用一個獨立來源。依序取開局、已挖至少 10、40、60 列後首次滿九列。後三類由共用 known80 在 Jstris 100L 模擬環境造局。保留上蓋、Hold、Current、Next-5、袋遮罩、已揭露和生成數量。存檔有入口前全部按鍵與模擬器來源，可重建隨機狀態。開局之外的入口分布受造局政策影響。
- 有限盤停止補行，實際按鍵同步在 9/3 補行盤重播，核對落地、挖行、消行、上蓋與原垃圾、Hold、預覽和頂線。兩盤使用 180°。不評價持續盤出口之後的表現。只屬模擬器驗證，未認證官方客戶端、時序和 PRNG。
- S 是凍結 BC-4 screen，主寬 80，每根 16，四世界 H8 B18，無專屬殘局。C 是原先的 all，覆蓋成本搜尋已知部分寬 256，每根 48，再取最多四種首手、各四個模擬世界以寬 32 搜至完成或當手起 26 顆。C 不讀 BC-4 估值。上限內未完成記高成本，不作不可行結論。這兩套搜尋的模擬未來與本試驗另外抽取的驗證發牌分開。
- 從完整九列開始。每手兩個策略都見到同一觀測，在實際抽取驗證後續前提出片型、Hold 與四格落點。相同時用 S 的按鍵執行一次，共享已揭露歷史。不同時同時凍結兩手，再把未見七袋按當前遮罩重抽，洞序另換種子並保留上一洞。每個後續四條路線共用，不把種子、未來或對手選擇交給策略。空 Hold 當手沿用既定按鍵，再把新增觀測納入下一手。分歧可能在中盤，因此各入口的四次重抽共用分歧前已揭露的片序。它們不代表四個從開局就獨立的問題。
- 第一字決定分歧手，第二字從下一手開始每手重規劃到清完。SS、CC 各自延續，SC、CS 互換。路線顆數含共同前綴。若一直沒有分歧，計同一條完成成績，來源權重不變。有限盤每局防呆上限 45 顆，超出或非法直接中止並保留錯誤，不略過未成功來源。快取只在單題內按政策與完整公開觀測索引。兩種政策均無額外跨手記憶。
- 以每個來源的四次顆數差平均，再對來源等權重抽一萬次求百分位 95% 區間。主比較 I = (CC−SC)−(CS−SS)。I 低於零只表示對角組合 SS、CC 的成本合計比交叉組合低。若要認定雙方各自的動作在自己的續局下嚴格更好，還須 CS−SS > 0 且 CC−SC < 0，並檢查兩半是否同時成立。兩次後續平均容易平手，沒有重現不足以排除較弱的配合。
- 每條路線的 CPU 估計按所經決策加總，在相同狀態重用時仍按首次搜尋成本計費。共同前綴按第一字的策略計費。不含另一策略提案、重播、序列化及造局。路線成本不可直接相加當作本次實際支出，也沒有等計算量的主張。批次 CPU 另以子程序時間量測，含造局和所有模擬，不含建置、測試或額外重播。

## 逐手紀錄

每批四個來源，每行一題。request 含造局、共同後續編號及按鍵，roll 含造局記錄。game.decisions 是觀測、落點、搜尋成本的查詢表，C 另有模型外搜尋軌跡。proposals 是依序成對的 S、C 編號。prefix 是共同前綴。worlds 中每臂的 turns 接續 prefix，id 對應 decisions，另存按鍵、空 Hold 揭露、普通格、補行數。exit 和 live_exit 分別是有限與持續盤的出口。完整原始資料可重算結果。

## 執行

Linux 純 CPU，Python 3.12 標準庫、prlimit、Rust release。從倉庫根目錄核對。

```sh
sha256sum -c research/finite9_cross/data/SHA256SUMS
export RUSTFLAGS='-C target-cpu=x86-64-v3'
cargo build --locked --release -p blockfish --features block-stacker,research-profile --example full_cheese
cargo test --locked --release -p blockfish --features block-stacker,research-profile --lib --example full_cheese
cd research/finite9_cross
python3 test_cross.py
python3 analyze.py | diff -u data/results.json -
python3 stability.py | diff -u data/stability.json -
python3 held.py | diff -u data/held.json -
python3 verify.py
```

全量重跑請另用乾淨副本，避免覆寫資料或混入舊批次。先清空副本的 data 資料夾內容，再執行以下指令。CPU 門檻受主機影響，批數和時間可能不同。追加驗證需要主批至少完成 24 題。verify.py 依本批前兩題的實際分歧情況重播。

```sh
set -eo pipefail
python3 trial.py | tee data/cpu.txt
python3 analyze.py >data/results.json
python3 stability.py >data/stability.json
python3 held.py run | tee data/held_cpu.txt
python3 held.py >data/held.json
python3 cases.py
python3 verify.py | tee data/replay.txt
```
