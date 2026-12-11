# 完整 9L 的分歧觀測與排序

前一輪離線找到的 47 顆改善中，有 38 顆可在保留原首手時取得。本輪直接在第二到第六手的合法局面收集替代落點的完整完賽成本，用同搜尋預算比較一般訓練資料與加入分歧局面的資料。[完整 9L 見證](../finite9_teacher/REPORT.md)

## 方法

每個擬合入口取最多兩個有完整省顆見證的首次分歧局面，再取一個一般 BC-4 局面作為對照。擬合入口來自前輪的 16 個來源。見證只決定採集哪個局面，標籤統一比較 BC-4 最終排序的前三個可執行落點。若見證落點不在前三名，記錄候選未覆蓋，仍收集實際可用候選的數據。每個候選固定這一手，在相同三條新取樣的條件式七袋後續中，由原版 BC-4 重新規劃至原九列全清。前綴用合法 BC-4 重播，過程保留盤面、Hold、預覽與袋相位。獨立診斷另取 8 個新入口與每局面四條新後續，完整對局再用另外 32 個入口。

三臂共用凍結 BC-4、H8/B18、4 個 PIMC 世界、相同的有限局殘局分支設定。一般版與分歧版使用相同 ridge、特徵與改選門檻。一般版只用一般局面，分歧版也用首次分歧局面。保留原來 24 個盤面與落子特徵，另加入下一手用 Hold 或不用 Hold 時能挖的最大列數與可挖落點數。這四項只讀合法佇列，並依空 Hold 是否已使用計算預覽位置。模型預估的是對原首選的完賽顆數差，另對超過一顆的最大退步加上固定代價。按完整入口等權擬合，在第 2–6 手且至少剩五列時使用。預測省逾 0.55 顆才改選。

## 局面驗證

擬合共 34 個局面，包含 18 個分歧局面與 16 個一般局面。三個根各跑三條後續，306 條全數清完九列。18 個分歧局面有 12 個的見證落點在可用前三名。新取樣重測時，每個局面取見證落點中在同一批樣本較好的落點。結果 6 個局面省顆、1 個平手、5 個退步，平均多用 0.083 顆。見證落點即使進入候選，原見證的好結果也不一定會延續到新的方塊序列。排序係數在計算獨立診斷和整局成績前已封存雜湊。

獨立診斷共有 22 個局面，其中 14 個是分歧，264 條續局均完賽。9 個分歧局面的見證落點在前三名，實測 5 勝、1 平、3 負，按同批樣本取較佳見證落點後，平均仍多用 0.250 顆。分歧版把顆數差的絕對預測誤差從一般版的 1.554 降到 1.312 顆；預測一律無差的誤差是 1.114 顆。在 39 個實際顆數有差的候選比較中，兩個模型方向答對 26 與 29 個，只傾向原版則是 27 個。兩模型都只在兩個局面觸發改選，改選的實測結果均為一勝一負，22 個局面整體平均多用 0.045 顆。

## 完整 9L 配對

| 入口 | 來源 | 原版 BC-4 | 一般版 | 分歧版 | 分歧版減原版 |
| --- | ---: | ---: | ---: | ---: | ---: |
| fresh9 | 16 | 14.875 | 15.813 | 15.938 | +1.063 |
| cap9 | 16 | 15.188 | 15.188 | 15.375 | +0.188 |
| 合計 | 32 | 15.031 | 15.500 | 15.656 | +0.625 |

三臂 96 局全數完賽。一般版比原版平均多用 0.469 顆，配對 95% 區間 [−0.094, +1.031]。分歧版多用 0.625 顆 [＋0.219, +1.094]，1 勝、24 平、7 負。分歧版比一般版平均多用 0.156 顆 [−0.344, +0.688]，因此較低的局面預測誤差未轉化為整局收益。分歧版在 fresh9 改選 10 手，cap9 改選 6 手。同一批機器的每鎖 CPU 配對比值中位數分別為原版的 0.977 與 1.001。總程序 CPU 秒數為原版 80.31、一般版 81.90、分歧版 82.39，增加的顆數抵銷了每鎖時間的小幅變化。逐局顆數、低顆數分布、節點及記憶體皆在摘要。[配對數據](data/games_summary.json)

各取一個分歧版退步最大的入口，重播同一條實際方塊序列。fresh9 `9515508241` 和 cap9 `9577189293` 均由 14 增至 18 顆。只改第二手，之後一律交回原版 BC-4，兩局都仍需 18 顆。fresh9 多做 1 次普通消行並多留 6 格；cap9 多做 2 次普通消行、少留 4 格。兩組都正好多出四顆的格數帳。這是事後選取的退步診斷，可定位單手造成的損失。[逐手反事實](data/losses.jsonl.gz)

目前的資料顯示，見證局面確實增加了有機會省顆的候選，但三、四條後續估出的改善對新的完整入口不夠可靠。下一輪先固定兩臂落點與局面，增加各自獨立驗證的合法後續，量出平均收益與大幅退步的頻率。優先找出可跨盤面重複、而且尾端代價可控的改選，再評估較強的策略目標或估值架構。這輪未達推進到 100L 的條件。

## 重現

使用純 CPU，Rust 1.85 與 Python 3＋NumPy。模型權重、來源、資源上限、完整落子紀錄與校驗碼均封存。這些是 DigKiwi 模擬器結果，官方客戶端未認證。

```sh
RUSTFLAGS='-C target-cpu=x86-64-v3' cargo build --release --locked -p blockfish \
  --features block-stacker,research-profile --example full_cheese
OPENBLAS_NUM_THREADS=1 python3 research/finite9_divergence/experiment.py label fit \
  research/finite9_teacher/data/main.jsonl.gz /tmp/finite9-divergence-fit
OPENBLAS_NUM_THREADS=1 python3 research/finite9_divergence/experiment.py fit /tmp/finite9-divergence-fit
OPENBLAS_NUM_THREADS=1 python3 research/finite9_divergence/experiment.py teacher /tmp/finite9-divergence-teachers
OPENBLAS_NUM_THREADS=1 python3 research/finite9_divergence/experiment.py label diagnostic \
  /tmp/finite9-divergence-teachers /tmp/finite9-divergence-diagnostic
OPENBLAS_NUM_THREADS=1 python3 research/finite9_divergence/experiment.py diagnostic /tmp/finite9-divergence-diagnostic
OPENBLAS_NUM_THREADS=1 python3 research/finite9_divergence/experiment.py play /tmp/finite9-divergence-full
OPENBLAS_NUM_THREADS=1 python3 research/finite9_divergence/experiment.py summarize /tmp/finite9-divergence-full
OPENBLAS_NUM_THREADS=1 python3 research/finite9_divergence/experiment.py losses \
  /tmp/finite9-divergence-full /tmp/finite9-divergence-losses
```

`label diagnostic` 也可直接讀取封存的 `research/finite9_divergence/data/diagnostic_teachers.jsonl.gz`。教師、擬合標籤、診斷標籤、整局配對與退步重播分別用 223.40、342.65、338.47、244.60 與 9.21 CPU 秒。74 項 Rust 測試通過，啟用與停用分析功能的範例均通過編譯。舊版排序器另用封存種子比對了 16 手輸入、搜尋節點與預測值，結果完全相符。[固定設定](plan.json) · [原始資料](data)
