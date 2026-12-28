# 重現方法與原始證據

Astra 2 · 分支 `research/astra2/third-handoff` · 基準 `bee50a8741a020b5b717f09ef5e62ac35e4cb660` · [研究摘要](README.md)

## 從完整 checkout 的根目錄執行

使用 Linux x86-64、Bash、GNU coreutils、xz、Rust 1.90.0、Python 3.12.14 與 NumPy 2.3.5。保留 Python 的 assert，Cargo 按本目錄的 lockfile 建置，首次建置須能取得依賴。以下三種模式選一，會寫入同一個 `target`。只需 CPU。

~~~bash
bash research/third_handoff/check.sh deep
bash research/third_handoff/check.sh normal
bash research/third_handoff/check.sh saved
~~~

* `deep` 重新抽取所有位置，跑四個 Rust 程序，對每一個移動查詢另用逐欄搜尋核對。`normal` 只省逐欄核對。`saved` 從本輪保存的三洞遮罩開始重算政策、命題證書和重播。
* 三種模式都會另求解鏡像位置、重做原生 Stacker 正推及按鍵核對。腳本逐檔比對 `evidence`，壓縮檔比對解壓後內容。前輪的兩洞遮罩、表格直接從同一提交讀取，想從頭核對兩洞可先執行 `bash research/one_spare/check.sh deep`。
* 本次離線環境 AMD EPYC 9V74，配額 4 CPU、16 GiB，無 GPU、無 Colab。熱建置逐欄全驗約 229 秒，另加資料抽取與最後一個公開位元實驗約 4 秒。時間依負載而變。沒有量實戰決策延遲。

只看實例可在 `research/third_handoff` 執行以下片段。每條按鍵從開局開始，沒有任意載入中盤。`H` 暫存，`l r` 左右，`> < 2` 順逆及 180 度旋轉，`v` 降到底不鎖，`!` 硬降鎖定。片洞序列未用的尾端依[重播程式](../multi_return/replay.py)合法補齊。

~~~bash
cargo build --release --locked --bin verify
for f in scripts options_scripts reflected_scripts; do
    xz -dc "evidence/$f.xz" | target/release/verify >"target/$f.traces"
done
wc -l target/{scripts,options_scripts,reflected_scripts}.traces
awk '$5+$6<=$7' evidence/obstruction
~~~

三組依序應有 44、264、56 條。最後一條應無輸出，因為每組共同最佳都嚴格低於分開最佳之和。

## 模型與轉移

位置索引 R、來源局號、舊路號和欄號均從零算起。沿用 [128 局](../visible_bridges/fresh.xz) 和 [96 局](../prep_timing/fresh.xz) 全部歷史，先從觀測重建 D（挖一行垃圾，可兼清普通行）、C（只清普通行）、Z（零消行）。從可見垃圾 $g=3,4,5$ 經 Z 補到九行的每次事件都納入，觸發手固定。P 為 C 或 Z。本次期限內只容許一手 P，可不用。對應的[輸入](../one_spare/evidence/input.xz)每列 `[[來源,局號,已鎖手數],h,普通區,Hold+Current+Next5,袋餘片,剩餘垃圾量]`。普通區由底往上，最低位為左欄。每處 $h$ 有 $g$ 個舊洞，第 $g$ 欄值記為 $c$。新洞按 $x≠c,y≠x,z≠y$ 共 729 種，全部在這次回補後可見。

[主程式](src/main.rs)延伸[兩洞演算法](../one_spare/MODEL.md)。[建置程式](build.rs)匯入 [contact_transfer](../contact_transfer/src/main.rs) 的十欄並行可達性與 [prep_timing](../prep_timing/edges.rs) 幾何，將普通區陣列擴至 15 行。每個姿勢記錄在哪些頂洞欄可以到達它，按合法移動更新直到閉包，任何一格受阻都可支撐。觸洞仍可離開。起始普通區最高六行，D 只在普通區前三行加格，一手 P 至多加四行。所需普通區不高於十行，可見垃圾至多九行。此界只給實際採用的轉移。模型無自然下落和操作時限。

相鄰單洞錯欄且片連通，無法碰到頂洞以下的垃圾。挖洞後以剩餘垃圾量截斷，新的可見數為 $\min(\mathrm{remaining},\max(3,G-1))$，此處 $G$ 是動作前可見數。Z 補到至多九行，C 不變。更深的回補洞在所求目標以下，既不改變物理可行性，也不帶入額外資訊。若 P 已用完，頂洞正上方被佔或用 O 都不可能挖，可以剪枝。每手在 Current 與 Hold 中選一種片，相同片種的兩個選項合併，Hold 始終已有片。

舊路至多 $g+1≤6$ 手，來源都已可見。到最後一個舊洞挖完，至少已鎖三手，所需新來源皆已進入預覽。列舉交接後 DDD、PDDD、DPDD、DDPD，已用 P 只准 DDD。P 不換頂洞，所以取交集時與緊接的 D 共用同一洞欄。D 後才切換到下一欄。各路徑取聯集，同一分支已覆蓋的欄位可跳過。對 $x$ 各存一個 100 位元的 $(y,z)$ 集合。`deep` 對 2,043,571 個根內快取未命中查詢核對姿勢 BFS 和落鎖結果。頂洞正上方已佔時該洞不能進入，這些欄共用一次純量查詢。

[direct.py](direct.py)在 R1745、R387 及鏡像的特定目標上，從可見牌帶出發逐手正推，按 [Stacker](../contact_transfer/src/bin/native.rs) 產生落鎖表。P 用完後僅以形狀靜態必要條件預篩 D。比對全部成功的「舊路、片序」集合。這些案例剩餘量充足，不會遇到少於三行庫存。重播另以[專案引擎](../handoff/src/bin/verify.rs)逐鍵檢查策略見證。這些都是作者自行交叉核對。

