# 三份研究各自解決了什麼

[本輪結果](README.md) · [重新核算](audit.py) · [原始核對輸出](data/audit.json)

三個分支分開封存。以下連結固定至本次讀取的提交。本文複查的是數學假設、特定證書與輸出，沒有重新進行全部長時間抽樣或策略盲測。

## Opus 5.5 · 313e632b

[結果](https://github.com/jush0147/DigKiwi/blob/313e632bd2a68f27fcb855d29423b328315c9f36/research/math_structure/README.md) · [證明](https://github.com/jush0147/DigKiwi/blob/313e632bd2a68f27fcb855d29423b328315c9f36/research/math_structure/THEORY_zh_TW.md)

* 重跑 5 個 Rust 測試及形狀、核心、軌跡抽取、引理、分類、更新時刻、封閉洞模型與 W1。核對 64 個研究 seed 及歷史 159 的 W1 表，排除計時後一致。64 組的下界平均只多 1.078 顆。當上層只剩格數池，求解器能自由調度格子，原本由遮擋位置造成的準備成本會流失。因此本輪在交界保留每列遮罩。
* 9/3 補行保證 min(3,r) ≤ g ≤ min(9,r)。下個洞存在時一定可見。理論文件額外寫到 r ≤ 9 時已無隱藏洞，這句需要修正為 **g = r 才全見**，r ≤ 3 時有此保證。133 局共 24,909 次落鎖前觀測，剩九行的 249 次中僅 96 次已見九洞，最低只見三洞。這裡數的是觀測，一局可以貢獻多次。此修正不影響「下一洞可見」或使用全洞串作放寬下界的合法性。

## Neon · 4a79cde3

[報告](https://github.com/jush0147/DigKiwi/blob/4a79cde3e0d923a048ab522103c689eec24acbab/research/math_structure/REPORT_zh_TW.md) · [540 局資料](https://github.com/jush0147/DigKiwi/blob/4a79cde3e0d923a048ab522103c689eec24acbab/research/math_structure/results/p4_ld_180g.csv)

* 重跑 study 的 4 個 Rust 測試及原始 CSV 的大偏差分析，JSON 一致。200 題 9L 在相同 30 萬節點限額下由 25 題增至 53 題完成認證。8.502 倍指共同無解預算的幾何平均工作量比。這不能直接換成每手省下的毫秒數。水平鏡射的幾何對稱也不能直接推出含 I 踢牆與出生點的按鍵對稱。本輪逐一檢查非直降落點。
* 四欄三層模型中，25 行、30 顆的成功機率最適策略約為平均最適的 3.03 倍。該模型有獨立片種及溢位恢復等條件。十欄風險偏好實驗未證實深尾改善。經驗分布在觀測極值以外的外推不能作為破紀錄機率。

### 將 7/6 近似補成逐手恆等式

從空 Hold 起算，已鎖 N 顆，挖 D 行，用 P 顆非 O 做準備。h 表示 Hold 非空，e 表示 Hold 為 O。已用到的來源數為 N+h，不包含預覽。令 r = (N+h) mod 7，o 表示最後不完整袋的 r 顆中含 O，r=0 時 o=0。

已鎖 O 數恰為 ⌊(N+h)/7⌋ + o − e。O 無法挖行，每次最多挖一行，所以

$$
6N = 7(D+P) + h-r+7(o-e), \qquad -12 \le h-r+7(o-e) \le 7.
$$

下端用 e ≤ h 和 r ≤ 6，上端用 o=1 時 r ≥ 1。Opus 的 24,909 個公開前綴逐項驗算相等。Neon 540 個終局的彙總表只能驗算準備手守恆與餘項範圍，實測餘項在 −11 至 5。

對已完賽的 100L 而言，P ≤ 33 保證至多 156 顆，P ≥ 36 則一定超過。**只有 34、35 這兩個準備手總數需要再看袋尾及 Hold。** 這不保證一個尚未完賽的盤面有能力維持這個預算。

## 另一份 Astra · 5e8ee951

[極值](https://github.com/jush0147/DigKiwi/blob/5e8ee951bf40ec64e325fde8fa271b26c869b949/research/cheese_extremum/EXTREMA.md) · [刪行下界](https://github.com/jush0147/DigKiwi/blob/5e8ee951bf40ec64e325fde8fa271b26c869b949/research/cheese_extremum/DELETION.md) · [抽樣](https://github.com/jush0147/DigKiwi/blob/5e8ee951bf40ec64e325fde8fa271b26c869b949/research/cheese_extremum/SAMPLING.md)

* 重跑預設 `verify.sh`，包含 115 與 272 的引擎證書、5,040 種首袋、下界與五個測試。採封存樣本統計，沒有重跑 16,777,216 組抽樣。指定片序及洞序時 115 已有上下界。固定 1、0 交替洞序時最少 272，這只證明該特定洞串。固定序列、預知隨機序列與公開資訊三者的量詞不同。
* 首袋查核表中 4,800 種符合開局規則，全部落在本輪獨立逆推的覆蓋集合內。原 100L 的 16 個交界盤面也逐一相符。原文的一個固定成功事件約為 1.935 × 10⁻¹⁵⁵。本輪容許更多袋序、洞序與按鍵，擴大了可證明的事件。兩者都是極小的構造下界。
