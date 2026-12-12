# Nine Deep 低顆數擴樣

[GitHub Actions](https://github.com/jush0147/DigKiwi/actions/runs/49013101013) 以 c31f535 的 horizon-v1 固定 16 個新來源，與此前開發來源分開。每個來源 BC-4 和 Nine Deep 各跑一次，兩個單執行緒程序同機，沿用 hunt 的設定，權重雜湊見 full/run.py。每局最多 2,100 CPU 秒、260 顆，每個來源工作上限 40 分鐘。第 14 組遇到執行器中斷，重試仍中斷。[另一次工作](https://github.com/jush0147/DigKiwi/actions/runs/49015195617) 保存了其餘 54 局重播，補跑 14 仍遇到關機。第 14 組不納入下表，避免混合本機時間。前 8 組同時用於 rolling，不能重複計為新來源。

| GitHub 上完成的配對 | 完賽 | 完賽平均顆數 | 最低 | ≤175 | ≤180 | 每次嘗試 CPU 秒 |
|---|---:|---:|---:|---:|---:|---:|
| BC-4 | 15/15 | 186.67 | 178 | 0 | 1 | 454.35 |
| Nine Deep | 14/15 | 192.21 | 179 | 0 | 1 | 576.70 |

Deep 4 勝 2 平 9 敗，含第 9 組頂出。results.json 未完賽記 261 用於配對成本，完賽平均另算。每版只有一個 ≤180，零次 ≤175，沒有足夠證據判斷哪個更容易達到 170 或 161。加上前兩批 24 局及本機先導 2 局，Deep 在這 41 次嘗試僅既有一次 170。這是事後描述，不能當成獨立確認的機率。

全程 CPU、本機模擬 Jstris 9/3 與 180°，未經官方客戶端認證。只用公開盤面、Current、Hold、Next-5、袋歷史。空 Hold 先決定落點。全部留存比賽重播並交叉檢查方塊共同前綴、洞順序、補行、按鍵、袋與搜尋分支。建置見 ../scale/README.md。新跑用空 raw，已有資料直接計分。

```sh
bin=target/release/examples
for i in {0..15}; do python3 research/nine/full/run.py "$bin" "$i" hunt16; done
python3 research/nine/full/score.py "$bin" --actions-only hunt16
```

## 全部 16 個來源

本機以相同策略補跑來源 14（7538740161567732701）。BC-4 185 顆完賽，695.93 CPU 秒，與 GitHub 中斷前輸出的顆數相同。Deep 沒有留下完整重播，記為 interrupted。當時 16 GiB cgroup 的 memory.events 顯示 oom=1、oom_kill=1。缺少事前計數和被終止程序的核心紀錄，不能據此確認是哪個程序耗盡記憶體，也不能推定遠端中斷原因。停止重跑，未另換種子。

全樣本 BC-4 完賽 16/16，平均 186.56 顆。Deep 完賽 14/16，完賽平均 192.21 顆，另有 1 局頂出、1 局執行中斷。兩版各有 1 次 ≤180，未觀察到 ≤175。這是實際嘗試產出，中斷局的潛在成績未知。執行 python3 research/nine/hunt16/check_attempts.py target/release/examples hunt16 可重播 31 局並產生 attempts.json。其餘 CSV 和 results.json 僅報 GitHub 已完整配對的 15 組。
