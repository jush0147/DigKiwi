# DigKiwi 第六次獨立研究｜Nine 的九列能力能遷移到百列嗎？

> [P1 證書範圍更新](nine/p1/README.md)　第 19 題已另補逐格下降負證。route_bank 的 40 筆與 scale 的 28 筆物理最短認證仍限舊動作集合。

**交給 GPT-6 Pro 的證據報告與審查委託** · 2026-12-13 · 繁體中文
[程式與資料快照](https://github.com/jush0147/DigKiwi/tree/feee28c9637e5cc93218b793c549c29e7961ffe7/) `feee28c9637e5cc93218b793c549c29e7961ffe7` · 分支 `research/astra-codex-local-experts` · 獨立起點 `bfc1867`

本報告整理本分支自零訓練對照到最新決策樹的證據。前五次審查僅作背景，不納入其他平行分支尚未核對的結論。若只能讀本文，先看第一、四、七、八節。若能存取 GitHub，請依文內固定版本連結覆核。本文是給第六次獨立審查的輸入，尚未經該審查。

## 一、請先獨立判斷的問題

最終任務是在純 CPU、Jstris 100L Cheese Race、9/3 補行、180° 旋轉、Current + Hold + Next-5 的限制下，提高**單局在 161 顆以內完成**的機率。162 是專案採用的突破門檻。也要記錄每局計算成本。當前研究優先改善同一局內的決策，讓同一策略跑更多次是另一個問題。

玩家的直覺是，100L 同時最多看見九列垃圾，擅長完整有限九列的模型也許可以反覆解決持續補行的局面。這個直覺至少包含三個可分開驗證的命題。

| 命題 | 目前最強證據 | 判斷 |
|---|---|---|
| 能否讓完整有限 9L 比 BC-4 更省顆數？ | 160 對新題，Nine Deep 平均少 0.28125 顆，CPU 少 23% | **在乾淨開局的平均值上有支持**。改善集中於減少高顆數局 |
| 每步把可見垃圾當最後一批，能否保留 100L 能力？ | 同規則四批中，兩邊完賽的 40 對，Nine Deep 平均多 5.525 顆 | **目前實作有明顯落差**。跨批事後統計，另有頂出及中斷 |
| 有限題學到的估值，配上持續補行，能否成為更強的 100L 核心？ | 固定 Nine，一般搜尋加入補行與延續估值，12 對全勝有限版。對 BC-4 的 52 對平均仍多 1.65 顆 | **可用且便宜，強度與訓練因果尚未證實**。未建立等效性，更沒有 161 成功率優勢 |

另有一個局部結果值得獨立核對。在某個剩九手預算的決策上，Nine 將兩個動作評為同分，但在「全局 14 顆內完成九列」這個特定目標下，兩者配合最佳合法後續政策的成功機率分別為 **7/14 與 12/14**。此例有正反證書，也有嚴重選題偏差。自然跑出的 29 次並列第一，單次改選沒有一次省顆數。不要據此預設必須做精確求解器。

**請審查者先提出自己的解釋。** 我們最想知道的是有限訓練與持續決策之間缺了什麼、哪一項假設最有可能錯，以及下一筆 CPU 預算最值得用在哪個能改變判斷的實驗。允許推翻整條研究方向。

## 二、遊戲、資訊和證據口徑

### 規則與合法資訊邊界

- 本分支以庫內 `Config::jstris_100l` 和 `Ruleset::jstris_180` 為準。設一次落鎖消行後可見垃圾為 g、全局剩餘為 r。沒清任何行時補 min(9−g, r−g) 列。只清普通行時不補。有挖垃圾時，僅 g < 3 且 r > g 才補一列。有限題從指定垃圾數開始，沒有後續供應，挖完即止，不必清空上層方塊。
- 相鄰垃圾洞不同，四連方塊連通，不能穿過上層單格洞再填不同欄的下一個洞。此模型下一次落鎖最多挖一列，可以同時清普通行。100L 要在 161 顆內完成，至多有 61 次落鎖沒有挖垃圾。清上層、整理盤面都可能值得花這筆預算。此下界依賴洞位與盤面不變量。
- 策略可用完整堆疊、可見洞、Current、Hold、Next-5、公開歷史與由此推出的袋相位。空 Hold 第一次交換會額外推進一顆，必須承諾交換後才可用新預覽。Nine formal 通常連落點都先承諾，下一手才利用新資訊。曾測試交換後立即重算的分支，須另外比較。模擬器使用 seed 產生真實環境，搜尋不能查詢 seed、未揭露的出塊或洞位。候選比較共用由公開資訊抽出的後續，不能拿真實後續挑動作。
- 同題共用的是同一套來源與出塊順序。因空 Hold 時機不同，某一鎖的 Current 可以不同。完整對局每次重新觀測，不把下游不同盤面當相同決策。盤面合流還要核對頂線、Hold、Current、預覽、抽取數、袋遮罩與垃圾狀態，在持續任務另需確認補行來源進度。
- [規則核對](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/wp_jstris_rules/REPORT.md) 曾比對兩條官方重播共 329 步。這不構成全部規則、官方 PRNG、輸入時序或新策略的客戶端認證。[歷史 Oracle](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/wp_phase5_compat/REPORT.md) 的 160、161 顆是全資訊固定來源物理見證。至此**尚無本分支合法策略達成 ≤161 的證據**。

### 請分開閱讀四種數字

1. **完整策略實測**。凍結候選，獨立來源同題各走到結束。顆數越低越好。配對差通常取候選減基準。CPU 是程序時間，含哪些診斷依各批而異，與牆鐘和 Actions 計費不同。比較優先採同批同機數字。
2. **事後路線**。同一出塊下有更短且可重播的按鍵，代表存在一條路。看完結果才挑出的最佳路線，不能直接當成一套事前可用的政策。
3. **固定來源最短性**。找到 k 顆見證，並排除所有更短預算，才稱該來源最短。這個對手可以預知出塊。某一合法策略偶爾達到此下界，不表示它在其他後續上也會選對。
4. **最佳合法政策的條件成功率**。每步只能依當時可見資訊決策。若兩條樣本到某一手還無法區別，該手必須相同。對每條未來各自找一條路再平均，通常只是上界。第七節同時建立下界和上界。

有限題常用 48 鎖止損，未完成時部分分析記 49。100L 部分批次以 260 鎖為限、失敗記 261。兩個懲罰值都不是完賽顆數。頂出、達上限、CPU 或機器中斷須分開列。下文的百分位區間沿用各批按來源配對重抽，多為一萬次。探索性比較未普遍校正多重檢定。區間跨零不代表兩者相等。

## 三、從 BC-4 到 Nine，究竟學到了什麼？

### 3.1 先拆開「局部」一詞

[凍結 BC-4 試驗](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/zero_local/REPORT_zh_TW.md) 使用八個來源，三版都打完整 100L，保留實局補行。A 正常規劃全局。B 在模擬中只清可見垃圾，僅由環境旗標在真正尾局開專用搜尋。C 允許提前使用有限求解器。

| 主試驗 | 平均顆數 | CPU 秒／局 | 平均節點，百萬 |
|---|---:|---:|---:|
| A | 186.50 | 633.95 | 95.37 |
| B | 191.75 | 659.44 | 95.99 |
| C | 194.75 | 1,002.73 | 405.74 |

B、C 主試驗同時改了空 Hold 時序。用同八題統一為原時序，平均依序為 186.50、190.88、194.75。B 減 A 為 +4.38 顆，95% 區間 [+1.25, +7.38]。這組負面結果仍混合補行、終止目標、尾局特徵和搜尋控制，不能解釋為「模型必須知道還剩 73 列」。

[只變數值的對照](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/numeric_remaining/REPORT_zh_TW.md) 重用八條 A 軌跡共 24 個中盤。凍結 BC-4 的 dense[0] 在 MLP 權重為零，線性係數約 1.6797075。挖掉 d 列後，把 R−d 改成 C−d，其他特徵相同的普通葉都平移 1.6797075 × (C−R)。精確實數且同類葉排序時可消去。保持真實物理、終止、抽樣種子與分支，分別令 C 為 53、73，最終按鍵均為 0/24 改變，但前十名順序或成員有 1、3 次不同，節點數有 23、24 次不同。量化、門檻及特殊葉仍可能耦合。這只支持繼續研究「不知道全局長度、仍會模擬補行」的核心。

[早期完整九列](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/astra_9l/REPORT_zh_TW.md) 另測過清障成本修正。24 個新來源含不同預放堆疊、Hold 與袋相位，平均 17.92 變 18.38，4 勝 13 平 7 敗。另八個自然九列入口逐題持平，與其 100L 來源相依。這項修正尚未先建立九列優勢，不能用來否定遷移。

### 3.2 已知窗口與精確搜尋

非空 Hold 時有七顆已知片，對所有候選保證前六次落鎖不必用未知片。空 Hold 時有六顆，保證五次。適當保留 Hold 有時能用完全部已知片，袋尾也可能推得下一顆。這些窗口以有限無補行、正常出生和清垃圾即止為前提。窗口外沒找到路，不能當不可行。

[逐鎖搜尋](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/known_window/REPORT_zh_TW.md) 每手以新觀測比較舊計畫和新計畫，優先已知窗口內挖最多列，再選最短。四題中兩題勝、一題負、一題達 48 鎖仍剩六列。[高額度異常重播](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/stall_replay/REPORT_zh_TW.md) 另有一題確實只挖了兩列，BC-4 從同一入口用 22 顆完成。這暴露了局部目標和留給下一手的盤面品質問題。沒有證據把責任全部歸給算力。

[逐手挑戰 BC-4](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/bc4_challenge/REPORT_zh_TW.md) 在四個新題中，原版為 15、15、13、16 顆，混合版為 15、21、22、15 顆。比較對象是強制 BC-4 首手後允許的接續，BC-4 沒有提供一條承諾走完的全局路線。即使證明窗口內挖得更快，仍可能在整題輸掉。[兩列機率案例](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/finish_probability/REPORT_zh_TW.md) 更提供反方向證據，八手內完成的最佳合法機率，BC-4 首手為 1，挑戰者在 1/5 到 9/10 之間。

### 3.3 示範是怎麼來的

- [早期一千筆](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/paired_training/REPORT_zh_TW.md) 是落點配對。有一方能在指定窗口完成，另一方被排除。部分來源由寬 12、無 PIMC 和專用尾局的輕量 BC-4 產生，不能稱為一千條勝過正式 BC-4 的完整路線。
- [完整路線庫](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/route_bank/README.md) 改用 800 個來源、正式 BC-4 基準。枚舉開局及沿原第一步後的不同落點，用啟發式續走等方法共試 75,902 條候選。原版總計 11,704 顆，事後逐題最佳 11,112 顆。348 題變短，其中 106 題還證明固定來源最短。另有 175 題原版已最短，277 題未改善且未定。收入 523 題，產題與初查約 110,953 CPU 秒。額外物理搜尋找到的全資訊路線沒有列入訓練。
- [BC-4 微調](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/route_fit/README.md) 的 64 題原版平均 14.484，route-v1 為 14.547。示範能重播與學習後能泛化是不同問題。事後依真實出塊挑最短示範仍然會產生選擇偏差。

[配對訓練](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/route_fit/v2/README.md)、[多解和可調參數量](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/route_fit/multi/README.md)、[正則化](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/route_fit/reg/README.md) 也未建立穩定優勢。例子是 96 題多解版的 122 與 2,202 個可調參數分別平均 14.458、14.469，對照 14.531。[另 120 題比較損失函數](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/route_fit/loss/README.md) 時，原版與共同訓練都用 1,759 顆，只模仿用 1,770，只預測顆數用 1,767。各批使用不同面板。

### 3.4 Nine 的可歸因範圍

[Nine v1](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/README.md) 從隨機權重初始化，不載入 BC-4 的分數或權重。沿用物理、候選生成、搜尋與 BC-4 衍生示範。523 題加上並列路線共 603 條，7,636 個非末手決策，357,891 個候選。每題等重，先以 418 題訓練、105 題選輪，再用全體重訓。每特徵 16 維嵌入，加總後用一個線性項和 15 個 softsign 項估計額外準備手。讀取各列洞與洞距、堆疊及可用片種等。搜尋能看預覽順序，原估值的片種集合會丟失部分順序和重複資訊。分類交叉熵鼓勵示範落點，Huber 回歸預測示範剩餘顆數，其他候選沒有完整反事實標籤。

| 有限 9L，同批比較 | BC-4 | Nine v1 | Nine v2 | v1 Deep | v2 Deep |
|---|---:|---:|---:|---:|---:|
| 120 題，平均顆數 | 14.575 | 14.658 | — | — | — |
| 同批 CPU 秒／局 | 48.641 | 6.566 | — | — | — |
| 80 題，平均顆數 | 14.6875 | 14.6250 | 14.6125 | 14.3375 | 14.3500 |
| 同批 CPU 秒／局 | 49.67 | 6.57 | 6.76 | 36.14 | 36.99 |

120 題相同 formal 參數下，v1 對 BC-4 的平均差區間 [−0.142, +0.308]。CPU 差異遠大於節點量差異。[v2](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/self/README.md) 加入 320 個新來源，每題由 v1 以三種抽樣設定各打一局，保留事後最短且去重的示範，合計 843 題。新 80 題標準搜尋 v2 減 v1 為 −0.0125 [−0.2625, +0.2875]。Deep 沿用同代權重，將抽樣從 6 或 10 增至 18 或 30，兩個寬度從 36、20 增至 72、40。v1 Deep 對 v1 少 0.2875 顆，區間 [−0.5500, −0.0500]。沒有分離寬度與抽樣的貢獻。

### 3.5 最值得信任的有限九列成績

探索後鎖定 v1 Deep 與 BC-4，用 [160 個新來源](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/self/confirm/README.md) 單獨確認。每題由無上層堆疊、空 Hold 的完整 9L 開始。全數完賽。以下可從[逐題表](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/self/confirm/test.csv)重算。

| 指標 | BC-4 | Nine Deep |
|---|---:|---:|
| 總顆數／平均 | 2,333／14.58125 | 2,288／14.30000 |
| 中位數 | 15 | 14 |
| ≤12／≤13／≥17 | 17／44／20 | 19／49／10 |
| CPU 秒／局 | 50.980 | 39.274 |
| 回報節點總量 | 28.65 億 | 144.20 億 |
| 10 至 20 顆各自局數，含零 | 1, 1, 15, 27, 33, 43, 20, 10, 8, 0, 2 | 1, 1, 17, 30, 37, 44, 20, 6, 3, 1, 0 |

Deep 37 勝 103 平 20 敗，配對平均差 −0.28125 [−0.48125, −0.09375]，通過事前判準。以 14 顆拆解 45 顆淨收益，高於 14 的超額少了 38 顆，低於 14 多省 7 顆。能確認的是這套估值與搜尋組合的平均改善。不能當成單獨訓練效果，不能乘以 100/9，也未驗證自然中盤或極端左尾。

## 四、轉到 100L 後，哪一部分失效？

### 4.1 名稱對照與最有解釋力的實驗

以下版本全程使用同一局的真實補行與上層堆疊。差異發生在規劃時如何想像後面。不同目錄的短代號會重複使用，下表只限本節。

| 版本 | 中盤規劃 | 真正尾局 |
|---|---|---|
| A | BC-4，知道真實剩餘量並模擬補行 | 原版 |
| N、D | Nine、Nine Deep，每顆都把目前可見垃圾當成有限任務 | 各自相同有限搜尋 |
| F | Nine 一般搜尋，模擬中不補行，清光可見垃圾就算成功 | Deep |
| R，又稱 9R | Nine 一般搜尋，模擬持續補行，按顆數展開 | Deep |
| R6 | 同樣保留補行和實際高度，模擬挖六列後評估出口 | Deep |

[直接移植，12 對](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/full/README.md) 全數完成。A、N、D 平均 185.25、199.83、192.33 顆，每局 447.87、155.78、643.76 CPU 秒。D 約 39.6% 的決策真的看見九列，平均看見 7.65 列。能消完一個乾淨九列開局，沒有保證會把中途堆疊留在好位置。

[固定 Nine，另 12 組](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/refill/README.md) 同時測 A、D、F、R。F、R 主寬 80，初選後共用 16 組合法後續，深 10、寬 36。R 在每手開始把內部供應計數重設為 32，避免十手內用盡，沒有看到 32 列；實際全部垃圾都出現才切入有限任務。模擬挖 d 列、還能看見 g 列時，用下式近似剩餘成本。

> Nine(g, 堆疊, 手牌資訊) + 1.85 × (32 − d − g)

補入新垃圾不應讓引擎誤以為前面白挖。1.85 取自歷史每列成本，並未證明為正確的邊際價值。接近真正尾局時持續供應假設仍有偏差。

| 同 12 個來源 | A | D | F | R |
|---|---:|---:|---:|---:|
| 平均顆數 | 184.00 | 187.75 | 196.42 | 185.75 |
| 最低 | 173 | **170** | 190 | 175 |
| ≤180 | 3 | 3 | 0 | 1 |
| CPU 秒／局 | 459.49 | 603.66 | 154.31 | 150.14 |
| 峰值 MiB | 10.66 | 8.45 | 8.16 | 8.39 |

R 對 F 為 **12 勝，平均少 10.67 顆**，95% 區間為少 7.33～14.00 顆。整局 CPU 差 −4.17 秒 [−14.09, +5.42]。R 對 D 則只少 2.00 顆 [−7.17, +3.67]。可支持「保留補行與延續成本這一套處理有用」。不能將 10.67 顆全算成補行本身、全局數字或九列訓練的效果。尤其缺少同架構在其他任務訓練後的對照。

### 4.2 PB 170 的分母和比較陷阱

**170 的確存在。** 見 [refill 第 09 局](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/refill/raw/09-D.gz)，來源 `7607014475961821779`，是反覆有限清空的 D。R、R6 和其他策略不能併入 D 的嘗試次數。

[BC-4 歷史 5,005 局](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/README.md) 在 `939cb506` 使用 Guideline SRS、min_h=4、max_h=9，平均 187.10、最佳 168，≤170 有 3 局、≤175 有 65 局、≤180 有 556 局。它是不同規則的歷史基準。不能用這 3/5,005 與下表的 1/42 直接推論 Nine 更適合追紀錄，也不能從總局數推知首度出現 PB 要等多少局。

本次整理從四批 A、D 的逐局紀錄依 seed 核對，兩邊各 42 個不同來源。只彙整下列可核對面板，不推定為所有開發試跑的總數。

| 來源 | 配對數 | A 完賽平均 | D 完賽平均 | D 完賽／嘗試 |
|---|---:|---:|---:|---:|
| [full](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/full/games.csv) | 12 | 185.25 | 192.33 | 12/12 |
| [refill](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/refill/games.csv) | 12 | 184.00 | 187.75 | 12/12 |
| [hunt](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/hunt/games.csv) | 2 | 181.00 | 187.00 | 2/2 |
| [hunt16](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/hunt16/attempts.json) | 16 | 186.56 | 192.21 | 14/16 |
| 事後合計 | 42 | 185.19 | 190.65 | 40/42 |

- A 全部完賽，最低 173。兩邊都完賽的 40 對中，D **10 勝、2 平、28 敗**，平均多 5.525 顆。此處只比較共同完賽的同題，和上表兩個不同分母的均值相減有別。
- 以 42 次排定嘗試計，≤170、≤175、≤180 的觀察次數分別為 A 的 0、2、7 及 D 的 1、1、4。D 有一局頂出、一局執行中斷。後者潛在成績未知，不能填成失敗分數。hunt16 第 14 組只在本機補到 A，別把 Actions 的 15 對和最終 16 組相加。
- 四批的追蹤動機、主機和時間不同。看見 170 才決定追測，PB 本身參與了選型。這組數據既不能證成 D 的極端左尾較好，也不足以排除。沒有一批能可靠估計 161 的機率。

### 4.3 省下的 CPU 能否轉成單局實力？

[加寬](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/width/README.md) 與 [增加抽樣](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/sample64/README.md) 分別使用 20 個新來源，A、R 同題對照。W 僅把後續寬度由 36 改到 108。S 僅把後續樣本從 16 增加到 64。

| 面板 | 候選與 R 平均顆數 | 候選減 R，95% 區間 | 候選與 R 的 CPU 秒／局 |
|---|---|---|---|
| W | 186.55／187.45 | −0.90 [−3.55, +1.70] | 272.07／120.00 |
| S | 186.75／185.80 | +0.95 [−2.70, +4.50] | 391.03／138.98 |

在[另做的 240 個中盤觀測](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/draws/README.md)，兩組抽樣造成的首選分歧率從 13.75% 降至 6.67%。同一近似評分器更穩定，實局樣本沒有顯示穩定進步。

refill、width、sample64 的 A、R 有 52 個不重複來源，與上一節共享 refill 的 12 個 A。事後彙整平均 A 184.77、R 186.42，R 減 A +1.65 [−0.27, +3.62]。≤180 分別 9 與 4 局，每 CPU 小時約 7.82 與 26.81 局。R 的成本優勢值得保留。若目標是單局能力，應另看額外時間有沒有改變關鍵手，以及改變後的整局分布。

## 五、六列、路線保留與少重算

### 5.1 「六列已接近最優」到底指哪六列？

[尺度測試](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/scale/README.md) 重播先前 120 題，取兩版各自第一次剩指定列數的局面。每格為「已證固定出塊最短／另有更短重播／未定」。包含上層堆疊與當時手牌。兩版走過的盤面可能不同。

| 剩餘有限垃圾 | BC-4 | Nine v1 |
|---|---:|---:|
| 4L | 119／0／1 | 117／0／3 |
| 5L | 106／4／10 | 108／5／7 |
| 6L | 95／8／17 | 90／9／21 |

這是**只剩六列且之後不再補行**。沒有證明前六列挖得最好。每預算只給 24,000 狀態時，6L 兩邊都只證到 58 題。增至一百萬再做物理搜尋，才到 95 和 90。另八個來源由乾淨 4～9L 開局，各尺度八對，有限 6L 平均 BC-4 8.625、Deep 8.750，9L 同為 14.750。9L 各只證到一題最短。未定比例受求解難度影響。

### 5.2 在 100L 反覆規劃六列

[裁盤有限版](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/rolling/README.md) 使用 hunt16 前八組，每手保留上層並只取最上方四或六列垃圾，實局不裁。L4 完賽 5/8，231～238 顆。L6 完賽 6/8，195～218 顆。R 完賽 8/8，180～194 顆。前九列 L6 比 R 快 0.375 顆，下一個九列卻多 4.375 顆。第九列後普通格平均 14.25 對 9.50。這提供出口成本線索。另發現七次預定落點和實際按鍵結果不同，裁盤降低堆疊但出生點未同步移動。不能將全部差距歸給六列目標。

[保留真實高度和補行的 R6](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/six/README.md) 依已挖列數分組，允許準備手和清普通行，第六列出口再算延續成本。仍有組內準備手上限、提前停止和未完成罰分，也改變排序與去重。12 組中八組重用上批，四組新題。R6 對 R 5 勝 7 敗，190.42 對 187.83，差 +2.58 [−1.42, +6.42]，每局 151.75 對 95.04 CPU 秒。六列不是已確立的最佳範圍。

### 5.3 哪些省時做法有證據？

| 實驗 | 觀察與限制 |
|---|---|
| [略過必丟分支](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/discard/README.md) | 準備手預算耗盡且幾何上碰不到垃圾，既有演算法必丟棄該後繼，可先略過估值。四對完整局共 771 個落鎖位置重現，CPU 151.66 降至 134.38 秒，省 11.4%。只保證相對既有剪枝規則不變 |
| [跨手快取](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/reuse/README.md) | 144 次相鄰比較，約 4,953 萬次淺層查詢，跨手額外命中 9,029 次，約 0.018%。不能外推到所有子問題 |
| [接續候選](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/handover/README.md) | 八對新題，留下上輪全票同意的下一落點並縮減競爭集合，平均 187.25 對 R6 的 185.50，CPU 129.86 對 164.67 秒。兩次漏選造成實際分歧 |
| [分批 P](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/staged/README.md) 與 [保護第一名 G](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/guard/README.md) | 先算四組後續再補至十六組。兩批共 16 對，P 減 R6 為 +0.75 [−1.31, +2.88]，CPU 115.57 對 161.62 秒。G 加回初選第一名 88 次，八局成績與 P 逐局相同 |
| [共識前綴](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/span/README.md) | 八組新題，P、C2、C3 平均 189、189.75、189.875 顆，CPU 120.42、108.06、99.85 秒。C3 對 P 的顆數差區間 [−2.375, +4.375]。只有十六組都成功且同意後續落點才連走二至三顆，尚未測「任何路線一律走完」 |

只有追 161 時，已用顆數加真實剩餘列數大於 161 就能安全停止這個前綴。恰好 161 仍可繼續。C3 的每小時 70.08 次停損挑戰是由完整對局計時截取的估計，只有一例另行實跑核對。提早停止不改變目前前綴能否達標，改選動作則會。不要把吞吐收益算成單局實力。

## 六、回到單局，較短的路在哪一層消失？

### 6.1 首次走不同不等於首次走錯

固定同一條真實出塊，設目標為 k 顆。依序固定原策略前 t 顆，再問有沒有任意續走能在 k 顆內完賽。增加已固定的前綴只能縮小解集合。若 t−1 有可重播解且 t 已證無解，就定位到首次喪失目標的動作。若 k 只是另一版成績，只能說失去追平機會。若沒有排除所有更短長度，不稱全局最短。UNKNOWN 不移動邊界。這項離線診斷不要求在當時預知真實後續。

- [自我對弈的 320 題](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/loss/README.md) 中，72 題另一次打得更短，挑出 14 題有固定來源最短證明的案例。各取一條見證，關鍵落點 9 次排第二、4 次第三、1 次沒入圍。同一生成器換抽樣取得的解容易入圍，不能估計一般漏選率。
- [另抽合法後續](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/conditional/README.md) 的四個舊盤面，固定當下已知片序，同一組共享未來，由 Nine 續走。原四個替代手在先導平均少 0.25 顆，另八組驗證平均多 0.375 顆 [−0.25, +1.03125]。只學「實現過最短解的第一手」可能學到恰好適合那批未來的選擇。
- [限制改選次數](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/once/README.md) 的 24 題不足以支持只改一次。[兩手合流標籤](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/joins/README.md) 從 757 處找到 783 條替代前綴，24 題新版總計 362 對 363 顆。[集合損失](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/setloss/README.md) 提高部分訓練命中指標，但另一批完整局平均 14.8125 對 14.625。[順序特徵](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/order/README.md) 在 24 題中，真順序和相同片種固定排序各 352 顆，原版 354。確實有交換合法預覽順序就必須改首手的五手題，原搜尋已能解。估值模型缺少資訊，未必造成整個引擎的可測損失。

### 6.2 凍結估值，拆開四種決策方式

[32 個完整九列新開局，四版共 128 局](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/layers/README.md)。四版共用已知片種搜尋與入圍程序，已有已知完賽路線就沿原分支處理。否則按每個首手搜尋到的最低「已用顆數加估值」選前十，必要時補挖行或非挖行類別，再比較如下。此節用 M 代表原版 Deep，和第四節的 D 相同。

| 決策方式 | 完賽 | 完賽局平均 | ≤13 | CPU 秒／題 |
|---|---:|---:|---:|---:|
| D 入圍後只看落一顆的估值 | 11/32 | 18.64 | 0 | 1.24 |
| K 取已知窗口搜尋的最低預測成本 | 26/32 | 19.04 | 1 | 0.82 |
| M 原版 Deep，用模擬後續重新排序 | 32/32 | 14.8125 | 6 | 33.99 |
| E 每組模擬多抽五顆 | 32/32 | 14.875 | 5 | 38.21 |

M 每個候選用 18 或 30 組共同後續，取平均成本的 70% 加最差三分之一平均的 30%。找到清空路線時，分數為 1000 × 顆數 + 2 × 殘留格數。沒找到時改用含模擬長度、剩餘垃圾和節點估值的後備成本。這個目標偏好避免壞局，與直接最大化達標機率有差距。

- M 對 K 26 勝、6 平，兩邊都完賽的 26 題平均少 4.31 顆。K 前六顆平均多挖 0.25 列，到第九顆反而少挖 0.625 列。兩者算力不同。這是重排整個階段的收益，沒有單獨識別抽樣、搜尋或評分。
- M 和 E 在開局分別使用含 Current 的 15 與 20 顆模擬序列。9,600 個候選與模擬組合中，找到完賽路線由 2,823 增到 8,937。E 對 M 卻只有 2 勝、27 平、3 敗，差 +0.0625 [−0.15625, +0.28125]，CPU 多 12.4%。25 題按鍵完全相同。延長也改變後備分數，9,600 筆不可當獨立比賽。
- D 有 16 次頂出、K 有一次，各另有五局達 48 顆上限。曾修正高盤面落點陣列少一格而造成的反覆入列，使用修正後的 `153e164` 重跑同一組來源。仍有 [15 次落點不符](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/layers/mismatches.csv)，全在 D 的 11 局頂出局，高度 18～20。一般後備分支沒有入圍編號可核對。不能全歸因於估值，也不能據此追認其他批次的機器中斷原因。
- [離線追平邊界](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/layers/boundary.csv) 共 25 組兩邊完賽且顆數不同。20 組 K、M 在首次分歧後有 8 組仍能追平，1 組已無法追平，11 組未定。另 5 組 M、E 為 2、0、3。進一步定位後只有五組能確定關鍵手，都是 K 輸 M。四次見證排第二、一次第三。[讓 M 從該手接手](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/layers/rescues.csv)，四題能追平，其中一題本就從第一手開始。這是選過的題，不能把 4/5 當自然接手成功率。

### 6.3 自然平手和小分差的反例

[最新重播](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/tiebreak/README.md) 重用上節 32 局。每次從原開局固定實際前綴，只改指定落點，之後每顆交給原版 Deep 重新規劃。總顆數包含前綴。這回答「在這次實現的出塊與這套續走下，換一手會怎樣」，不能證明普遍的動作優劣。

| [原始比較](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/tiebreak/signals.csv) | 改選次數 | 省顆數 | 平手 | 多用 | 回到相同狀態 |
|---|---:|---:|---:|---:|---:|
| 全部並列第一的其他候選 | 34 | 0 | 33 | 1 | 25 |
| 前兩名差 1～100 分，改第二 | 29 | 6 | 17 | 6 | 8 |
| 上一列中，第二名的抽樣平均更低 | 6 | 3 | 2 | 1 | 0 |
| 上一組 29 次中，第二名的已知搜尋更低 | 8 | 2 | 4 | 2 | 1 |
| 同 29 次中，第二名的直接估值更低 | 10 | 4 | 5 | 1 | 3 |

249 次模擬重排中，29 次並列第一，分布在 15 局，共 34 個替代落點。[完全平手資料](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/tiebreak/observed.csv) 的 25 次合流都在 2～5 顆內。小分差組另有 29 次決策、20 局，三個條件可重疊。第 17 題第 3 顆和第 24 題開局各能少兩顆，第 11 題開局也有多三顆的反例。尤其第 24 題在另一個前綴改第九手會多兩顆。不能把不同反事實相加當成同一策略。

## 七、可獨立查算的機率案例

### 7.1 為什麼偏偏是第 19 題？

前五手由 K 走，第六手才讓 M 接手。它是上述五題裡唯一沒能追平的，**不在原版 M 自然平手的 29 個決策內**。核對[第六手觀測](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/layers/rescue/19-M.gz)可直接在庫內重建。

| 欄位 | 值 |
|---|---|
| 目標 | 原始有限九列，全局 ≤14 顆，已用 5，剩 9 手，剩 6 列垃圾 |
| 可見狀態 | Current J，Hold Z，Next-5 為 Z T O J L。已揭露 12 顆，袋遮罩 9，剩 I、S |
| 盤面 | 自下而上的十位元列遮罩為 959、511、1007、895、767、1019、787、1、1，以上及頂線全空 |
| 28 | 右、右、硬降 |
| 40 | Hold、左、逆時針、硬降 |
| 原版評價 | 18 組後續逐組同分，總分都是 9669，依較小編號選 28 |

在原實際出塊，28 續走共 15 顆，40 交回 M 共 14 顆。另取兩個盤面，從當時可見袋歷史另抽八條合法後續，各組兩個候選共用同一條序列。前四組選擇、後四組驗證。第 19 題前四組平均 14.5 對 14，改選 40。後四組三平一次少一顆。另一盤第 3 題第 4 顆維持原選擇。合計 [32 次續玩](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/tiebreak/future.csv) 約 240 CPU 秒。這仍是同盤抽樣，未獨立驗證新開局。

### 7.2 如何從抽樣走到精確值？

定義 V(a) 為在這份公開觀測與剩餘預算下，先固定動作 a，再允許任何合法閉迴路政策，能取得的最高達標機率。非空 Hold 每手只推進一顆。九手內可能需要的新增片種，只有現在這袋剩餘兩顆和下一袋首顆。假設各袋均勻獨立洗牌，兩個順序各 1/2，下袋首顆各 1/7。這不要求預知實際 seed。

| 第六顆先走 | S 再 I，下袋首顆 | I 再 S，下袋首顆 | V(a) |
|---|---|---|---:|
| 28 | 七種皆可 | 七種皆不可 | 7/14 = 50% |
| 40 | 七種皆可 | I、T、Z、J、L 可，O、S 不可 | 12/14 ≈ 85.7% |

**可達下界。** 第六手尚不知袋末順序，固定上述其中一手。第七手開始已看見袋末第一顆，能推出另一顆。第七、八手只依順序走，取自選擇組 0、1 的兩條前綴。第九手才讀取新袋首顆，此時剩六手都在已知窗口。由 [tree.py](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/tiebreak/tree.py) 和 [六手求解結果](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/tiebreak/tree.json) 組成條件政策。相同觀測史不得提早分歧。兩個動作合計 19 個成功分支，每個再用六種可能的完賽後出生片種重播，排除靠填充片種躲過頂出的問題。

**不可達上界。** 對其餘九個分支，回到第六顆剛落下，解除對第七、八手的限制，給對手固定實現片序的完整資訊，限八次落鎖。[upper.py](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/tiebreak/upper.py) 對九個分支各檢查六種下一出生片種，[54 次查詢](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/tiebreak/upper.json) 都是 PROVED-UNSAT。即使預知片序也不能達標，任何合法政策都不能補回這些分支。因此上下界相等。只證明這兩個指定首手的最佳條件機率。沒有比較其他首手、沒有證明整題最短是 14，也沒有保證 M 自行續走能達到 V。

**原版漏掉什麼？** [逐組對照](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/tiebreak/worlds.csv) 顯示原版實際抽到的 18 組中，28 有 9 組能達標，40 有 17 組。Nine 對兩者都只找到了 9 組。另 8 組已經抽到了相關片序，40 被評為十手，卻有九手解。這直接定位到模擬搜尋給出的成本有誤，尚未定位第一次刪掉正解的剪枝指令。17/18 是有重複的抽樣比例，不能替代 12/14。

**證明依賴。** [求解器](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/blockfish-engine/examples/support/window_proof.rs) 先用放寬移動的幾何搜尋排除不可能子樹，再查實際移動與旋轉。此例停用 roof 剪枝，每查詢上限 200 萬幾何狀態、200 萬移動狀態、20 CPU 秒、1 GiB。FOUND 需要重播，PROVED-UNSAT 依賴有效下界、狀態鍵與完整列舉，超額或未完成歸 UNKNOWN。28 次六手求解約 0.17 CPU 秒，54 次上界核查約 4.67 秒。未含發現前綴、程序啟動、重播和驗證。無解檔保存請求及計數，需要重跑程式覆核，沒有獨立形式化證明器。建議優先檢查狀態去重、相同片種 Hold、出生頂出、洞位假設和幾何鬆弛是否漏掉合法路徑。

## 八、給 GPT-6 Pro 的研究請求

### 請先挑戰本報告的解釋

1. **遷移能否被識別？** 目前只確認同一套 Nine 在有限任務的平均改善，及換規劃器後在百列的差距。若要識別「九列訓練帶來可轉移能力」，最少需要哪些對照？請分開模型、訓練分布、模型評估速度、搜尋預算與補行，指出哪些因素現在根本無從辨認。
2. **應優化哪個值？** 低平均剩餘顆數、避免右尾、最大化有限預算內成功率、最大化一局 100L 的極低顆數機率，可能導向不同首手。局部模型能否不知道真實剩餘列數，仍讓全局控制器透過剩餘準備手預算提供有用目標？請給條件或反例。
3. **第七節的證明站得住嗎？** 請獨立核對機率空間、非預知性、落點可達性、無解剪枝及出生檢查。若成立，如何在前綴尚未被事後發現時，低成本找出可共用的決策樹？若不成立，請給具體反例與仍有效的上下界。
4. **該把算力花在哪些局面？** 自然平手多會合流，接近但不平手有較多實際差異，單靠擴大寬度與抽樣尚未令人信服。能否用公開觀測預測「額外計算能改變結果」？請比較早停、精確搜索、續玩抽樣、狀態重用、模型學習或你提出的其他方法，納入錯誤改選的代價。
5. **有限與持續之間需要傳遞什麼？** 盤面可見九列並不代表補行、出口、洞序和準備手成本可忽略。1.85 的固定修正是否有理論依據？在何種條件下可由有限解的價值差或持續任務的相對價值取代？六列出口是否值得保留？
6. **稀有事件如何驗收？** 何種中間量能在小樣本先排除無望方法，又不會把降低平均誤當提高 161 機率？若建議偏置抽樣、重用前綴或條件化，請說明如何校正、如何避免把未揭露資訊傳回決策，並保留獨立的整局驗證。

### 本分支目前看見的研究風險

- 大量乾淨九列、空 Hold 題可能低估自然中盤的困難。早期有帶堆疊的題，當時測的是其他修正。160 題成績尚不能外推。固定整局出塊的最短解比較還會混合運氣與政策品質。
- 用同一模型生成示範、初篩候選、評估替代手再回歸訓練，會強化既有盲點。透過全資訊挑出的示範，可能在合法決策時根本無法辨識。多個可合流動作也可能有不同的額外機會。
- 能證明的盤面傾向較簡單。只看找到證書的題目，會高估工具覆蓋率。只看首次分歧或事後最精彩的一題，會高估新規則價值。以未完成局剔除後的平均判斷模型，可能偏袒容易頂出的策略。
- 過去的省時計畫常同時改了搜尋邊界、比較目標與可達性。有些優化只測少量回歸，不能保證所有局面語義不變。模型節點、物理移動狀態和世界樣本的單位不同，不應加總成同一種算力。
- 研究者看過的來源都應歸入開發資料，包含 430001～430016、160 題確認集、所有 100L 面板及最新 32 題。原先「新」指當時凍結策略後的首次驗收。歷史結論不因後來重用而失效，但新策略不可沿用它們宣稱獨立驗收。

### 請回傳可決策的審查結果

請先列出最可能改變結論的錯誤或漏掉的比較，再提出至多三項高資訊價值的實驗。每項請給明確假說、反證條件、最低必要對照、合法可見資訊、CPU 與記憶體止損、保留的重播與擴張條件。說明會首先做哪一項，以及什麼結果會讓你改變優先序。

研究者目前的候選做法是先針對小分差盤面，將兩個落點放在相同預算下比較。若挑戰者的可達機率下界高於原動作的上界，就有理由為該目標改選。但這只有在**實際能執行下界的續走政策**時才保證效果。換首手後直接交回原引擎，或下一手丟掉證書，都可能失去保證。這個方案可被否決。無須預設要做神經網路微調、課程學習、九個專家、整張表庫或大量 100L 追紀錄。

## 九、覆核索引與最小重現步驟

### 資料位置

文中連結全部鎖至同一研究快照。目錄內的 README、PLAN、報告和原始 CSV 或壓縮 JSONL 應一起閱讀。GitHub 預覽不了壓縮檔時，建議用本機副本解壓。題號通常從 0 起，報告中的「第幾顆」從 1 起。不同面板即使題號相同也不能假設同源。

| 用途 | 入口 |
|---|---|
| 模型與訓練 | [Nine 權重](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/nine.json) · [訓練](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/train.py) · [推論](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/blockfish-engine/src/ai/nine.rs) · [正式 BC-4](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/models/spatial_bc4.txt) |
| 決策與物理 | [搜尋與重排](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/blockfish-engine/src/ai/beam.rs) · [快速落點](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/blockfish-engine/src/ai/fast.rs) · [有限對局器](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/blockfish-engine/examples/astra_9l.rs) · [窗口入口](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/blockfish-engine/examples/known_window.rs) |
| 先前診斷 | [窗口落點計數](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/window_count/REPORT_zh_TW.md) · [逐手舊案重估](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/rolling_exact/REPORT_zh_TW.md) · [高度界](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/ceiling_proof/REPORT_zh_TW.md) · [卡住的 48 顆](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/zero_dig_audit/REPORT_zh_TW.md) · [固定出塊最短例](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/full_bounds/README.md) |
| 訓練追溯 | [每題原版、最佳與下界](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/route_bank/index.csv) · [並列示範檢查](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/fork_audit/README.md) · [v1 與 v2 對照](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/self/test.csv) · [獨立確認設定](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/self/confirm/run.py) |
| 100L 對照 | [來源、版本與參數](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/full/run.py) · [重播檢查與計分](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/full/score.py) · [缺測說明](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/hunt16/README.md) · [裁盤操作差異](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/six/motion.json) |
| 最近的有限題證據 | [原始四版](https://github.com/jush0147/DigKiwi/tree/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/layers/raw/) · [邊界查詢](https://github.com/jush0147/DigKiwi/blob/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/layers/boundary.jsonl.gz) · [接手重播](https://github.com/jush0147/DigKiwi/tree/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/layers/rescue/) · [96 筆續局](https://github.com/jush0147/DigKiwi/tree/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/tiebreak/raw/) · [機率結果與核對程式](https://github.com/jush0147/DigKiwi/tree/feee28c9637e5cc93218b793c549c29e7961ffe7/research/nine/tiebreak/) |

模型 SHA-256 前 16 碼為 Nine `e698810a5b8f988c`、BC-4 `d99ae1f07e629e95`。以下在獨立研究快照、Linux 與 Python 3.10 以上執行。預設使用已存重播。部分腳本會重新寫出彙整檔或時間紀錄，請用拋棄式副本。編譯設定要求支援 x86-64-v3。

```bash
git clone https://github.com/jush0147/DigKiwi.git DigKiwi-review
cd DigKiwi-review
git checkout --detach feee28c9637e5cc93218b793c549c29e7961ffe7
sha256sum research/nine/nine.json models/spatial_bc4.txt
export RUSTFLAGS='-C target-cpu=x86-64-v3'
cargo build --locked --release -p blockfish --features block-stacker,zero-profile --example astra_9l --example known_window
bin=target/release/examples
d=research/nine/tiebreak
python3 "$d/verify.py" "$bin"
python3 "$d/tree.py" "$bin"
python3 "$d/upper.py" "$bin"
```

`verify.py` 重播 96 筆，含 34 次原版平手替代、1 次接手題替代、32 次條件續玩和 29 次小分差替代。它們不是 96 個新開局。`tree.py` 重播正例，加入 `--generate` 重新做六手搜尋。`upper.py` 重算無解檢查。當次整理重跑上述驗證、以暫存目錄比較 54 次查詢的輸入、狀態和計數，排除 CPU 時間後與原檔一致。這仍是同一套程式的重現，尚待獨立實作交叉驗證。

### 百列 PB 分母與共同完賽比較

在相同副本根目錄執行下列 Python，可重算第四節。hunt16 使用 attempts.json，以免漏掉第 14 組，或把已收錄的 Actions 結果算兩遍。

```python
import csv, json
from collections import Counter
from pathlib import Path
from statistics import mean

root = Path("research/nine")
games = []
for name in ("full", "refill", "hunt"):
    with (root / name / "games.csv").open() as f:
        games.extend(dict(r, locks=int(r["locks"])) for r in csv.DictReader(f))
games.extend(json.loads((root / "hunt16/attempts.json").read_text()))
scores = {}
for arm in ("A", "D"):
    rows = [r for r in games if r["arm"] == arm]
    assert len(rows) == len({r["seed"] for r in rows}) == 42
    scores[arm] = {r["seed"]: r["locks"] for r in rows if r["status"] == "finish"}
    v = sorted(scores[arm].values())
    print(arm, Counter(r["status"] for r in rows), v, mean(v))
    print([sum(x <= k for x in v) for k in (161, 170, 175, 180)])
a, d = scores["A"], scores["D"]
diff = [d[i] - a[i] for i in a.keys() & d.keys()]
print(len(diff), mean(diff), sum(x < 0 for x in diff), diff.count(0), sum(x > 0 for x in diff))
```

本報告重新彙整既有資料並核對關鍵證書，未重訓模型、未另跑新 100L 驗收。所有實戰式結果均為專案模擬器成績，沒有宣稱已在官方客戶端打出紀錄。
