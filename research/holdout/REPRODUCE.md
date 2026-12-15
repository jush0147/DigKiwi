# 重現與檢查

[事前計畫](PLAN.md) · [測試提交](https://github.com/jush0147/DigKiwi/commit/ca7fa1fc90b84bf30f79fb1807e6dfdac36dee5d) · [工作流程](../../.github/workflows/bc4-holdout.yml) · [實跑紀錄](https://github.com/jush0147/DigKiwi/actions/runs/49466686272)

## 不重跑對局，重建全部統計

使用 Python 3.12、NumPy 2.3.5 和 SciPy 1.17.0，從此目錄執行。請啟用 Python 的 assert。原始計時來自各局的 Runner，換機重跑會改變時間。

```bash
python3 -B frozen.py
python3 -B -m unittest test_protocol test_tails
work="$(mktemp -d)"
OPENBLAS_NUM_THREADS=1 python3 -B tails.py results/games.jsonl.gz "$work"
for table in metrics thresholds paired bootstrap overlap; do
    diff -u "results/$table.csv" "$work/$table.csv"
done
python3 -B dashboard.py "$work" "$work/report.html"
```

用瀏覽器開啟產生的 report.html，可離線切換批次和門檻。dashboard.html 是模板，需要上一步填入數字。

- [games.jsonl.gz](results/games.jsonl.gz) 每列代表一個 seed 和一個模型的兩次獨立執行。seed 為十進位字串，匯入試算表時請保持文字格式。index 是 [固定清單](seeds.csv) 從 0 開始的序號。cohort 與 slot 合起來代表同一批次的同一台機器。first 是先跑的模式。兩份完整輸出各存一個 SHA-256，path_sha256 取自 full 按鍵序列。另附 [建置資訊](results/manifest.json)。
- [metrics.csv](results/metrics.csv) 彙整各模型。le 欄為達標局數，locks 和 dug 是 excluded 時已鎖方塊數與挖行數。reached 計算至少鎖定該顆數的 161 模式局數。at161 由 full 計算第 161 顆時已挖行數，提前結束則取終局。cpu_saved 是 1 減去兩模式總 CPU 時間之比。best_indices 保留並列。分位數採最近秩。
- [thresholds.csv](results/thresholds.csv) 列 161 至 190 每個整數門檻的命中、比例、單一模型與門檻的 Clopper–Pearson 95% 雙側區間和單側上限。分母含所有 seed。161 用 cap_us，其他用 full_us。upper95_at_measured_speed 是單側上限乘實測吞吐量，條件是速度固定。零命中的每次成功成本留白。跨門檻或經選拔後的區間僅供描述，不能解讀成整條曲線同時有 95% 覆蓋率。
- [paired.csv](results/paired.csv) 以同 seed 對原版作配對，列兩方命中、各自獨有和兩方未達。diff_pp 為百分點差。精確雙側 McNemar 檢定用於探索，未校正多個門檻。[overlap.csv](results/overlap.csv) 是追加的兩兩重疊檢查，不改選拔規則。same_stop 要求狀態、鎖定數與挖行數相同。
- [bootstrap.csv](results/bootstrap.csv) 比較挑戰者減原版。以批次分層，對整台機器的所有 seed 與模型成組、有放回抽樣 20,000 次。每次重算總分或命中數除以總 CPU 小時。lo95、hi95 是差值分布的 2.5% 與 97.5% 分位數，另給相同指標跨挑戰者的 Bonferroni 加嚴區間。rate175_pp 以百分點計，cap_runs_h 為 161 每 CPU 小時局數。無觀測事件的重抽樣退化，請改看門檻表的單側上限。獨立驗證是判讀依據，合併批不重做選拔。
- 各表比例以 0 至 1 記錄，標示 pp 的欄位除外。screen 是首批 256，confirm 是另外 768，pooled 是晉級者和原版的 1,024。

## 重跑模擬

需要 Linux x86-64-v3 CPU、Rust、Cargo。從此目錄執行。另建可拋棄的乾淨 worktree，建置時僅在該副本逐一放入五個凍結檔，結束後復原。無需 GPU 或重新訓練。

```bash
study="$PWD"
work="$(mktemp -d)"
git fetch origin research/astra-codex-local-experts
git worktree add --detach "$work/runner" 7945702d43f4b29890558455e2d4617ab03c709b
cd "$work"
python3 -B "$study/build.py" runner bins
python3 -B "$study/run_holdout.py" screen 0 BC4,widefit,contours,merge,rebuild1
```

最後一行執行一個分組，out/ 有每局摘要和壓縮軌跡。每個分組只能跑一次到同一個輸出檔。完整流程見 Actions，初選為 0–39，擴測為 0–59。將初選分組的 jsonl 摘要放在 data/ 後執行 `python3 -B "$study/collect.py" screen`。擴測的名單讀 report/selected.txt，以 confirm 代替 screen，最後將兩批摘要一併交給 `collect.py confirm`。若只想核對單局，在 bins/模型名稱/ 內依序執行兩個指令。

```bash
./digkiwi-hunt 9978763492417008426 uniform 161 on margin
./digkiwi-hunt 9978763492417008426 uniform full on margin
```

## 逐手核驗

每局都用固定 Runner 的 [analyze.py](https://github.com/jush0147/DigKiwi/blob/7945702d43f4b29890558455e2d4617ab03c709b/research/astra_joint/analyze.py) 核對公開預覽、Hold、袋相位、候選排序與非 O 上界。[run_holdout.py](run_holdout.py) 同時比對兩份軌跡的共同前綴，扣除計時欄位與只在 161 模式有的停止上界。

[最佳局](results/logs) 每批每個模型各留一局，並列取最小 index。每局保存 full、161、audit。以下會以 Actions 的 frozen-binaries 再做一次檢查，請將該 artifact 解壓至工作目錄的 ghbins。先將 logs 複製到工作目錄，避免更新封存的 audit 計時。程式會核對執行檔 SHA，若自行編譯的執行檔雜湊不同，請用本機 build.py 產物手動呼叫 audit。audit 會重播所有按鍵、逐手核對公開盤面，並在第 0、60、120 手與最後一批垃圾全部可見時重搜。audit 的 CPU 時間不計入測試。

```bash
# 僅檢查封存的兩種模式和 audit，不需 GH 執行檔
python3 -B "$study/replay_best.py" "$work/runner" - "$study/results/logs" "$study/results/games.jsonl.gz"
# 使用原始執行檔重新回放
cp -R "$study/results/logs" "$work/logs"
python3 -B "$study/replay_best.py" "$work/runner" "$work/ghbins" "$work/logs" "$study/results/games.jsonl.gz"
```
