# DigKiwi｜完整 9L 的能力改善能否遷移至 100L？

**供 GPT-6 Pro 獨立審查的研究證據報告**　2026-12-13 · 繁體中文

研究範圍為 [DigKiwi 研究快照](https://github.com/jush0147/DigKiwi/tree/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research)，自 `bfc1867` 至 `6b06496`，共 66 次提交、40 份實驗報告。文末編號連到固定版本，正文可離線閱讀。這是研究執行者的回顧，含事後分析，未重新執行所有歷史搜尋。請審查者自行判斷哪些推論成立，也可提出停止這條研究線的理由。

## 一、先說證據能回答什麼

**已找到可證明的錯手，也找到在新發牌仍有收益的替代手。至今欠缺一個能在全新入口穩定改善完整 9L、再帶回正式 100L 的合法政策。** 這使遷移假說仍懸而未決。當前最需要分清的是改善發生在哪一層。

|問題|最有辨識力的觀察|推論邊界|
|---|---|---|
|現有 BC-4 有沒有錯手？|剩四列有一手保證六顆完賽，原手至少七顆。另一個完整九列第三手，獨立 16 次後續有 15 勝一平。|前者有下界，後者相對固定續局。都無法估計典型局面的可改善量。|
|完整九列的深洞有用嗎？|同抽樣下延遲揭露第五列以下的洞，24 題平均多 2.208 顆。|改錯多列會損害目前策略。這個差額不能當成還可省的顆數。|
|從短解或偏好學習有效嗎？|有模型可記住全部 50 題標籤，留出時七個正例只命中一個。另一次離線排序更準，完整局沒有改善。|記憶、跨來源排序、策略閉環是三項不同能力。|
|有沒有值得追蹤的改善？|最新 32 對全程重評省 6 顆，6 勝 23 平 3 負，平均差 −0.1875，95% 區間 [−0.5313, +0.1250]。|未達預設門檻。多花約 13.7% CPU，尚缺同樣全程重評的無訓練對照。|
|清完九列的優勢能否留下？|有個案先省兩顆，再挖十列反而累計多四顆。另一批換發牌後在有限九列已失去優勢。|出口抵銷和最初選錯，應分開診斷。|
|可以直接把 BC-4 當局部求解器嗎？|正式 100L 八對，原版 187.25、只看可見任務 191.00、再開局部殘局 195.125。|這三個凍結版本沒有支持直接替換。從有限題學習再保留全域規劃仍待驗證。|

## 二、任務、假說和比較口徑

目標為純 CPU，在 Jstris 100L Cheese Race 規則下合法 ≤161 顆完賽，兼看每單位 CPU 的成功機會。本階段優先提升完整 9L 品質。歷史正式 BC-4 約 183–186 顆，全資訊 Oracle 有 160、161 顆模擬器見證。歷史固定面板同 H10/B36 從合法 183.25 到全知 182.38，改用全知 H16/B256 才到 171.50 [32]。情報與搜尋強度會交互作用，見證沒有提供合法政策的成功率或最優值。此分支未取得合法 161 顆紀錄。

**玩家猜想。** 100L 場上最多九列垃圾。完整有限九列同樣需要留 Hold、跨列配置、逐手取得新預覽再規劃。若兩者共享幾何能力，專精完整九列後或能直接泛化。反面可能是持續補行改變了出口價值與可用資訊，使兩個目標對同一手的偏好不同。應分開檢驗三條路線。

1. **通用規劃下直接遷移**。只用有限 9L 監督學習，凍結後放回保留真實剩餘量、正常補行搜尋及真正殘局的 100L 引擎。這最接近原猜想。
2. **嚴格局部部署**。主要規劃與模型只處理當前可見全部垃圾。實局仍按 9/3 補行，每次重新讀盤。須明列任何由真實 HUD 控制的例外。
3. **補行校正**。另加入出口、續行或預算監督。即使成功，也只能支持校正後的能力。勿用此結果替代第一條。

**物理及資訊。** 模擬器採 Jstris 180° 與 9/3 補行。決策只用盤面、Current、Hold、Next-5、合法觀測所得的 7-bag 狀態及該臂允許的任務資訊。實際 seed、未來方塊與洞只交給環境。假想後續從公開條件抽樣，不能拿實際後續挑動作。多數試驗的空 Hold 預先決定本手按鍵，揭露立即更新袋，下一手可用。另有鎖前重規劃對照，見第三節。官方客戶端時序、PRNG、伺服器回放尚未認證。

**入口。** fresh9 從新局九列開始。cap9 取 100L 過程中滿九列的盤面，保留上蓋、Hold、手牌、預覽、袋相位與必要生成狀態，造局鎖數不計分。早期使用輕量造局，後期多以 known80 在至少挖過 10、40、60 列後首次回到九列取樣，與新局等量。到達分布取決於造局政策。有限盤全程不補行，計算清完原九列的所有鎖數，從未把三段 3L 分數相加當成 9L。途中剩四列等數字只作診斷或明列的求解器觸發條件。

**基準。** 常用 S 為 BC-4 screen，主 beam 80、每根上限 16、根部 PIMC 四個模擬世界、深度 8、寬 18，專屬殘局關閉。正式版通常為 16 世界、深度 10、寬 36，真正殘局開啟。known80、plain160 只搜可確定的方塊，後者主寬 160。後期 C 代表獨立覆蓋搜尋，與第三節局部殘局 C 不同。模型多為外掛評分頭，BC-4 主體權重維持凍結。

**統計。** Δ 一律為候選減基準，負值較好。勝平負以完賽顆數為準。新後續檢查同一局面的條件效果，新來源檢查跨局面泛化。相同來源多次發牌不能當更多獨立題目。區間按原報告，多為來源成對 bootstrap 95%，沒有跨整個研究系列校正多重比較。舊驗證資料若轉訓練或事後分組，後續不能再作獨立證明。CPU 有程序總秒、搜尋秒與快取攤回估計，硬體和併行負載不同，只在同批同口徑比較。沒有把所有樣本或 CPU 硬加成總數。

## 三、實際跑過的完整 100L

### 零訓練對照 [02]

八個預留來源配對，24 局全完賽，三臂 ≤161 均為零。A 正常知道剩餘量並模擬補行。B 將可見垃圾當全部目標、搜尋不補行，專屬殘局、加寬與有限 PIMC 跳過等仍按真正殘局控制。C 進一步允許局部殘局。實際環境完全相同。

|版本|平均／中位數|範圍|≤185|每局 CPU 中位秒|秒／手均值|RSS 中位 MiB|
|---|---|---|---:|---:|---:|---:|
|A|187.250／187.5|183–190|2|518.8|2.757|10.56|
|B|191.000／190.0|185–197|2|564.9|2.855|10.53|
|C|195.125／194.5|188–203|0|907.1|4.788|8.84|

B−A 為 +3.750 [+0.500, +7.250]，2／1／5，挖到第 91 列已差 +3.625。每手 CPU 配對比中位數 0.994。B 有 56 手由已知路徑完成而略過 PIMC，但根部 PIMC 仍占搜尋 CPU 93.76%。C−B 為 +4.125 [−0.125, +7.875]，1／0／7，每局 CPU 比中位數 1.771。A、B、C 各有 96、102、1,561 手進入專屬求解。C 的抽樣殘局占 92.61%，每手 MLP 次數約為 B 的 4.24 倍。

兩個來源三臂另跑空 Hold 後鎖前重規劃，按鍵都相同。主批 24 次空 Hold 單手重算，A 有 1/8 改落點，B/C 合計 0/16。兩種揭露處理不能直接宣稱等價。A/B 同時改變模型輸入、模擬物理、有限終止及搜尋亂數，不能把全部差距歸因於少看一個剩餘量數字。

### 兩次其他跨域檢查 [01,03]

- blend55 將 PIMC 與已知佇列分數按 55／45 混合。64 對完整 9L 留出從 15.156 到 15.219。12 對 **screen 100L** 從 191.167 到 189.583，差 −1.583 [−5.083, +2.333]，8 勝 4 負，最佳卻從 176 變 183，CPU 每手 0.280→0.278 秒。兩臂無紀錄。平均改善與左尾改善可分離。
- 首批有限題訓練的根排序器在 H8 的 64 對從 15.281 到 15.500。另四對 **正式 100L** 從 188.0 到 191.5，逐對差 +19、−3、+1、−3。一個大退步主導均值。兩次檢查都缺少已確認的 9L 增益，不能估算強 9L 的遷移率。

## 四、從可改善空間到部署的實驗紀錄

### 4.1 候選是否存在，能否在合法資訊下辨認？

|研究|樣本與結果|能排除或保留的解釋|
|---|---|---|
|候選池與 Hold [04–05]|一個 Hold 候選換八條後續只省 0.375。保留 Hold 根後 H8 兩批 48、32 對，H10 八對，共 88 對按鍵完全相同。|干預未真正改動選擇。不能說 Hold 不重要。|
|離線教師 [06]|16 入口 × 三後續，寬 384 全知搜尋找到 26/48 條更短見證，共省 47 顆，其中 38 顆可保留原首手。主批 367.65 CPU 秒。|可行路線與合法策略間仍有差距。未找到見證的 22 條沒有最優證明。|
|分歧局面訓練 [07]|32 個新入口，原版 15.031、一般版 15.500、加入第 2–6 手分歧版 15.656。後者 Δ +0.625 [+0.219, +1.094]。|直接加入漏解附近的局面沒有帶來閉環改善。|
|穩定性 [08]|兩組各八入口，四條後續初篩、另 24 條驗證。五個初選只有一個通過，另漏一個。|只驗證初選贏家會看不到假陰性。|
|候選與抽樣 [09]|16 個新入口、18 個替代落點。四抽選五個，十二抽選四個，各三個獨立達標。另 16 後續驗證的全入口平均差各 −0.281 [−0.633, −0.020]、−0.266 [−0.613, −0.012]。|這是有利證據。已指定局面、昂貴試走、一次改手的結果。三個達標都來自 fresh9。|
|入口候選淘汰 [36]|16 個舊入口 × 四組新發牌。原 137 根都進 PIMC。強制評比第二名或加寬撿回的首手再交回 S，各多 0.594、2.797 顆，192 局共 486.26 CPU 秒。|盲換首手不佳。未測替代政策持續配合的全部可能。|

[09] 最強案例為來源 9756842873 第三手。原 H8 次選在第一批獨立後續省 2.250 顆，另 16 條省 1.750 [1.313, 2.188]，15 勝一平。提案、十二抽篩選、獨立測試及追加分別耗 151.29、555.87、702.24、38.40 CPU 秒。它支持「某些既有候選被低估」，仍需找到不讀真實未來就能辨識此類局面的通則。

### 4.2 模型究竟學到了什麼？

|研究|離線或訓練結果|完整局或獨立資料|
|---|---|---|
|剩餘成本 [10]|29,631 個狀態，擬合來源只有 206 個。方向命中 74→87／119。|48 對 15.521→15.563，Δ +0.042 [−0.188, +0.271]。30 題按鍵改變，CPU／鎖 +5.5%。|
|普通消行偏好 [11]|開發 24 題挑出鼓勵清普通行方向。|64 對 15.469→15.797，Δ +0.328 [+0.094, +0.578]，≤14 從 18 降至 16。|
|較短合法路線 [12]|從歷史較短路線提取動作。|32 題 15.625→17.781，一次未完賽計 46，1／22／9。限制只改一次仍 16.094。每局 CPU 2.405→2.680 秒。|
|容量壓力測試 [13]|28 維線性可記住 50 題，七個正例全中且無誤報。|按來源七折留出一命中、九誤報。資料少、標籤噪音與特徵欠缺仍無法分攤。|
|連續成本池 [14]|歷史 200 個來源、1,968 條續局，每題前三候選。|主要門檻未改手，均值同為 15.156。另直接試走 16 題 15.313→15.188，2／13／1。|
|四世界特徵 [15]|加入模擬世界統計，折外 MAE 0.921→0.926。|48 題只三題改手，15.042→15.021，1／46／1，每局 CPU 2.605→2.523 秒。|
|試走與快取 [16]|16 題完整試走加快取維持相同選擇，31.64→26.49 秒／局。|原版 15.8125、全試走 15.875、三鎖篩選後續走 15.750。最後一組僅一勝，仍需 17.70 秒／局。|
|標註配額與後繼特徵 [17–18]|固定預算 144×1、72×2、48×3 都沒有折外收益。一個兩批四抽都勝的候選，另十六抽多 0.3125 顆。|另 24 題實局，原版與分差頭均 15.458，結構或加 Hold 頭 15.500。|
|模仿與偏好 [19–20]|32 題等權模仿持平，短路線加權多用一顆（平均 +0.03125）。另批只學短路線 16.125 對 15.375。|新 40 題原版 15.275、等權 15.950、成對偏好 15.875。三者 ≤13 各 8、7、7。|

[12] 有三題反覆改手後各多 15、15、28 顆，最後一題含罰分。事後只介入一次縮到 +3、0、+1。後文 [40] 卻觀察到持續重評比一次好。兩種模型、候選及介入分布不同，沒有一條通用的「越常介入越好」規則。

### 4.3 多樣性、專家接手和複驗縮水

[21] 兩批 104 題，入口規則從 15.260 變 15.413，CPU 每局從 2.363 降至 1.249 秒，≤12 從 5 到 7，≤13 從 24 到 23。這項吞吐收益留作紀錄，沒有當成品質進步。[22] 72 題中 plain160 和分層 strata160 逐題同分，兩者都比 known80 合計省 11 顆。另將候選分組合併，64 題比 S 省四顆，4／58／2，Δ −0.0625 [−0.172, +0.031]，CPU +5.5%。[35] 按兩洞幾何保留候選，16 入口各兩次全部平手，只有一條改手又匯合，CPU +3.9%。

[23] 16 題強制反向 Hold，首三次無一題平均省至少一顆。[24] 改取兩種策略自然分歧，在 12 題各六次中，同片換落點五題平均 −0.633，改變 Hold 七題 +0.095。類別未隨機分派。這促成只在同片不同落點時接手的研究。下表每列只用該輪新來源。

|批次|對數|直接接手 Δ|用 19 題訓練的模型 Δ|關鍵判讀|
|---|---:|---:|---:|---|
|初測 [25]|40|−0.325 [−0.675, −0.025]|−0.225|直接接手 8／29／3，有利訊號。|
|複驗 [26]|64|0 [−0.234, +0.219]|−0.094|直接接手未重現，模型 6／56／2。|
|凍結模型 [27]|96|+0.229|約 +0.021|模型 7／81／8，每局 CPU 2.370→3.505 秒。舊三批合併後才發現 cap9 百題省 21 顆。|
|限定新 cap9 [28]|120|未作主比較|−0.0083|1,872→1,871 顆，≤13 均 11 題。CPU 2.241→3.372 秒。|

這是本系列最清楚的選擇偏差警示。先平均、再挑子族群、再報最好的差值，會重複利用相同幸運發牌。新批次優先於事後合併。也要區分「沒有觸發」「改手但回到同盤」「不同完賽路線同顆數」三種平手。

## 五、誰有資格說模型犯錯？

令 h 為公開歷史，a 是可執行動作，π 為凍結的合法續局政策。考慮從 h 到原九列清完的剩餘顆數 N，定義

    Qπ(h,a) = E[N | h，強制執行 a，往後用 π]
    dπ(h) = Qπ(h,替代手) − Qπ(h,原手)

若有失敗，需預定失敗代價並另報失敗率。dπ 小於零只代表對該續局有利。最優合法續局下的 Q* 需要在每個新觀測依同一決策規則選手，不能先看整條發牌再逐世界取最低。多抽一百次可以估計相同觀測下的條件期望，無法增添一百種盤面，也沒有教模型猜中實際下一袋。若政策在每個模擬世界提早使用未揭露資訊，分數只能當近似特徵。

### 案例一，能證明的局部錯手 [29]

來源 13462831103，完整入口已放九手，剩四列。Current I、Hold S、Next-5 TLOZJ。由上至下，G 是垃圾，點是空格。

```text
T.........
TT...JJ..I
GGGGGGG.GG
GGG.GGGGGG
GGGG.GGGGG
GGG.GGGGGG
```

原版 I 直放左起第八欄立即挖行。放寬可達性後仍可排除後五顆清完，因此含本手至少七顆。第九欄先搭建能依 I、S、L、T、Z、J 六顆清完，五顆下界另經第二套枚舉核對。完整原路線 16→15。這一處可排除「只是後來抽得比較好」，卻沒有證明九列起點的最短解。

- 已知窗證書在 32 個新入口有 31 題接手，雙方均 15.219 [29]。
- 多一次揭露的證書在舊 120 題比原版合計省四顆，新 32 題全部平手，均 15.625 [30]。若只多改善 3/120 的題目，在獨立同率假設下 32 題全平仍約有 44% 機會。
- 雙揭露實驗 [31]，剩六列的開發 120 題中 73 題連放寬幾何也排除八顆達標。新 32 題整局全平，其中一處能證明原手八顆達標率 2/7，最佳為 4/7。期限達標、平均成本、實際一局三者可不同。資源用盡只記未知。

### 案例二，兩種續局都偏好同一手 [39]

入口 18，第一手仍有九列，Current T、Hold Z、Next-5 SJIOT。星號為消行前的 T。S 是 screen，C 是全程覆蓋搜尋。

```text
S              C
......OOLL     ......OOLL
*.....OOIL     ..*...OOIL
**....OOIL     .**...OOIL
*..ZZ.OOII     ..*ZZ.OOII
G.GGGGGGGG     G.GGGGGGGG
GGGGG.GGGG     GGGGG.GGGG
GGGG.GGGGG     GGGG.GGGGG
GG.GGGGGGG     GG.GGGGGGG
GGGGGG.GGG     GGGGGG.GGG
GG.GGGGGGG     GG.GGGGGGG
G.GGGGGGGG     G.GGGGGGGG
GG.GGGGGGG     GG.GGGGGGG
GGGG.GGGGG     GGGG.GGGGG
```

四個追加發牌下，S 動作交由 S 或 C 續走都得 15、15、15、14。C 動作交由 S 得 16、15、15、17，交由 C 得 17、15、15、15。兩套續局都支持 S。此例經兩批同意後才挑出，四次平均無法證明對所有合法後續更好。

## 六、深洞、跨列規劃與獨立搜尋

**深洞干預 [37]。** 搜尋亂數混入盤面，直接換洞連抽樣也跟著改。交叉固定盤面與種子，24 個舊入口各移動一個洞，在原抽樣下從上往下第 1、3、5、7、9 洞分別改變 20、9、7、1、0 個首手。第九洞仍改了 19 題相對候選分數。模型直接編碼前三洞與第四洞覆蓋，後續搜尋可使深洞轉成淺洞。

同 24 個入口另取新後續，每手只讓前四洞正確，深處暫時換成可能的洞，逐手再揭露。原版 15.542、用替代盤種子搜真盤 15.208、同種子搜替代盤 17.417。後兩者差 +2.208 [+1.167, +3.250]，1／7／16。到剩四列時已差 1.125，之後仍差約 1.083。全批多用 53 顆，多消 21 行普通行、多留兩格。替代深洞可能前後矛盾，這是誤導干預，無法界定最佳部分觀測策略。舊入口也不能再算全新驗證。

**獨立提案 [38]。** C 不用 BC-4 估值，按九列覆蓋結構排序，已知搜尋寬 256、每根最多 48、最多四根配四組假想後續、寬 32。16 個新入口各兩後續，S 15.594、C 首手交回 S 15.875、全程 C 15.813，每局搜尋 CPU 分別 2.248、1.935、0.643 秒。另一批方向翻轉。事後兩批合計 C 15.297 對 S 15.500，Δ −0.203 [−0.703, +0.281]，≤13 分別 14、17。初次兩後續皆勝的五題，另四發牌三題平均仍較好。按全部入口只替換入選題，收益從 0.344 縮至 0.078。

**首次分歧交叉 [39]。** 24 個新入口，各四個條件後續。保留共同前綴，在首次不同物理落點、片型或 Hold 處固定一手，其後逐手用指定策略。每格 96 條完整路線，獨立入口仍為 24。

|動作／續局|平均顆數|≤13|估計 CPU 秒／局|
|---|---:|---:|---:|
|S／S|15.938|11|5.829|
|C／S|15.854|16|3.816|
|S／C|15.958|13|3.612|
|C／C|15.844|16|1.531|

固定 S 續局，換 C 手平均 −0.083。固定 C 續局為 −0.115。交互作用 −0.031 [−0.333, +0.313]。未見可跨兩批重現的各自偏好自己落點，仍可能有個案。兩批都支持同一方向的三題加抽四次仍同向。下節檢查較寬鬆的篩選能否複製。

## 七、最新一次學習和封存驗證 [40]

### 標籤如何產生

舊 24 題不用挑中三題的額外後續。新開發再加 12 題，另有 192 條完整交叉路線。對 S、C 兩種續局分別計算換 C 手的四次平均差 dS、dC，只取嚴格同號者。目標為共同符號乘兩者絕對值較小者，封頂兩顆。其餘保留為未知。

|來源|前兩次平均兩套同意|後兩次仍同向|至少一套反向|有平手無反向|四次平均同意|
|---|---:|---:|---:|---:|---:|
|舊 24|8|3|4|1|13|
|新 12|6|2|3|1|6|
|合計 36|14|5|7|2|19|

前輪 3/3 和本輪 5/14 的篩選條件不同。四次平均同意的 19 題中 13 題支持 C、六題支持 S。兩候選各自同寬搜尋，額外八組共同假想後續與標籤發牌分離。輸入差值包括落地高度、立即挖行、立即覆蓋分、已知搜尋最佳與前八均分、模擬完成均值。無截距 ridge，均方根標準化，正則係數 n/2，預測省至少 0.10 顆才換 C。模型只在首次分歧資料受訓，未調 BC-4 權重。

留一來源方向 14/19，建議換手十次有九次符合標籤。永遠答 C 有 13/19，直接看八抽均值也有 14/19。訓練只收兩策略同意的題，部署時不知道它們是否同意。開發 36 題含未收標籤者，估計每題省 0.285 顆，不能用作驗證結果。

### 32 個全新入口，每題一條實際發牌

主方案 `4230e65`，模型凍結 `6eb84b7`。來源 14917001001 至 14917001032，四種入口各八題。四個主要臂共 128 局全完賽。下表 Δ 相對 S，CPU 把共用決策按首次成本攤回，沒有匹配運算時間。

|策略|平均|≤13|勝／平／負|Δ 的 95% 區間|秒／局|毫秒／鎖|
|---|---:|---:|---|---|---:|---:|
|S|15.8125|4|基準|—|9.51|602|
|C|16.2813|4|6／16／10|[−0.188, +1.219]|2.36|145|
|模型只在首次分歧選一次|15.8750|5|2／26／4|[−0.188, +0.313]|10.29|648|
|模型每次分歧重評|15.6250|5|6／23／3|[−0.531, +0.125]|10.82|693|
|追加無訓練八抽，只選一次|16.0625|5|2／23／7|[−0.063, +0.594]|重用部分路線|—|

- 首次選擇在 30 個有分歧的入口換六次，兩勝四負。此處每題只有一條實局，和開發集 9/10 的條件不同。
- 反覆重評在 104 次分歧中改 33 手，共 17 局，九局改超過一次。23 手發生在還剩五至九列。對只選一次平均 −0.250 [−0.531, 0]。對 S 省六顆，分新局、10、40、60 列入口依序省 4、0、0、2 顆。預定至少省 0.25 顆、區間上界低於零且不新增失敗，只滿足最後一項。
- 看過前 12 局才於 `e0e9772` 追加無訓練首次對照。24 條路線可確定完全相同，另八題重跑。學習版首次選擇比它少 0.1875 [−0.500, +0.063]。在反覆模型遇到的 104 次比較中，原始均值有 35 次會選另一手。分歧後將進入新狀態，不能從這批軌跡代算未跑的反覆無訓練分數。
- S 和反覆版在首次剩四列前用 9.9375、9.6875 顆，之後 5.875、5.9375 顆。普通消行各 173，出口普通格合計 357、333。≤13 只多一題。這些是事後記帳，無法斷定差距來自哪一步。
- 新開發、驗證、追加程序分別用 687.09、746.35、69.36 CPU 秒，驗證峰值 RSS 12,492 KiB。原實驗 79 項 Rust、九項 Python 測試通過。首個驗證來源關閉快取重播四臂相符。這批資料不再適合調門檻後重報獨立成績。

## 八、從有限完賽到持續補行，再到 161 顆

### 8.1 守恆、出口與實測 [32–34]

相同入口清完原九列，令 N 為鎖數、K 為普通消行、R 為出口普通格。每顆增加四格，每個普通行移除十格，原垃圾與初始堆疊相同，故

    4 ΔN = 10 ΔK + ΔR

這是可逐局稽核的恆等式。第七節合計 −6 顆對應 −24 格。單局仍可能少消普通行卻留下更多格。格數相同的兩個出口也可能有不同洞口可達性、Hold 和袋進度。

[32] 重播 [28] 的 120 對舊入口，在有限盤及正常 9/3 盤逐鍵同步。240 條路線 3,743 手全部相符，原版 1,872 手中 1,369 手發生在首次補行後。這支持低盤面可執行相同路線。高盤面仍可能有出生、踢牆、頂出問題。新洞沒有交給有限策略，未量到主動使用新資訊的價值。

出口後統一由 S 按真實任務規劃。只有 18 對按鍵不同需實算，另 102 對同出口同政策差為零。清原九列、再挖三列、再挖十列，19 題模型相對原版合計差 **−1、+13、+7**，勝平負依序 7／108／5、6／106／8、6／106／8。後兩個數字是累計觀測點，未改搜尋終止條件。原本較快七題合計 −15 到最後仍 −15，個別兩題翻負。按勝負分組不能拿來部署。

**案例三，來源 13462831001。** 兩路前六手相同，替代路在剩六列對全部 12 種合法兩顆後綴皆可八顆清完。下表出口後只跑原發牌。

|路線|原九列|普通殘格|出口 Hold／Current 加預覽|再三列累計|再十列累計|
|---|---:|---:|---|---:|---:|
|BC-4|16|8|L／OSZITL|24|36|
|六列證書|14|20|O／JIOSZI|26|40|

少消兩普通行，多留 12 格，正好省兩顆。續挖下一列各花四、八顆。不能依單一反例估每格代價，因為盤形、手牌和序列消耗也一併改變。

**獨立重抽 [33]。** 新 24 入口，兩批各四個共同方塊及洞位後續，S 對 plain160。384 條完整路線 5,946 手通過投影，再續走十列。第一批選五題換政策，按全部入口平均省 0.125。第二批這五題兩勝一平兩負，全部入口有限 Δ +0.083 [−0.031, +0.260]，再三列 +0.031，再十列 −0.021。原先有限收益已消失。四抽差值的抽樣變異估計 0.440 顆²，入口真實平均差平方估計 0.095 [−0.106, +0.406] 顆²。後者是未截斷估計，負下界反映不確定性。

**提高抽樣精度 [34]。** 另 12 個新來源，巢狀四抽與十六抽只三題改選，兩退一平，獨立驗證 Δ +0.104 [0, +0.292]。相對所有四抽子集平均則 +0.014 [−0.095, +0.131]。480 條路線耗 901.38 CPU 秒。不能推論少抽更好，也無從推論擴到一百抽能解決候選不足。

### 8.2 目標函數的差異

從共同歷史 h、已用 b 顆出發，τ 為在實際補行環境清完入口原九列所需的額外鎖數，X 為該時完整狀態及合法觀測歷史。若兩臂都可完成，固定同一合法續局時

    ΔE[剩餘總鎖數] = ΔE[τ] + ΔE[V續(X)]
    P(總鎖數 ≤ 161 且完賽 | h) = E[F續(X, 161 − b − τ) | h]

V 為後續平均成本，F 為給定剩餘預算內成功的條件機率，未達出口或失敗對成功機率貢獻零。有限策略能投影執行時才能用其鎖數替代 τ。若部署時恢復新洞資訊而改選，須重新測量。即使預期總顆數下降，左尾仍可能退步。沒有理由把 9L 平均差直接乘以 100/9。

**紀錄必要條件 [32]。** 相鄰洞不同，連通四格一次最多填最上方一個垃圾洞，O 無法填。令 D 為挖行數，O 為已鎖 O 片數，Z 為沒有挖行的非 O 鎖數，則 N = D + O + Z。161 個來源是 23 袋，單 Hold 使前 161 次鎖定最多取自前 162 個來源，至多 139 個非 O。成功必要條件為 Z ≤ 39。歷史 64 局到第 20、40、60、80、100 列平均 Z 為 11.56、24.20、36.59、49.09、60.20。第 60 列已有 15 局超標，第 80 列全部超標。故這批固定前綴無法靠最後 20 列救回。這無法證明其他策略必敗，也不支持每手貪挖，案例一已提供反例。

## 九、執行者的自我審查

1. **資料規模容易被高估。** 同一局面的數十個後續、同一路徑的多個盤面、同一來源的多個研究都相關。現有證據既符合跨來源樣本太少，也符合動作優勢小且不穩、特徵不足、政策改變後分布漂移。沒有控制其他因素的學習曲線，無法排名病因。
2. **基準會塑造標籤。** 多數替代手由 BC-4 產生，再由它接手。換成 C 後能觀察部分交互作用，仍只覆蓋兩種政策。撤回「太依賴 BC-4 已被證明是主因」的說法。尚未同條件替換高品質教師。
3. **會找短解不等於會在當時選對。** 從實際未來回選短路線，會同時選到有利發牌。反過來，只收雙方一致題也把最容易判斷的局面挑進訓練。應保留未入選母群和分歧幅度。
4. **算力及實作混雜。** 多數研究對照 screen，最新模型同時獲得額外搜尋。全程重評與一次介入也改變執行頻率。剩餘量可能在固定模式僅造成共同線性偏移，還可能改變亂數、終止、轉移與殘局分支。第五次外部審查提出的逐候選隔離仍未完整做完。不能把 A/B 差距解讀成純數值特徵效應。
5. **檢定力有限。** 很多試驗大部分平手，反覆嘗試後的最佳子群尤其脆弱。以 [40] 的 32 對為例，只有九個非平手，六勝三負的雙側精確符號檢定約 0.508。這只檢查非平手勝率，和按顆數計算的主分析不同。零紀錄局不能判定真實機率為零。

## 十、交給 GPT-6 Pro 的獨立審查任務

請先從物理、資訊集合與目標函數推導，再評價本報告的證據。請主動找出本文的錯誤、替代解釋、遺漏的對照和足以推翻作者判斷的結果。無須沿用目前的模型、研究順序或命名。

1. 在合法 Next-5 下，能否為典型入口估計 BC-4 與最優合法完整 9L 政策的差距？請分開可證下界、可行合法上界、全知見證及未解部分。
2. 若要把某手標為錯手，應採固定續局的平均顆數、達標機率、跨多種續局的穩健性，或其他量？怎樣控制大量篩選的偏差、近似求解誤差與發牌噪音？
3. 哪個小型實驗最能區分獨立入口不足、每題抽樣不足、候選缺乏互補、表徵或模型不足，以及後續策略不配合？請對每個假說給出會使你改變判斷的觀察。
4. 若從零重新設計，完整 9L 還應是主要習得任務嗎？請比較精確小域、策略改進、強化學習、自我生成難題、搜尋改造及其他方案。若建議 1L→9L 或競爭專家，請說明如何測保留、互補和合法重評。勿以固定 3L 接力替代原問題。
5. 有限改善在什麼條件下能保留到 100L 的平均和極端左尾？請提出可反駁的直接遷移檢驗，分開通用規劃、嚴格局部、補行校正，並指出應在何時放棄或轉向。

**期望審查輸出。** 請列出最可信與最不可信的三項判斷，選一個最優先實驗及一個競爭解釋的對照。指定資料切分、主要估計量、失敗計分、CPU 試跑與上限、擴樣及停止條件。若應暫停 9L，請提出能更直接檢驗 161 目標的替代實驗。不要把仍待實測的推測寫成已確認結果。

## 附錄｜固定版本來源索引

編號按報告首次進入分支的順序。每列原報告含當時的設定、限制與重現說明。資料夾連結可查原始紀錄、程式及可用的預定方案。建議優先讀 02、09、25–28、29、32–33、37–40。歷史階段只作背景，未將其他平行分支併入分析。

[PHASE_SUMMARY](https://github.com/jush0147/DigKiwi/blob/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/PHASE_SUMMARY.md) · [PHASE4_SUMMARY_FOR_GPT6PRO](https://github.com/jush0147/DigKiwi/blob/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/PHASE4_SUMMARY_FOR_GPT6PRO.md) · [PHASE5_TO_7_SUMMARY_FOR_GPT6PRO](https://github.com/jush0147/DigKiwi/blob/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/PHASE5_TO_7_SUMMARY_FOR_GPT6PRO.md)

|編號|原報告|程式與資料|
|---|---|---|
|01|[DigKiwi 第一輪完整 9L 專精與 100L 遷移](https://github.com/jush0147/DigKiwi/blob/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/full_cheese_9l/REPORT.md)|[full_cheese_9l](https://github.com/jush0147/DigKiwi/tree/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/full_cheese_9l)|
|02|[零訓練 BC-4 局部規劃對照](https://github.com/jush0147/DigKiwi/blob/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/visible100_baseline/REPORT.md)|[visible100_baseline](https://github.com/jush0147/DigKiwi/tree/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/visible100_baseline)|
|03|[完整有限 9L 的反事實落子排序](https://github.com/jush0147/DigKiwi/blob/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_rank/REPORT.md)|[finite9_rank](https://github.com/jush0147/DigKiwi/tree/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_rank)|
|04|[完整 9L 的首手候選覆蓋](https://github.com/jush0147/DigKiwi/blob/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_rank/DIVERSE_REPORT.md)|[finite9_rank](https://github.com/jush0147/DigKiwi/tree/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_rank)|
|05|[完整 9L 的等預算 Hold 候選](https://github.com/jush0147/DigKiwi/blob/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_hold_reserve/REPORT.md)|[finite9_hold_reserve](https://github.com/jush0147/DigKiwi/tree/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_hold_reserve)|
|06|[完整 9L 的有界見證與合法續局](https://github.com/jush0147/DigKiwi/blob/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_teacher/REPORT.md)|[finite9_teacher](https://github.com/jush0147/DigKiwi/tree/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_teacher)|
|07|[完整 9L 的分歧觀測與排序](https://github.com/jush0147/DigKiwi/blob/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_divergence/REPORT.md)|[finite9_divergence](https://github.com/jush0147/DigKiwi/tree/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_divergence)|
|08|[完整 9L 的替代落點穩定性](https://github.com/jush0147/DigKiwi/blob/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_stability/REPORT.md)|[finite9_stability](https://github.com/jush0147/DigKiwi/tree/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_stability)|
|09|[完整 9L 的合法候選與篩選後續數](https://github.com/jush0147/DigKiwi/blob/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_proposal_sampling/REPORT.md)|[finite9_proposal_sampling](https://github.com/jush0147/DigKiwi/tree/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_proposal_sampling)|
|10|[完整有限 9L 的剩餘成本模型](https://github.com/jush0147/DigKiwi/blob/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_value/REPORT.md)|[finite9_value](https://github.com/jush0147/DigKiwi/tree/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_value)|
|11|[用完整 9L 完賽顆數調整普通消行的估值](https://github.com/jush0147/DigKiwi/blob/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_balance/REPORT.md)|[finite9_balance](https://github.com/jush0147/DigKiwi/tree/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_balance)|
|12|[從完整 9L 短路線學習何時改變落子](https://github.com/jush0147/DigKiwi/blob/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_routes/REPORT.md)|[finite9_routes](https://github.com/jush0147/DigKiwi/tree/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_routes)|
|13|[50 題刻意過擬合實驗](https://github.com/jush0147/DigKiwi/blob/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_capacity/REPORT.md)|[finite9_capacity](https://github.com/jush0147/DigKiwi/tree/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_capacity)|
|14|[完整 9L 的前三候選與成對成本學習](https://github.com/jush0147/DigKiwi/blob/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_pool/REPORT.md)|[finite9_pool](https://github.com/jush0147/DigKiwi/tree/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_pool)|
|15|[完整 9L 的 PIMC 世界分數實驗](https://github.com/jush0147/DigKiwi/blob/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_worlds/REPORT.md)|[finite9_worlds](https://github.com/jush0147/DigKiwi/tree/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_worlds)|
|16|[完整 9L 的重複搜尋與提前刪除候選](https://github.com/jush0147/DigKiwi/blob/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_merge/REPORT.md)|[finite9_merge](https://github.com/jush0147/DigKiwi/tree/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_merge)|
|17|[完整 9L 標註預算與泛化落差](https://github.com/jush0147/DigKiwi/blob/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_budget/REPORT.md)|[finite9_budget](https://github.com/jush0147/DigKiwi/tree/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_budget)|
|18|[完整 9L 的跨列結構與 Hold 選項](https://github.com/jush0147/DigKiwi/blob/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_frontier/REPORT.md)|[finite9_frontier](https://github.com/jush0147/DigKiwi/tree/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_frontier)|
|19|[從完整 9L 短路線模仿落子](https://github.com/jush0147/DigKiwi/blob/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_imitation/REPORT.md)|[finite9_imitation](https://github.com/jush0147/DigKiwi/tree/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_imitation)|
|20|[同題完整 9L 路線的成對偏好學習](https://github.com/jush0147/DigKiwi/blob/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_preference/REPORT.md)|[finite9_preference](https://github.com/jush0147/DigKiwi/tree/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_preference)|
|21|[完整 9L 的搜尋策略多樣性與每次挑戰成本](https://github.com/jush0147/DigKiwi/blob/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_diversity/REPORT.md)|[finite9_diversity](https://github.com/jush0147/DigKiwi/tree/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_diversity)|
|22|[保留不同完整 9L 解法，能否少用方塊？](https://github.com/jush0147/DigKiwi/blob/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_branches/REPORT.md)|[finite9_branches](https://github.com/jush0147/DigKiwi/tree/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_branches)|
|23|[完整 9L 的首手 Hold 反向對照](https://github.com/jush0147/DigKiwi/blob/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_hold_pair/REPORT.md)|[finite9_hold_pair](https://github.com/jush0147/DigKiwi/tree/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_hold_pair)|
|24|[完整 9L 的自然分歧與單手複驗](https://github.com/jush0147/DigKiwi/blob/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_duel/REPORT.md)|[finite9_duel](https://github.com/jush0147/DigKiwi/tree/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_duel)|
|25|[同方塊落點選擇能否由完整 9L 對局學得？](https://github.com/jush0147/DigKiwi/blob/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_landing/REPORT.md)|[finite9_landing](https://github.com/jush0147/DigKiwi/tree/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_landing)|
|26|[完整 9L 第三批驗證](https://github.com/jush0147/DigKiwi/blob/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_replication/REPORT.md)|[finite9_replication](https://github.com/jush0147/DigKiwi/tree/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_replication)|
|27|[凍結十九題落點模型的完整 9L 驗證](https://github.com/jush0147/DigKiwi/blob/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_frozen19/REPORT.md)|[finite9_frozen19](https://github.com/jush0147/DigKiwi/tree/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_frozen19)|
|28|[凍結十九題模型在有堆疊完整 9L 的獨立檢驗](https://github.com/jush0147/DigKiwi/blob/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_stack_test/REPORT.md)|[finite9_stack_test](https://github.com/jush0147/DigKiwi/tree/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_stack_test)|
|29|[用幾何下界與按鍵重播定位完整 9L 漏解](https://github.com/jush0147/DigKiwi/blob/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_cert/REPORT.md)|[finite9_cert](https://github.com/jush0147/DigKiwi/tree/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_cert)|
|30|[等到下一顆揭露，能否改善完整九列？](https://github.com/jush0147/DigKiwi/blob/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_window/REPORT.md)|[finite9_window](https://github.com/jush0147/DigKiwi/tree/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_window)|
|31|[在完整 9L 中檢驗剩六列的首步](https://github.com/jush0147/DigKiwi/blob/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_two/REPORT.md)|[finite9_two](https://github.com/jush0147/DigKiwi/tree/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_two)|
|32|[從 161 顆反推完整 9L 的研究路線](https://github.com/jush0147/DigKiwi/blob/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/route_review/REPORT.md)|[route_review](https://github.com/jush0147/DigKiwi/tree/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/route_review)|
|33|[完整 9L 的優勢能否跨發牌、跨補行保留？](https://github.com/jush0147/DigKiwi/blob/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/paired_refill/REPORT.md)|[paired_refill](https://github.com/jush0147/DigKiwi/tree/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/paired_refill)|
|34|[完整九列的入口策略選擇，四組與十六組未來](https://github.com/jush0147/DigKiwi/blob/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_precision/REPORT.md)|[finite9_precision](https://github.com/jush0147/DigKiwi/tree/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_precision)|
|35|[以兩個洞口的局部堆疊保留完整九列搜尋候選](https://github.com/jush0147/DigKiwi/blob/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_access/REPORT.md)|[finite9_access](https://github.com/jush0147/DigKiwi/tree/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_access)|
|36|[完整 9L 入口，主搜尋淘汰與世界評分的影響](https://github.com/jush0147/DigKiwi/blob/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_gate/REPORT.md)|[finite9_gate](https://github.com/jush0147/DigKiwi/tree/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_gate)|
|37|[DigKiwi 內部審查，完整 9L 的深層洞位何時影響成績？](https://github.com/jush0147/DigKiwi/blob/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/self_review/REPORT.md)|[self_review](https://github.com/jush0147/DigKiwi/tree/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/self_review)|
|38|[完整九列的獨立覆蓋成本搜尋](https://github.com/jush0147/DigKiwi/blob/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_cover/REPORT.md)|[finite9_cover](https://github.com/jush0147/DigKiwi/tree/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_cover)|
|39|[同一個落點，換人續走會改變評價嗎？](https://github.com/jush0147/DigKiwi/blob/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_cross/REPORT.md)|[finite9_cross](https://github.com/jush0147/DigKiwi/tree/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_cross)|
|40|[完整 9L 能否從兩套續局的一致偏好學到更省顆的動作？](https://github.com/jush0147/DigKiwi/blob/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_agree/REPORT.md)|[finite9_agree](https://github.com/jush0147/DigKiwi/tree/6b06496fb1ec54d330d5a3a82e1b837e62ce1ead/research/finite9_agree)|