## 片序與策略的先後

後續未知來源稱 U、V、W，依序於第 1、2、3 手鎖後進入預覽。從袋餘片依序無放回取 $g-2$ 字，空袋重開七片，得 $M≤210$ 個等權字，不足三字的部分只有一個空分支。短目標僅用前 $g-3$ 字，擴至相同分母。[game.py](game.py)將三洞解依完整歷史接到原先 9,426 條兩洞有解舊路，驗證每條歷史每個字的長成功都包含在短成功中。無任何成功的路徑不會提高非負目標。

以 $T(r,u,v,w)$ 表示舊路 $r$ 在該字能接的三元組集合。合併資訊組 $C$ 中每種三元組在交接前使用相同策略，交接後可用正確三元組。依序揭露的策略值為

~~~text
max_A Σ_u max_B Σ_v max_C' Σ_w max_{r 以前三手 A,B,C' 開始} weight(C ∩ T(r,u,v,w))
~~~

A、B、C' 都是物理落鎖結果，並保留已放的片。每個 max 按當時已知的上層分支分開選擇。這是可實施上界，逐層回取最佳者即可實現。完整可見時各三元組各自計算。片序 Oracle 則允許一開始就選擇依賴整個字的舊路。多目標版本見 [HORIZONS.md](HORIZONS.md)。

採理想 JstrisRounded 與獨立七袋。端欄 0、9 的 $a=1$，其餘 $a=2$，令 $D(j)=18-a(j)$。對合法三元組，每個字權重 $a(x)a(y)a(z)272^2/(D(x)D(y))$，分母 $D(c)272^2 M$。因 $D$ 整除 272，最佳化全用整數。位置等權平均。沒有假定每個合規序列都可找到相同遊戲 PRNG 的 seed。

## 檔案索引

壓縮檔以 `xz -dc` 讀。除分隔欄位的純文字和 CSV，結構資料都是每行一筆 JSON。

* [rows.xz](evidence/rows.xz) 每列 `[來源識別,查詢數,舊路數,有長解的路]`，每條路為 `[歷史,逐字遮罩]`。歷史逐手記 `[片種,是否挖,鎖後普通區]`。遮罩空字串代表零，否則為 250 位十六進位數，位元 $100x+10y+z$。字序見 [draws](../one_spare/score.py)。正文路號採[兩洞清單](../one_spare/evidence/paths.xz)的順序，鏡像另用自己的長解路號。
* [values.csv](evidence/values.csv)、[report](evidence/report)由 [values.py](values.py) 產生。`live2/live` 為短、長完整洞資訊分子，`oracle` 為額外預知片序，`xy/xz/yz` 只看到指定欄至交接，`z1` 等表示確切欄於指定手後恢復。`original/best4` 來自[前輪四表](../shared_codes/evidence/ytables)。`shortfirst/longfirst` 是優先一項後另一項的分子。`p2/p3` 計可接的洞對，後者需存在第三洞。`triples` 計有長解三元組，`common_lost` 計兩目標最佳衝突，`union_lost` 計長值低於短值和長 Oracle 的較小者，`oracle_lost` 計長值低於長 Oracle。
* [triples.xz](evidence/triples.xz) 是所有正長值的 `i xyz S L 優先S時的L 優先L時的S L上界`，各數值皆為字數。[frontiers](evidence/frontiers)僅記有衝突的 `[位置,三元組,M,非支配點,兩項各自最佳可共用首手的代表路號,線性權重漏點]`。數字洞序左補零。[policies](evidence/policies) 是 R387 的路號字與兩分數。
* [contexts.xz](evidence/contexts.xz) 記 `[i,j,總交集,一種最小分割,單情境最大組數,情境到集合族]`。座標 j 從零起算。情境以另兩欄依序組成十位與個位。集合族十六進位的第 $s$ 位表示欄子集 $s$ 能否共用一組，無限制者省略。[rules.xz](evidence/rules.xz) 每筆 `[j,範圍,模式,舊鍵,情境鍵,分割]`。範圍為 `root` 或舊洞字尾長度。模式 0、1、2、3 各取 -1、十位、個位或完整情境。分割是十欄位元集合的十進位清單，無記錄可用 `[1023]`。[staged.xz](evidence/staged.xz) 為 `[i,j,揭露時點,集合族,分割]`，4 表示交接。
* [鏡像反例](MIRROR.md)附逐案檔案連結。`reflected.xz` 保存新位置與完整求解列。`bits.xz` 每行是二分遮罩、最少合併欄對數（0 表無解）、二十個可選欄對集合，按 $k=0…9$ 各列布林值 0、1，集合位元按 45 個升序欄對的字典序。`side.py` 從逐路遮罩另算所有對角欄對的分開與合併值。

## 最低補行的回歸對照

初稿漏掉挖到少於三行時自動補行。修正後每個位置的舊路清單、三洞遮罩逐項相同，查詢數有 36 處變化。[逐列紀錄](evidence/refill)只作診斷，沒有使用錯誤版本的計分。前輪兩洞目標到達時才最早可能出現這個差異。重做此項對照時，在另一份臨時 checkout 將 `src/main.rs` 的 `after_dig` 函數體暫換為 `(g - 1).min(remaining)`，於該目錄建置 `cargo build --release --locked`，以 `target/release/third-handoff <target/input >target/provisional` 產生未修正版輸出（輸入可由 `xz -dc ../one_spare/evidence/input.xz` 取得）。回到正常研究目錄跑完任一模式，再以 `python3 precheck.py /完整路徑/target/provisional | cmp - evidence/refill` 比對。
