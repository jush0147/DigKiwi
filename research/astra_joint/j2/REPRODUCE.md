# J2 重現

限 Linux，CPU 支援 x86-64-v3、可用邏輯核心 0～4，Rust 1.75、Python 3.12、GNU C++17、gzip、taskset、prlimit。從儲存庫根目錄執行。git 需有 Astra 分支歷史。實際版本以每個 JSON 的 sha256 為準，不同路徑、工具鏈及程式布局會影響執行檔與時間。

## 只核對歸檔

```bash
set -euo pipefail
j=research/astra_joint/j2
source research/nine/geometry/deploy/env.sh
python3 -B "$j/check.py" "$j/data" stress paired
python3 -B "$j/rescore.py" "$j/batches.gz" "$j/data"
g++ -O3 -Wall -std=c++17 -march=x86-64-v3 "$j/orders.cpp" -o /tmp/orders
python3 -B "$j/orders.py" /tmp/orders /tmp/control.csv
cmp /tmp/control.csv "$j/orders.csv"
python3 -B "$j/orders.py" /tmp/orders /tmp/stress.csv "$j/data"
cmp /tmp/stress.csv "$j/stress.csv"
python3 -B "$j/strata.py" /tmp/orders "$j/data"  # 重算覆寫三個 strata CSV
python3 -B "$j/verify71.py"
bash "$j/replay.sh" "$j/data"
```

check.py 沿用 [J1](../analyze.py) 的公開片序與袋相位核對，獨立重算 M、P 淘汰與排序，另比對 [Neon 44f710d 的兩份 CSV](https://github.com/jush0147/DigKiwi/tree/44f710d/research/integrated_a1_racing)，本地僅擷取 2026160003 並統一換行。replay.sh 暫時連結 6 份逐手紀錄到 J1 重播測試用的檔名，由每檔表頭讀取實際種子。只用按鍵重播全盤，無模型搜尋。baseline、linear 完整軌跡另與 m 做逐手非時間欄位全等檢查。

## 重跑搜尋

空目錄另存資料。預設有離線 Cargo 快取，否則先取得相依套件。為保留編譯前後對照，依實測的 3 版原始碼建置。亦可直接在目前版本跑所有模式，時間與執行檔雜湊另記。實測在同一台 AMD EPYC 7763、四核配額執行，部分建置與搜尋重疊，交錯時間不固定。下列指令依序重現每個實驗，不複製背景負載。

```bash
set -euo pipefail
j=research/astra_joint/j2
source research/nine/geometry/deploy/env.sh
out=$(mktemp -d)
mkdir "$out/data"
o="$out/data"
flags=(--locked --offline --release -j2 -p blockfish)
for rev in 02f4759 5d4260a 061b08f; do
    dir="$out/$rev"
    git worktree add --detach "$dir" "$rev"
    features=block-stacker,zero-profile
    if [[ $rev != 02f4759 ]]; then features+=,ordered-bc4; fi
    (cd "$dir" && cargo build "${flags[@]}" --features "$features" --bin digkiwi-hunt)
    cp "$CARGO_TARGET_DIR/release/digkiwi-hunt" "$out/run-$rev"
    git worktree remove "$dir"
done
python3 "$j/job.py" "$o" u 1 "$out/run-02f4759" 2026160003 uniform full on root &
p=$!
python3 "$j/job.py" "$o" m 2 "$out/run-02f4759" 2026160003 uniform full on margin
wait "$p"
bash "$j/probe.sh" "$out/run-5d4260a" "$o" 0 &
p=$!
bash "$j/probe.sh" "$out/run-5d4260a" "$o" 1
wait "$p"
python3 -B "$j/check.py" "$o"
python3 "$j/job.py" "$o" baseline 3 "$out/run-5d4260a" 2026160003 uniform full on margin baseline &
p=$!
python3 "$j/job.py" "$o" linear 4 "$out/run-5d4260a" 2026160003 uniform full on margin linear
wait "$p"
cargo test "${flags[@]}" --features block-stacker,zero-profile,ordered-bc4 --lib --bin digkiwi-hunt
bash "$j/paired.sh" "$out/run-061b08f" "$o"
python3 -B "$j/check.py" "$o" stress paired
bash "$j/replay.sh" "$o"
export J2_PREFIX="$out/prefix" J2_OUTPUT="$out/recheck"
gzip -dc "$o/u.gz" | sed -n '1,73p' >"$J2_PREFIX"
cargo test "${flags[@]}" --features block-stacker,numeric-probe,ordered-bc4 --bin digkiwi-hunt rescore_joint -- --ignored
gzip -nc "$J2_OUTPUT" >"$out/batches.gz"
python3 -B "$j/rescore.py" "$out/batches.gz" "$o"
```

## 檔案

- data 的 gz 為 JSONL，第一列配置、末列終點。完整路徑按鍵只省略固定的 HD。每個 gzip 對應 JSON 有實際參數、二進位 SHA256、邏輯核心、程序 CPU、牆鐘、KiB 峰值與退出狀態。p0、p1 各五次是固定前綴重播，只有抽查手重新求解。u、m 為原 J1 的全量與 M，baseline、linear 為同一含 L 版的 M，margin0/1、pair0/1 為新來源。CPU 包含啟動和輸出，不含外層 Python 壓縮。
- orders.csv 和 stress.csv 的 actual 記錄真實世界順序，sum 是 5,405,400 組之和。lost2/4/8 計算 U16 首選在哪個階段被淘汰，gap 為最終勝者用全 16 世界計分與 U16 首選的差，含同分換手。strata*.csv 逐手給出不同的 orders 分母。每手先除以各自分母，再加總。batches.gz 保留原批次與 32 批重評的模擬片序和洞、分數、節點、按鍵。
