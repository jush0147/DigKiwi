# 重跑完整 9L 候選研究

在 `research/sol-codex-local-experts` 本輪提交下從倉庫根目錄執行。測試環境為 Linux、Rust 1.85、Python 3.12、NumPy 2.3.5，使用 prlimit，CPU tick 為 100 Hz。每個模擬批次最多 4 個 worker。先跑離線 4 題，合計超過 145 CPU 秒時停止擴充。每個標籤工作 CPU 軟限 55 秒，複驗 85 秒，普通對局 25 秒。程序失敗就中止，不剔除來源。重新跑時間及記憶體欄位會變動，請以新暫存目錄執行。

```sh
export OPENBLAS_NUM_THREADS=1 RUSTFLAGS='-C target-cpu=x86-64-v3'
cargo build --release --locked -p blockfish --features block-stacker,research-profile --example full_cheese
cargo test --release --locked -p blockfish --features block-stacker,research-profile --lib --example full_cheese
cd research/finite9_pool
tmp=$(mktemp -d)
python3 pool9.py history
python3 fit_pool.py
python3 pool9.py "$tmp/screen"
python3 reliability.py
python3 play.py "$tmp/games"
python3 confirm.py "$tmp/confirm"
python3 online.py "$tmp/online"
python3 parity.py "$tmp/base"
```

若只稽核封存結果，在研究目錄執行以下指令。使用不同線性代數函式庫可能造成浮點權重尾數差異。

```sh
export OPENBLAS_NUM_THREADS=1
(cd data && sha256sum -c SHA256SUMS)
python3 reliability.py
python3 play.py audit
python3 confirm.py audit
python3 online.py audit
python3 parity.py audit
```

## 資料對照

- pool9.py 定義 5 個歷史檔案、外部來源和各批次時限。train.json、external.json 保存候選、共同觀測、成本差、標準誤和後綴編號。歷史原始逐手資料保留在原檔。external.jsonl.gz 是新來源逐手資料。
- fit_pool.py 固定特徵、正則化和來源切分，輸出 folds.json、head.json。reliability.py 執行來源分層重抽及新盤面估值。play.py 在 32 題新來源交替跑原版、主模型和零門檻對照，輸出 games.jsonl.gz、games_summary.json、zero.json。
- confirm.py 使用 repeat-top 的後綴 5 到 12，輸出 confirmation.jsonl.gz 和 confirmation.json。模型參數不再更新。
- online.py 在另 16 題使用 blind-first，只以六個可見方塊導出固定取樣流。存檔 online_choices.json 後再執行 first-actual。兩份 jsonl.gz 包含所有分支的完整路線，online_summary.json 只計入選擇凍結後指定的兩組。parity.py 從可見預覽獨立算出抽樣種子並對照原版逐手重播。
