# 第一輪預先設定
來源 seed 規則見 splits.py。固定開發集 dev/0..11、封存驗收集 final/0..199，均從乾淨完整 9L 開始。訓練只使用 train 來源。前 100 筆先核對；按完整公開觀測去重後依來源與回合排序，採前 300 與前 1000 筆。用同一種正則化、同一組特徵，僅更新 BC-4 的 dense 線性權重。開發集以正式 BC-4 的總完賽顆數比較。若兩個版本均未優於原版，停止擴張並保持 200 題封存。若有版本改善，選總顆數最低者；平手選較小訓練集，在封存題與正式 BC-4 對照。

標籤保留兩個條件。先找不超過六顆、用當下已知來源可重播的整題清空路線；對另一個可達首手，用幾何超集合排除在相同顆數內清空。第一步不直接結束整局。兩手另用四組相同的合法袋未來、同一輕量續策逐局清完；至少三組首手勝方不多用顆數且四組合計嚴格較省才收入訓練集。此樣本刻意集中在可認證的有限尾局。訓練以標準化 afterstate dense 特徵差、原 BC-4 分差，以及至少一顆的差距訓練帶 L2 正則化的線性殘差；固定正則化 1，無調參。

## 重跑

在 repository 根目錄，使用有 NumPy、SciPy 的 Python 3 及 Rust。預設下列路徑為 release 執行檔。全程使用 CPU。

```bash
export RUSTFLAGS='-C target-cpu=x86-64-v3'
cargo build --locked --release -p blockfish --features block-stacker,zero-profile --example astra_9l --example known_window
cargo test --locked --release -p blockfish --features block-stacker,zero-profile --example known_window
p=research/paired_training
bin=${CARGO_TARGET_DIR:-target}/release/examples
python "$p/prepare.py" "$bin" 0 300
python "$p/labels.py" "$bin"
python "$p/audit.py" "$bin" 1000
python "$p/mine_routes.py" "$bin"
OPENBLAS_NUM_THREADS=1 python "$p/fit.py" 300
OPENBLAS_NUM_THREADS=1 python "$p/fit.py" 1000
for arm in base 300 1000; do python "$p/eval.py" "$bin" dev "$arm"; done
python "$p/decide.py"
python "$p/compare_routes.py" "$bin"
```

eval.py 與 labels.py 會續用磁碟上的既有結果。從零重跑可在獨立的 checkout 移開本實驗的 dev/、final/ 與 labels/。通過開發門檻時，分別以 base 與 decision.json 的 selected 值執行 eval.py 的 final 模式。最後執行 summarize.py 匯出分布。每局有 240 CPU 秒的程序保護，程序超時是實驗錯誤，獨立於遊戲內設定的 48 顆停止線。

分支診斷沿用同一組開發題，將 eval.py 的 dev 換為 quick 並各跑三組，以同一小搜尋比較權重。check_ranking.py 對照 300 筆版本在後續訓練來源的排序。這兩項結果不參與正式選模。compare_routes.py 在選模後只使用原版正式開發局重播檢查，輸出曾在實際 BC-4 路線上找到嚴格改善的接手點。
