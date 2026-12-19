# 獨立重現與查核

請從儲存庫根目錄操作。只需本機 CPU。實驗使用 x86-64 Linux、Rust 1.100.1、Cargo.lock 與 Python 3.12.14，Python 斷言須開啟。不同 Rust 版本可能改變同分排序。建置時可由 Cargo 取得依賴，之後所有測試及對局均可斷網執行。

## 只重跑最佳局

先建置含 main 模擬器的離線 Runner。研究策略名稱為 `sprint`，此分支 `extreme` 建置中的 `wide` 是 Neon V2 Wide。沿用 main 的 help 只列出發布版四個名稱。研究功能會對該建置的壓縮搜尋套用 V2 修正，歷史基準應使用原分支、原 feature 組合。正式部署不開啟此功能。

```sh
export RUSTFLAGS="-C target-cpu=native"
export CARGO_TARGET_DIR="$PWD/target/sprint"
cargo build --release --locked -p blockfish --features extreme,block-stacker \
  --bin digkiwi-play --bin digkiwi-decide --example extreme
bin="$CARGO_TARGET_DIR/release"
seed=$(python3 -c 'import json; print(json.load(open("research/extreme/results/summary.json"))["best"]["seed"])')
"$bin/digkiwi-play" --strategy sprint --seed "$seed" --trace > "$CARGO_TARGET_DIR/replay.jsonl"
tail -1 "$CARGO_TARGET_DIR/replay.jsonl"
```

不傳 `--uniform`、`--limit` 或 `--bound`。另可單獨編譯不含 block-stacker 的 CPU 版，直接讀取 [公開觀測格式](../../docs/decision.md)。此版不需要篩選器、遊戲編號或日誌。以下示例只讀一手。

```sh
portable="$PWD/target/sprint-portable"
RUSTFLAGS="" CARGO_TARGET_DIR="$portable" cargo build --release --locked \
  -p blockfish --features extreme --bin digkiwi-decide
"$portable/release/digkiwi-decide" --strategy sprint < docs/opening.jsonl
```

## 驗證封存

```sh
r=research/extreme
python3 -B "$r/verify.py" "$r/results/study.zip"
python3 -B "$r/verify.py" "$r/results/study.zip" --unique --release "$bin" \
  --portable "$portable/release/digkiwi-decide" --out "$CARGO_TARGET_DIR/checked"
cmp "$r/results/summary.json" "$CARGO_TARGET_DIR/checked/summary.json"
cmp "$r/results/games.csv" "$CARGO_TARGET_DIR/checked/games.csv"
python3 -B "$r/report.py" "$r/results/study.zip" "$CARGO_TARGET_DIR/checked"
cargo test --release --locked -p blockfish --features extreme,block-stacker \
  --lib --bin digkiwi-play --bin digkiwi-decide --example extreme
```

* 第一行 Python 只需標準函式庫。逐批重造抽樣，核對每批輸入與淘汰向量雜湊、關卡總數、通過名單、停損與分層抽樣。每個被正式執行的完整紀錄都要通過 SHA-256、[Python 出塊及垃圾重建](replay.py)、[逐鍵物理檢查](../flux/verify.py) 和終局斷言。驗證器使用目前 support/guideline.json，包含 Neon 修正的 I 踢牆表，未呼叫舊版 Flux 的抽樣或對局驗證邏輯來判定合法性。逐鍵檢查要求沒有隱藏列占格，適用於這批完整紀錄。
* `--unique` 需 NumPy。將全部正式開局、262,144 個開發開局、Flux 全部 33,554,496 個開局，以及兩次 5,000 局配對實驗合併排序檢查重複。未把歷史樣本放進本次抽樣分母。
* `--release` 另重跑最佳局所在的整組 8,192 個開局、最佳局的獨立 Runner，並將最佳局每手公開觀測倒序提交決策器。除計時外均須完全一致。`--portable` 再以改變的處理順序重篩每個有完整日誌的開局，包含抽查樣本，並以獨立 CPU 建置對所有 ≤165 顆的局倒序驗證。未特別指定時不重跑其他數千萬個前綴。重新編譯的路徑、編譯器與系統可能影響執行檔雜湊與計時。
* report.py 需 NumPy 和 Matplotlib，從封存檔產生最佳局、診斷和進度圖。另用 `scripts/check-release.sh` 測試發布版與歷史證據時，請換一個 CARGO_TARGET_DIR，避免覆寫正在使用的研究版執行檔。

## 封存格式與重新抽樣

study.zip 內有 draw.json、逐批 NNNN.json、逐批 NNNN.bin.gz、audit.json 及所有 Runner 的 SEED.jsonl.gz。NNNN 是從零起算的批號。每個二進位檔解壓縮後有 131,072 個位元組，索引即批內位置。0–12 表示第一個未達標關卡，13 表示通過，254、255 分別表示頂出與找不到動作。所有 seed 值為十進位字串，使用試算表時請匯入為文字。每手紀錄的 observation 是唯一決策輸入。wall_us 為 Rust 搜尋牆鐘時間，沒有網頁、IPC 或發鍵成本。

要重做整個流程，請用乾淨目錄簽出凍結提交 `3b3728b2e70747ff916326f555af7c5292bc4308`，按上文建置，使用全新的輸出路徑。此操作會進行大規模計算。

```sh
python3 -B research/extreme/study.py "$CARGO_TARGET_DIR/new-draw" "$bin"
```

空目錄會抽新金鑰。要精確重播某批，使用 study.draw(key, batch) 產生位元組，依原分組每次將 65,536 位元組交給 examples/extreme，再依輸出前 8,192 個位元組及後續 JSON 檢查首敗關卡和通過者。原封不動續跑整個實驗須在相同凍結提交和相同二進位檔下使用原輸出目錄。CPU 預算截止批號可能隨機器改變。
