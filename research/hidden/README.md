# BC4 隱藏層實驗

在 seed 1234567 的本機 Jstris 100L 模擬中，`contours-0.80` 用 **172 顆**完賽。原始 BC4 是 181 顆，上一輪 `widefit` 是 173 顆。**151 組新權重都沒通過 161 顆門檻**。同一個 seed 用於挑選與驗證，成績只代表這個測試案例。未作官方客戶端認證。

[全部紀錄](results.csv) · [161 早停](result.jsonl.gz) · [完整局](full.jsonl.gz) · [重播核對](audit.jsonl.gz)

## 隱藏層改了什麼

起點為 [8585e88e 的 173 顆模型](https://github.com/jush0147/DigKiwi/blob/8585e88e0465d49abcd673e8002887ca4b4ffe02/models/spatial_bc4.txt)。所有改動均以人工指定的公式產生。沒有重新訓練。保留 64 × 32 架構、特徵正規化、線性項、最終輸出權重與偏差。以下索引從零開始。

| 位置 | 改動 | 用意 |
|---|---|---|
| 第一層輸入矩陣 | 將稀疏特徵 249–280 進入單元 22、36、43、60 的 128 個權重乘以 0.8 | 降低前兩個開放垃圾洞周圍三欄高度輪廓對這四個單元的影響 |
| 第一層偏差 | 這四個單元各減 0.072 | 讓較弱的輸入更難通過 ReLU6 的零門檻 |
| 第二層輸入矩陣 | 將上述四個單元連往 4、14、19、22、25、29 的 24 個權重乘以 1.52 | 放大通過門檻後送到這六個單元的訊號，保留連線正負號 |

用指定 Runner 的特徵抽取器讀取 [J1](https://github.com/jush0147/DigKiwi/tree/7945702d43f4b29890558455e2d4617ab03c709b/research/astra_joint/data) 的另兩局，共 381 個公開盤面。以當時 Hold、殘袋遮罩與可見盤面估算各層反應。逐個將神經元輸出歸零，量測飽和函數後的殘差改變。第一層 43、36、22、60 的平均絕對影響最大。第一層另有 15 個、第二層有 19 個在這批盤面上從未啟動。我們也試過改造這些單元來辨識連續挖行機會。這些觀察僅涵蓋兩局的實際盤面，搜尋中可能出現不同的啟動模式。分析使用 NumPy 浮點運算，正式成績取自 Rust。

## 分開測試各項改動

| 版本 | 相對於 widefit 的變更 | 161 停點／挖行 | 完賽顆數 |
|---|---|---:|---:|
| widefit | 上一輪基準 | 138／79 | 173 |
| threshold | 只減第一層偏差 | 138／79 | 173 |
| links | 只放大第二層連線 | 132／73 | 179 |
| contrast-0.80 | 同時使用上述兩項 | 138／79 | 172 |
| coupled | 再將四個單元的所有輸入乘以 1.22 | 130／71 | 183 |
| peaks-0.80 | 在 contrast 上將十個堆疊特徵連向四個單元的權重乘以 0.8 | 138／79 | 172 |
| contours-0.80 | 在 contrast 上將 32 個洞口輪廓特徵連向四個單元的權重乘以 0.8 | 138／79 | 172 |

三組同為 172 顆。選 `contours-0.80` 是因為它直接修改了兩層連線，且在第 146 顆讓兩個 S 落點分出高下。相對於 `widefit`，前 145 手按鍵相同。第 146 顆原本兩個落點的分數為 1355 與 1348，分數越低越好。只用 `contrast-0.80` 為 1340 與 1340，加入輪廓調整後是 1340 與 1341。兩者最後採取相同的按鍵序列，不能將省下一顆歸功於輪廓權重本身。

在第 138 顆後，還有 21 行、最多 20 顆非 O 可挖行，Runner 已判定 `excluded`。另跑 `full` 到第 161 顆，入選版已挖 93 行，上一輪為 94 行。入選版用後續 11 顆完成最後 7 行。這次只改善尾局，若要通過 161，必須在更早的決策就改變路線。

## 試驗範圍

- [第一批 Actions](https://github.com/jush0147/DigKiwi/actions/runs/49415552823) 測試 16 種接線、各 4 個強度。涵蓋條件式獎勵、兩層組合判斷、局部輪廓與既有神經元。
- [第二批 Actions](https://github.com/jush0147/DigKiwi/actions/runs/49415989989) 測試 12 組以剩餘行數控制第二層反應的設計，各設 4 個起點。
- [第三批 Actions](https://github.com/jush0147/DigKiwi/actions/runs/49416875380) 追加 24 組輸入改動。另跑 40 個完整局，包括第一批停點已挖至少 79 行的 16 組，及第二批從剩 25、40 行介入的 24 組。
- 本機另測 15 組，包含對照、局部特徵放大與條件式接線。另有獨立的續跑工具重播部分早停路線以篩選完整局，表內只記錄未修改 Runner 從第一手開始的結果。合計 151 組各跑指定命令，45 組有完整局。CSV 的空白表示沒有正式完整局成績。GitHub 和本機的同一組重跑只算一次。CPU 時間取自各組 161 指令，跨機器數字僅供列帳。
- 測試使用純 CPU、Current、Hold、Next-5 與公開資訊。seed 僅交給模擬器。沒有讀取真實未揭露的方塊或洞位，也沒有將路線寫入模型。Runner 的 `audit` 會重播所有按鍵並在指定回合重新搜尋。

## 重現

從分支根目錄執行。Python 3.10 以上與 NumPy 用於離線分析和重建實驗，不是遊戲推論相依套件。

```bash
set -eu
python3 -B research/hidden/verify.py
git fetch origin research/astra-codex-local-experts
runner="$(mktemp -d)"
git worktree add --detach "$runner" 7945702d43f4b29890558455e2d4617ab03c709b
PYTHONPATH=research/hidden python3 -B -c 'import brain, sys; sys.stdout.buffer.write(brain.make(brain.parent_weights(), "contours", 0.8))' > "$runner/models/spatial_bc4.txt"
export RUSTFLAGS='-C target-cpu=x86-64-v3'
(
  cd "$runner"
  cargo build --locked --release -p blockfish --features block-stacker,zero-profile --bin digkiwi-hunt
  bin=target/release/digkiwi-hunt
  "$bin" 1234567 uniform 161 on margin > capped.jsonl
  "$bin" 1234567 uniform full on margin > full.jsonl
  "$bin" 1234567 uniform audit on margin < full.jsonl > audit.jsonl
)
```

另行重算[神經元影響表](neurons.txt)時，將探針當作獨立範例編譯。以下沿用上面的 worktree。

```bash
cp research/hidden/hidden_probe.rs "$runner/blockfish-engine/examples/hidden_probe.rs"
(
  cd "$runner"
  cargo build --locked --release -p blockfish --features block-stacker,zero-profile --example hidden_probe
  gzip -dc research/astra_joint/data/full-{0,1}-j.gz | target/release/examples/hidden_probe > states.jsonl
)
python3 -B research/hidden/activation.py "$runner/states.jsonl"
```
