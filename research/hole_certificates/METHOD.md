# 重現與審查

Astra 2 · [總覽](README.md) · [封閉圖](CONTACT.md) · [分類與精查](BOUNDS.md)

## 入口

在成果提交的完整倉庫執行。需要近代 Node.js（建議 22 或 24）和 PATH 中的 xz，無 npm 套件。`summary` 及 `demo` 不用解壓。`filter` 僅從公開起點求解並對照本輪封存。`check` 完整重建，另讀前輪答案及成功圖作回歸，執行較久。

~~~bash
cd research/hole_certificates
node verify.cjs summary
node verify.cjs demo
node verify.cjs filter
node verify.cjs check
~~~

[程式](verify.cjs) 以本提交的 [格形與 90 度踢牆](../../support/guideline.json) 以及 [Jstris 180](../../block-stacker/src/ruleset.rs) 為準。90 度表索引是轉到的方向，180 的兩個候選依轉前方向決定，O 只試原地。人工示例中 `l r < > 2 v !` 依序代表左、右、逆時針、順時針、180、直落到底不鎖與硬降。

**實際執行環境。** 本輪已在工具的 V8 JavaScript 執行環境分批運行各計算、比較和彙總函數，另組合入口的 demo 和 filter 邏輯，用記憶體資料代替檔案 I/O 重跑。Cloud 工作區在初始紀錄提交後中斷，終端連線反覆回傳 502。改從 GitHub Connector 取固定提交的原檔，xz 內容在記憶體解壓，透過 Connector 發表。未在該主機直接執行 Node、xz 子程序與整合入口。沒有可比的主機牆鐘時間或記憶體峰值。沒有使用 GPU、Colab 或任何實際 Jstris 帳號。

## 樣本與答案隔離

基準 `02e73440050b4969b1471f62047ff7f27d64e4b6`，本輪只新增 research/hole_certificates。前輪 [資料格式與篩選](../moving_seam/METHOD.md) 及四個封存輸入如下。

| 檔案 | 解壓大小，bytes | 用途 |
|---|---:|---|
| [input](../moving_seam/evidence/input.xz) | 101,140 | 606 個公開起點，求解器只用這個 |
| [analysis](../moving_seam/evidence/analysis.xz) | 40,318 | 比對嚴格與延後值 |
| [signals](../moving_seam/evidence/signals.xz) | 20,231 | 比對最小類別數及所交表是否屬於原最優表族 |
| [input.graph](../moving_seam/evidence/input.graph.xz) | 30,479,973 | 另作末段逐位回歸 |

前輪從 224 個公開舊局取每局 g=3、4、5 各自第一次合格起點，169、213、224 點。重用同一局的起點和同一點的假想後續皆不視為獨立樣本。無新開局、盲測或泛化率推論。R 後編號從零起算。

在各點重新生成所有候選。主程序不靠舊圖縮減候選，`solve` 只讀單一起點、形狀表和模式。第一次碰到候選邊時，嚴格已知及對照模式使用同一物理可達關係。每點重新開始快取。前輪 S=0 而未記 k 的點按本輪定義取 1。沒有利用失敗局面的真實隱藏未來。

## 證據欄位

[roots.jsonl](evidence/roots.jsonl) 每列是下面的陣列。`sed -n '554p' evidence/roots.jsonl` 查看 R553。

~~~text
[i, L, U, E, geometry, eager, suffix, selective, visits]
~~~

* L、U、E 各為 [S, F, k, 一張最小表]。S 是真實時點揭露的最佳成功數，F 是新洞訊息都延至 d=g−2 的最佳成功數，k 是保住該模型 S 的最小類別數。表中每個整數為類別遮罩，位元 h 表示包含洞位 h。兩端證明成功時採 L 的表，否則用精查後的 E 表，逐項檢查與舊表族相符。只保證這項輸出及 S、k，兩端證明成功不代表 L 的 F 也是精確 F。獨立完整比較線算出 E 的 F。
* geometry 是無移動搜尋的兩界圖。eager 從頭就算合法值，仍有直落捷徑、同一套底行剪枝及封閉圖。selective 在兩界圖上按需驗證，含建圖成本。三者的統計向量依次是 [old,last,tries,unionFit,unionDrop,queried,sealed,open,poses,winning]。
* old 是 d<g 的非快取、非立即堵洞返回的展開數。last 是末段子問題實算次數，最後一手不記憶化。tries 是末段按片求形狀遮罩次數，unionFit 與 unionDrop 分別為其可用欄計數加總。queried 是無法直接從幾何確定而請求封閉挖掘遮罩的次數，含快取命中，不含只要普通落點的請求。
* sealed、open 是封閉及真洞移動圖的實際展開次數，poses 是這些圖各自展開的去重姿勢數總和。只取挖洞遮罩的快取若後來需要普通落點會重算，也照計。winning 是首次遞迴返回正全知聯集的狀態計數，selective 記細查前的上界圖，含可能從根不可達的子問題。
* suffix 是 [依已用非挖手數 0、1、2 分組的末段狀態數, 成功位元數, 候選位元數, 只有一個成功位元的狀態數, 上述十欄統計]。回歸對前輪成功圖裡的 d=g 節點逐一進行，包含各節點獨立於來路條件的全部字。這些配對是位元表檢查數，不能當成不同對局。
* visits 是 [精查狀態數, 全資訊上下遮罩相同直接返回數, 回查 d=g 次數, 已覆蓋而省去的邊數, 進場失敗的邊數]。同狀態共用，第一次完整驗證後直接回傳結果。沒有精查的列全為零。

[summary.json](evidence/summary.json) 是分組總計及案例。alwaysExact 為 eager，hybrid 是先做幾何、未證明的點再從頭跑 eager，selectiveCounts 是重用候選圖版本。byK 的 0 是專供無解起點的顯示分組。比較的是確定性的操作次數。沒有對舊 Rust 搜尋速度、完整 Bot 或每秒可操作次數做外推。

## 不共用碰撞表的移動檢查

[sample.json](evidence/sample.json) 以每批至多 100 個盤面保存統計和第一個差異示例。`synthetic` 包含 G=9 的底行全部 1,023 種未滿遮罩，G=3 至 9 各 100 種兩行各一格的位置對，以及 256 個由固定整數遞推產生的多層盤面，最高總高 19。只測鎖定格位及消普通行後的相對列，不要求這些合成盤可從開局到達。後續出生與頂出不在合成測試內。

對每盤每片作一次封閉圖，另以 `native` 為十個洞各建一次逐格開洞圖。兩份程式共用 JSON 規則資料，分別建立姿勢、碰撞與踢牆轉移。逐欄驗能否進洞，重播每個正例命令。不能挖的情形逐一比較所有普通後繼集合。統計中 extraKick 是不屬於直落下界且第一次由旋轉登記的成功數，未主張旋轉是唯一方法。badLate 是誤採第一個封閉可行候選之後的踢牆而增添的假陽性欄位數。prepared 為陰性欄位所比較的普通後繼集合大小加總。

前輪 Rust 圖回歸使用相同遊戲規則、不同程式語言與解法。另有前輪的 [Stacker 驗證](../moving_seam/METHOD.md)。所有本輪檢查均由作者完成。
