# 完整有限 9L 的剩餘成本模型

前幾輪針對單手改選，已找到能跨兩批新方塊後續省顆的局面。本輪將完整 9L 的完成成本用於訓練搜尋估值，並以完整對局決定模型是否改善。若未見 fresh9 與 cap9 都獲益，再用原本 100L 規則測直接泛化。[前一輪 9L 配對資料](../finite9_proposal_sampling/REPORT.md)

## 模型與資料

使用五份封存的合法 9L 資料，有原版 BC-4 完整局及相同後續的分岔續局。分岔可固定一手作干預，狀態標籤從下一次合法觀測開始，後面由 BC-4 清完原九列。以實際還需要的鎖數為目標，保留空 Hold 的新資訊、袋相位、盤面和預覽。包含省顆與退步的分岔。全資訊見證的後續動作沒有作為模型標籤。

學習 BC-4 估值的線性校正，損失各半用於同垃圾列數內的剩餘成本差，以及同一可見局面、同一套抽樣後續的成對後狀態。按入口等權，按來源分割擬合與診斷。只調整指定的既有幾何特徵，原有總垃圾、可見垃圾、稀疏與神經網路權重保留。模型以相同運算流程供主 beam、PIMC 和其他原版估值分支使用，無新增推論層或候選搜尋。開發試驗只比較同一校正的 25% 及 50% 強度。

完整對局配對使用同一純 CPU 搜尋。cap9 造局由原版 BC-4 統一處理，兩臂同一局面、Hold、預覽及袋相位。fresh9、cap9 均清完完整原九列。開發組各 8 個入口，依整局均值選一份校正並凍結。正式留出組各 24 個新入口，與開發、訓練及過去實驗的來源分開。若 H8 在兩類均改善、平均至少省 0.25 顆、配對區間上端小於零、完賽率無下降並且每鎖 CPU 增幅在 10% 內，就用 H10 強度在另一批入口複驗。H10 仍支持時，原權重與同一份新權重跑正式 100L 的全局補行與真正殘局。這會測有限 9L 的改進是否能直接泛化。

## 結果

資料經去重後含 2,560 條完成軌跡、29,631 個不同可見狀態、33,730 個狀態標籤及 750 個同垃圾列數的配對標籤。以來源分成擬合 206、離線診斷 50。在診斷來源中，50% 校正使相同列數內的相對成本 MAE 從 1.179 降至 1.113 顆，成對成本差 MAE 從 2.146 降至 2.084 顆。在有真實成本差的 119 個配對裡，方向命中從 74 增至 87。這些是對既有合法續局的估值測試。

### 完整 9L

開發組中，25% 校正在 fresh9 省 0.125 顆，在 cap9 多用 0.375 顆，等權 +0.125。50% 校正在兩類分別是 −0.625 與 +0.500，等權 −0.063。依預定規則凍結 50% 版，保留原版 BC-4 作配對。

| 新入口 | 配對 | 原版平均 | 校正平均 | 校正減原版與配對 95% 區間 | 勝／平／負 |
| --- | ---: | ---: | ---: | ---: | ---: |
| fresh9 | 24 | 15.500 | 15.417 | −0.083 [−0.458, +0.250] | 4／16／4 |
| cap9 | 24 | 15.542 | 15.708 | +0.167 [−0.125, +0.500] | 3／16／5 |
| 合計 | 48 | 15.521 | 15.563 | +0.042 [−0.188, +0.271] | 7／32／9 |

兩臂全部完成。fresh9 最低從 13 降到 12 顆，cap9 的最低同為 12。校正改變了 30 個來源的逐手輸入。每鎖 CPU 增加 5.5%，總 CPU 91.37 秒增至 96.67 秒，搜尋節點增加約 13.6%。這反映相同的預算設定下估值改變了實際展開的根數與盤面。開發及留出各消耗 94.14、188.04 CPU 秒。[開發數據](data/develop_summary.json) · [留出數據](data/heldout_summary.json)

帶堆疊的 24 局平均到第六列多用 0.250 顆，完賽多用 0.167 顆。普通消行數兩臂相同，新增的 4 顆合計對應末盤多留 16 格。fresh9 合計少用 2 顆，對應多 1 次普通消行及少留 18 格。這是格數守恆的盤面帳，標明差異在哪個部分出現。[逐手資料](data/heldout.jsonl.gz)

完整 9L 未達預定省顆門檻，H10 複驗及 100L 遷移階段維持封存。這一輪測的是在原版搜尋中替換整局估值，較準確的合法續局預測未提高新入口的完賽表現。需要先取得 9L 的實際改進，才能用同一模型檢驗 100L 的規則與數學泛化假說。[門檻查核](data/heldout_gate.json)

## 重現

純 CPU，Rust 1.85、Python 3＋NumPy。最多四個 worker，時限、種子、來源與模型校驗碼均可查核。官方網頁客戶端仍未認證。

```sh
RUSTFLAGS='-C target-cpu=x86-64-v3' cargo build --release --locked -p blockfish \
  --features block-stacker,research-profile --example full_cheese
export OPENBLAS_NUM_THREADS=1
p=research/finite9_value/experiment.py
python3 "$p" fit /tmp/9l-value-fit
python3 "$p" play develop /tmp/9l-value-develop --jobs 4
python3 "$p" summarize develop /tmp/9l-value-develop > /tmp/9l-value-develop-summary.json
python3 "$p" select /tmp/9l-value-develop-summary.json > /tmp/9l-value-chosen.json
chosen=$(python3 -c 'import json; print(json.load(open("/tmp/9l-value-chosen.json"))["arm"])')
python3 "$p" play heldout /tmp/9l-value-heldout --chosen "$chosen" --jobs 4
python3 "$p" summarize heldout /tmp/9l-value-heldout --chosen "$chosen" > /tmp/9l-value-heldout-summary.json
python3 "$p" gate heldout /tmp/9l-value-heldout-summary.json --chosen "$chosen"
```

74 項 Rust 測試及分析功能開、關兩種編譯檢查均通過。用上一輪封存種子比對原版模式的 16 手，動作、盤面、挖行與搜尋節點相符。封存資料可由 `summarize` 直接重算。[設定](plan.json) · [模型與資料](data)
