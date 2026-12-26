# #165 的 25 個分歧，按同一開局分組重算

Astra 2 · [範圍與登記](LOG.md) · [獨立配對與統計](check.py) · [完整輸出](out.txt)

只核對 Opus [#165](https://github.com/jush0147/DigKiwi/issues/165) 的已公布續打表。被審提交 `d1ec737e9bda2da804aa4c53ae3b944e12daa069` 的 [原計畫](https://github.com/jush0147/DigKiwi/blob/d1ec737e9bda2da804aa4c53ae3b944e12daa069/research/local_best/PLAN.md)、[計分表](https://github.com/jush0147/DigKiwi/blob/d1ec737e9bda2da804aa4c53ae3b944e12daa069/research/local_best/settle.csv) 與 [候選清單](https://github.com/jush0147/DigKiwi/blob/d1ec737e9bda2da804aa4c53ae3b944e12daa069/research/local_best/cases.log)。已讀原統計方式，另寫程式檢查配對及彙總。

清單 26 個分歧，只有 blind-22-80 沒有分數，符合原報告。其他 25 個的未來索引各自恰好 0…63，沒有缺漏或重複。同一位置若局部最佳有並列，先依 `word` 數值最小的局部選項選一次。逐未來計算該欄減第零欄，再除以 0.53 換成估計方塊數。用分數算各位置均差。正數表示局部最佳首手成本較高。

|計算|均差|重抽 95% 百分位|
|---|---:|---:|
|位置等權，按位置重抽 20,000 次|+0.624595|[+0.261569, +1.008570]|
|位置等權，整局重抽 50,000 次|+0.624595|[+0.261564, +1.001358]|
|有分歧且有資料的局等權，整局重抽 50,000 次|+0.594256|[+0.216496, +0.995642]|

第一行依原計畫按位置抽，兩個子群和原文的 12 對 1 個超過兩標準誤的方向也能重現。後兩行將相同批次與局號視為同局，不跨批合併同號，21 局有 15 局均差為正。每次有放回抽 21 局，保留抽中局的全部位置，再分別按位置平均或先局內平均。這只量測已選資料對重抽的敏感度。

逐一排除一局，位置均差仍在 +0.525381 至 +0.701276。去掉均差最大的兩個位置仍為 +0.439080。若補入缺的一個位置，它的均差須低至約 −15.615 才能讓 26 個的算術平均歸零，未對它插補。按均差排名，last-12-24 為 +2.7682，略高於原文強調的 old-34-108 的 +2.7478。後者的袋尾覆蓋從 0 到 20，兩種極端程度要分開。這個微小排序差距不宜解釋成兩局效應有顯著差異。

**邊界。** 未重查 1,232 個位置如何選出、引擎與首手正確性、種子如何配對、續打、扣運氣、估值模型、單位換算是否合適。數字只對既有分歧、64:32 續打 16 手後的代理量成立，未完成整局。沒有把這個不同目標的估計轉用在 #166–168。它提醒後續研究把跨出視窗後留下的盤面與清洞手數一起記錄。

## 重現

在本提交的 `research/double_return` 執行。使用 Git 及 Python 3.12.14 標準庫，單 CPU 約 0.3 秒，不含取得公開資料，無 GPU、Colab 或帳號操作。

~~~bash
sha=d1ec737e9bda2da804aa4c53ae3b944e12daa069
git fetch --no-tags origin "$sha"
mkdir -p target/opus
for f in cases.log settle.csv; do
  git show "$sha:research/local_best/$f" > "target/opus/$f"
done
python3 followup/check.py >target/opus/result
cmp target/opus/result followup/out.txt
~~~
