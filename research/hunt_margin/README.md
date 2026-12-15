# 以 160 顆完成指定的 100 行

基準為 `research/astra-codex-local-experts` 的 [7945702](https://github.com/jush0147/DigKiwi/commit/7945702d43f4b29890558455e2d4617ab03c709b)。從該提交匯出乾淨原始碼，只替換 [models/spatial_bc4.txt](../../models/spatial_bc4.txt)，重新編譯 [digkiwi-hunt](../../blockfish-engine/src/bin/hunt.rs) 後執行同一指令。

```sh
digkiwi-hunt 1234567 uniform 161 on margin
```

| 權重與原始輸出 | 狀態 | 鎖定顆數 | 已挖垃圾行 |
|---|---|---:|---:|
| [原始 BC-4](baseline.jsonl.gz) | excluded | 124 | 67 |
| [本分支 V6](attempt.jsonl.gz) | finish | 160 | 100 |

原版停在還剩 33 行、非 O 供應上限只有 32 顆的局面。表中的 124 是早停位置。新模型在 161 顆上限內完成，保留 1 顆餘裕。

**這是同局訓練、同局驗證。** 離線選示範時已知道這一局後續的方塊與垃圾洞位。權重刻意記住這條路線的盤面特徵，這個成績不能用來估計盲測、其他種子或官方 Jstris 的表現。若規則另要求訓練時隔離測試局，本實驗不符合該條件。

正式執行時，原版模擬器以 seed 造局。搜尋只接收當前盤面、Current、Hold、Next-5、垃圾數與公開資訊推算的袋相位。訓練程式、示範、存檔按鍵與未揭露的真實序列都沒有送入正式搜尋。模擬器、落點與按鍵生成、評分程式、搜尋設定、161 早停規則和模型檔檢查均沿用指定提交。

## 重現驗證

在有該基準提交的 Git checkout 根目錄執行。測試環境為 Linux、Rust 1.75、Python 3.12。驗證只需要 Git、tar、Rust 工具鏈與 Python 標準函式庫。

```bash
python3 research/hunt_margin/verify.py
```

[verify.py](verify.py) 在暫存目錄用 `git archive` 匯出基準，僅複製權重，檢查 SHA-256，建置後從頭搜尋。逐筆對照封存的輸出，只忽略整局與階段計時。再執行 Runner 內建的 `audit`，逐手核對公開狀態，重算第 0、60、120、148 手的按鍵，其餘手重播已記錄的按鍵。手數從零算起。正式成績來自完整搜尋。

也可直接建置本分支。Runner 會比對磁碟權重和編譯時嵌入的位元組，換權重後須重建。

```bash
cargo build --release --locked -p blockfish --features block-stacker,zero-profile --bin digkiwi-hunt
export PATH="${CARGO_TARGET_DIR:-target}/release:$PATH"
digkiwi-hunt 1234567 uniform 161 on margin > run.jsonl
tail -1 run.jsonl
digkiwi-hunt 1234567 uniform audit on margin < run.jsonl
```

封存的完整搜尋末行如下。CPU 時間隨環境變動。

```json
{"cleared":100,"cpu_us":35161397,"pieces":160,"status":"finish"}
```

權重 SHA-256 為 `4ead5d2c29bdbf78ff767ee41b43d4df6e66bcc7d27a07753f00fe31a996c839`。另一個 CLI `digkiwi` 固定驗證原版 BC-4 的 SHA-256，會拒絕此權重。本分支保留該檢查。

## 從示範重建權重

1. 用原始模型的 `uniform full on margin` 完整紀錄取得這一局的方塊及洞位順序。離線以位元盤面搜尋堆疊與 Hold，平時保留 140,000 個狀態，第 80 至 147 手擴到 440,000。選出一條 160 顆的示範，透過引擎落點與按鍵重播。將示範和局部換序存為 [training.jsonl](training.jsonl)。每列記錄落鎖後盤面、手牌、垃圾數、使用的落點與可選的替代落點。實際 Runner 走法可與示範不同。
2. [fit.py](fit.py) 用垃圾上方的佔格、Hold 與相鄰柱高差建立盤面樣本。在相同剩餘行區間合併相近樣本，搭配少量可見垃圾即將耗盡時的近似盤面，產生 V6 隱藏層。保留 119 個盤面單元和 9 個區間單元。
3. [mine.rs](mine.rs) 在離線採樣時關閉第二階段世界搜尋，以取得第一階段候選的特徵。先按目前模型自行落子，再分別沿示範和替代順序採樣。以 L-BFGS-B 最小化帶 L2 正則的平方合頁損失，調整線性權重，拉開候選分差。另針對一次誤判，以最上層可見垃圾洞的位置區別相似盤面。
4. 用下列指令從封存示範重新擬合，逐位元組比對產物。這一步不重做最初的示範搜尋。實測使用 NumPy 2.3.5、SciPy 1.17.0，BLAS 單執行緒。浮點函式庫或 CPU 差異可能影響重新擬合。

```bash
# x86-64-v3
source research/nine/geometry/deploy/env.sh
python3 research/hunt_margin/verify.py --refit
```
