# 重現與核對

下列命令從儲存庫根目錄執行。使用 Linux x86-64，Python 3.12.14、NumPy 2.3.5（只用於離線驗證）、Rust 1.100.1。保留 Python assertions。Git 歷史需含 [Flux 凍結版](https://github.com/jush0147/DigKiwi/commit/cc6652dbc51ea374374bb30bbc9d1627b48ea4e4)。

## 核對封存資料

`review.py` 重新推導所有 SHAKE256 開局、核對原始 4,096 份輸入和兩組的唯一性、開發資料交集、每區塊名次、每關淘汰、所有 Runner 盤面、袋狀態、可見資訊、餘量上界及面板算分。按鍵使用既有 Flux 研究的 Python SRS 實作獨立重播。稽核時可用事後取得的資料比對，正式的 AI 看不到這些資料。

```sh
D=research/bc4_prefix
python3 -B "$D/review.py" "$D/evidence/study.zip" > /tmp/bc4-summary.json
diff -u "$D/evidence/summary.json" /tmp/bc4-summary.json
python3 -B research/flux/verify.py research/flux/evidence/study.zip

gzip -dc "$D/calibration/vanilla.jsonl.gz" > /tmp/bc4-vanilla.jsonl
gzip -dc "$D/calibration/prefix.jsonl.gz" > /tmp/bc4-prefix.jsonl
python3 -B "$D/check_policy.py" /tmp/bc4-vanilla.jsonl /tmp/bc4-prefix.jsonl
```

## 以原 Runner 重搜最佳局

不開啟任何新選項。每次重搜都用新的輸出目錄，已有收據則只核對檔案。每手的盤面、按鍵、排名、各世界分數與節點數都要一致。只移除時間欄位。另跑 Runner 自帶的 audit。原機最佳局的三份檔案見 [recheck](recheck)。

```sh
D=research/bc4_prefix
export RUSTFLAGS="-C target-cpu=native"
cargo build --release --locked -p blockfish --features block-stacker,zero-profile --bin digkiwi-hunt
python3 -B "$D/recheck.py" "$D/evidence/study.zip" target/release/digkiwi-hunt "$(mktemp -d)"
```

## 重跑已凍結的選拔

[方案](PLAN.md) 和 [執行程式](study.py) 在正式測試前固定。若只重算所有開局排名，使用以下命令。執行檔路徑、編譯器、CPU 目標和系統會影響二進位雜湊。核對歷史封存檔時綁定原機凍結清單。

```sh
D=research/bc4_prefix
export RUSTFLAGS="-C target-cpu=native"
cargo build --release --locked -p blockfish --features bc4-prefix \
    --bin digkiwi-hunt --example bc4_open --example bc4_gates
J1_DIR="$PWD/research/astra_joint/data" cargo test --release --locked \
    -p blockfish --features bc4-prefix --lib --bin digkiwi-hunt -- --include-ignored
python3 -B "$D/review.py" "$D/evidence/study.zip" --rerun-opening > /tmp/bc4-repeat.json
diff -u "$D/evidence/summary.json" /tmp/bc4-repeat.json
```

若要重現整次長時間的運算，在 `5e49b4fdd2320e12c8fc89244c03d29df725f708` 的獨立 worktree，以同一條 cargo build 命令建置 bc4-prefix，在該根目錄執行 `python3 -B research/bc4_prefix/study.py "$(mktemp -d)"`。抽樣來源、各關規則、晉級者與決策應一致。速度與計時欄位會變動。這是重播同一份名單。

## 封存欄位

* [study.zip](evidence/study.zip) 每個 `open-NNN` 代表連續四批原始 Flux 輸入。JSON 存摘要與 SHA-256，gzip 存區塊大小和所有通過幾何條件者的 `[原估值, 塊內位置, 直落路徑數]`，位置從 0 起算。原始 seed 可由 draw.json 的 key、批號、分片及塊內位置重建。
* 每個 `gate-N` 對應區塊編號模四的餘數。gzip 每一手為 `[組內位置, 已鎖數, 已挖數, 最低世界排名分, 原 rating, 節點數, 按鍵]`，每一關另有排名與計時。按鍵隱含最後的 HD。
* `final`、`audit`、`blind` 分別為正式入選者、末關落選稽核、無條件組。各有每局收據與原始 Runner JSONL 的 gzip。數值 seed 建議以字串讀取，避免浮點截斷。
* `cpu_s` 量測子程序 user + sys，`cpu_us` 是程式內部計時。兩者不相加。四個程序同時運行，牆鐘總時間取自 manifest 和 closed。各結果的 SHA-256 針對解壓後內容。原 Flux 封存檔沿用其自身的雜湊定義。
