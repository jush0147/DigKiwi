# Nine Deep 的 170 顆是否值得追？

本次先做兩個新來源的同機成本試跑。來源由 full/run.py 的 hunt-v1 確定，索引 0、1，未用於訓練。每局限 2,100 CPU 秒、260 顆，完整玩到結束。A 是正式 BC-4，D 是打出 170 的 Nine Deep，反覆將當前所有可見垃圾視作有限任務。兩組實局都是 100L 9/3 補行、180°、Current、Hold、Next-5。空 Hold 先承諾落點。使用本機模擬器，未做官方客戶端認證。全數通過輸入重播、同來源洞序、7-bag、補行和搜尋分支檢查。

| 組別 | 第 0 局 | 第 1 局 | 每局 CPU 秒 | 每顆 CPU 秒 |
|---|---:|---:|---:|---:|
| BC-4 | 179 | 183 | 1,134 | 6.27 |
| Nine Deep | 184 | 190 | 1,252 | 6.70 |

只測了兩對，無法估計極低顆數機率。兩組合計約 1.33 CPU 小時。這台機器的成本比舊批次高，未延伸到大規模試刷。results.json 的兩點重抽區間只反映這兩局。第 0 組使用另編入 numeric-probe 的版本，沒有傳 probe、numeric 或 batch 參數，未啟動探測。第 1 組使用標準 zero-profile 建置。

## 回查舊 PB

gaps.py 以每次挖掉一列為界，算下一次挖掉一列前有幾顆未挖垃圾，包含清普通行。refill 第 09 局從第 10 至第 91 列，D 花 139 顆，A 花 164 顆。D 有 46 次直接挖、25 次準備一顆、7 次準備兩顆、4 次準備至少三顆。A 分別為 42、18、13、9 次。最後一類合計 D 花 18 顆準備，A 花 38 顆。其餘 23 局舊 D 在此區段平均花 159.35 顆，其中長準備合計平均 31.17 顆。這是事後分解，不能推論限制連續準備手就能改善成績。

合併 full、refill、hunt 各 26 局，D 有一次 ≤170、一次 ≤175，A 有零次 ≤170、兩次 ≤175。尚不能證明 D 更適合刷紀錄。下一輪應固定版本、分開報告每 CPU 小時的低顆數命中數，避免用挑過的最佳紀錄估算成功率。

## 重現

建置指令見 ../scale/README.md。第 0 組可另加 numeric-probe 特性。從 repo 根目錄執行，已有原始檔時直接從計分開始，勿覆寫。

```sh
bin=target/release/examples
python3 research/nine/full/run.py "$bin" 0 hunt
python3 research/nine/full/run.py "$bin" 1 hunt
python3 research/nine/full/score.py "$bin" hunt
python3 research/nine/hunt/gaps.py
```
