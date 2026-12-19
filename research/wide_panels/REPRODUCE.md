# 離線重現及中斷續跑

使用 Linux x86-64，從本分支的 repo 根目錄執行。研究版本凍結於 b0469d32800d110575efc62427259c2014e408da。Rust 1.100.1、Python 3.12、NumPy，保留 Cargo.lock。不可使用 python -O。B 的舊資料需本機有 81bf0123 物件，淺複製可先用 git fetch origin research/next5-extreme-neon 取回。下載工具鏈與依賴後，遊戲、篩選和分析全部離線。

## 從零啟動

```bash
set -eu
D="$PWD/research/wide_panels"
W="$PWD/target/wide-study"
mkdir -p "$W/data" "$W/check"
export RUSTUP_TOOLCHAIN=1.100.1
cargo fetch --locked
export CARGO_NET_OFFLINE=true
for mode in native generic; do
  export RUSTFLAGS=''
  if [ "$mode" = native ]; then export RUSTFLAGS='-C target-cpu=native'; fi
  CARGO_TARGET_DIR="$W/$mode" cargo build --locked --release -p blockfish \
    --features convert-study,block-stacker --bin digkiwi-play --bin digkiwi-decide --example wide_panel
done
python3 -B "$D/panels.py" "$W/data"
cmp "$D/panels.json" "$W/data/panels.json"
python3 -B "$D/preflight.py" "$W"
python3 -B "$D/games.py" "$W/saved" "$W/native/release/digkiwi-play" 4
python3 -B "$D/calibrate.py" "$W" "$W/native/release/examples/wide_panel"
python3 -B "$D/study.py" "$W" all --workers 4
```

校準為描述性統計，門檻已凍結。若只複製分片實驗可省掉校準。預檢確認 Windows 三例、兩個 Linux 建置及逐手、分關一致。預檢存檔含時間，續跑原工作區時保留 check/preflight.json。不同機器或建置請用乾淨目錄重作預檢並比對無時間資料的輸出。不同環境的執行檔 SHA 不必相同。禁止混用不同環境於同一工作目錄。

## 分片

```bash
python3 -B "$D/study.py" "$W" screen --only A07 B07 --workers 2
python3 -B "$D/study.py" "$W" screen --workers 4
python3 -B "$D/study.py" "$W" finish --workers 4
python3 -B "$D/study.py" "$W" confirm --workers 4
```

all 按這三階段依序執行。A00 到 A63 及 B00 到 B63 各為 524,288 個原始序位。分派時每片只交給一名工作者。每個 .json 標記在對應壓縮檔完整落盤後以改名方式寫入。中斷時未完成片直接重算。再次執行同一指令會核對已完成片的雜湊、原始範圍、建置、環境和計數，僅補缺片。需要強制重測一片時可將該對檔案移至備份目錄，再用 --only。完整局每局單獨保存。同一工作目錄在中斷後不重建工具鏈或改動凍結檔案。

每片的 .bin.gz 解壓後前 524,288 bytes 為原序每局首敗代碼 0 至 8，9 表示通過。後接單一 JSON 陣列，i 是片內序號，a 是開局分數，marks 為已鎖、已挖、估值，path 使用 deploy/v2-fixture.mjs 對照碼並以 H 分手。以 panels.shard 產生原始小端 u64 串流，無須保存 512 MiB 原始數列。重跑某片時將串流送給 wide_panel screen，未壓縮輸出應逐 byte 一致。時間與環境存放於同名 .json。完整局的兩檔以面板字母加面板內零起算序號命名。原始 Runner 每行記錄 wall_us，此欄不參與跨建置決策對照。

## 單局

```bash
"$W/native/release/digkiwi-play" --strategy wide_v2 --seed 6275815928270748296 --trace > "$W/game.jsonl"
PYTHONPATH="$D" python3 -B -c 'import json,replay,sys;print(replay.check(list(map(json.loads,sys.stdin))))' < "$W/game.jsonl"
```

Runner 只讀 seed 建局，決策器只讀當前公開觀測。不得將過去紀錄的動作送入決策。重播器獨立重建兩個亂數流、逐鍵移動、旋轉、落鎖、行消除、補行、袋遮罩及終局，驗證前一手所得盤面與下一手觀測一致。
