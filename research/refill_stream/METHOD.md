# 驗證與重現

Astra 2 · [報告](README.md) · [證明](THEORY.md) · [單批](RESET.md) · [紀錄](LOG.md)

## 執行

在成果提交的倉庫根目錄執行，共用 target，請依序執行。Python 3.10 以上，保留斷言，另需 Bash、xz、cmp。deep、full 需要 Cargo 與 Rust。原生程式使用倉庫內 block-stacker 及本目錄的 Cargo.lock。

~~~bash
bash research/refill_stream/check.sh saved
bash research/refill_stream/check.sh deep
bash research/refill_stream/check.sh full
~~~

* saved 從封存資料重建候選動作對、靜態放寬、全部分割、每一份方案和重播輸入，核對已存逐鎖輸出。重做 S、I、O 例、單批全表統計及與舊表的交叉檢查。原生搜尋與全表遞推讀存檔。
* deep 另從兩個第 43 鎖起點重算所有零消行後繼、所有可能連挖及按鍵，並從開局重新跑所有方案。與封存輸出逐位元組比較。
* full 包含 deep，再從前輪封存的全路徑表重算四批單批情境，逐列比對。若要重造前輪的路徑表，另見 [sixth_preview](../sixth_preview/METHOD.md) 和 [refill_three](../refill_three/METHOD.md)。本輪無須從 GitHub 讀取歷史 Git 物件。

Linux x86-64，AMD EPYC 9V74，四核心配額，Python 3.12.14，Cargo 1.90。離線單程序測得 saved 約 1.2 秒、已有編譯快取的 deep 約 6.9 秒，四批重算連同 deep 約 142 秒。另有前期試探搜尋，未計入重現耗時。無 GPU、Colab 或線上操作。沒有自然下落、有限鎖定時間或 4 PPS 驗證。

## 資料與篩選

在 [#352 公開開發記錄](https://github.com/jush0147/DigKiwi/tree/f898e2bc54ab4acbfcb910078d1b4598eff51830/research/visible_cost/blind) 的 03 上構造。取 [alt-start](../refill_three/evidence/alt-start.xz) 第一列的前 42 片、前 23 洞，以及 [alt-replays](../refill_three/evidence/alt-replays.xz) 第一列的前 42 鎖。第 42 鎖用 Hold 叫出 T，第七袋第一片進入 Hold，可替換該袋而沿用前 42 手。改洞也保留那些手。第七袋已影響前面的預覽，這只是重播固定操作，未宣稱原策略遇到改局會選同一路。

[worlds.py](worlds.py) 明列兩組全體世界。舊串 a 為第 24 至 26 洞，b 為其後二或三洞。其餘洞從上一洞向右一欄循環補到 100。第八袋以 U 開頭，其餘按字母排序，接著再一完整袋。於是所有洞相鄰異欄，所有袋皆七片各一。前 42 鎖看到的預覽不含 U，在第 43 鎖選定後 U 才進入 Next-5。之後預覽的變動由 U 完全決定。新串 b 在第 43 鎖之前不可見，之後目標字母全在可問區或已成公開頂洞。腳本不將模擬用的完整片序或未揭露的洞輸入決策器。

挑例子時先試固定舊洞、重選回補和改袋，然後允許換第 24 至 26 洞。按原生落點與袋內剩餘片的排列試探，從挖的物理形狀倒推洞序。尋找同一個舊串能迫使兩種不同首挖的情況，再找舊串間相衝突的動作對。先找五連挖，後改六連挖使 U 真能上場。兩例均是看完候選再挑。沒有全起點最大性、開局抽樣、統計泛化或紀錄挑戰。

[profiles.py](profiles.py) 在選定兩盤、片序和 U 集合重做局部發現。各方向放置最低格，生成相鄰異欄的洞字。靜態有解且首挖唯一的字依 (a,U,首挖) 收集所有 b。左邊頂點為 a，右邊為跨 U 的動作對向量，每欄任取兩個能被迫的動作。一條邊代表這列可用適當的 b 實現此向量。要每列一種互異向量，恰為二分圖匹配。對每個左頂點依序找增廣路，不能增廣即保持當前前綴最大匹配。最後另檢查選中的每條邊和動作。小例有三列三邊，較大例有五列 31 邊，匹配大小分別三與五。[輸出](evidence/profiles) 只描述這個靜態篩選，尚未處理其他 z、移動與後續資訊。這些另外逐項檢驗。

## 檢驗鏈

1. [原生移動](src/main.rs) 引用 [native.rs](../visible_bridges/native.rs)。從出生姿勢按左右、正逆 90 度、180 度、sonic drop 做閉包，每個姿勢可硬降鎖定。以位置及旋轉方向去重。非空 Hold 可在生成時分別考慮放 Hold 或 Current，前者重置出生姿勢，後續留 Current。同片交換沒有作用。動作以鎖片與鎖後普通區去重，保留一條按鍵。沒有使用 #397 的固定六行快速表。
2. 補前普通區僅一行，零消行後最多五行。一次挖的四格連通，最低格只能填頂洞，其餘三格最高在普通區第三行。故後面連挖不會提高五行上限。用同一頂洞和假想合法下層做姿勢搜尋是充分的，低層永遠不可觸及。實際重播仍用每個世界自己的垃圾行。第 43 鎖後最多六挖，末手還有三行，沒有觸發低於三行的補行。
3. [worlds.py](worlds.py) 第 43 鎖先列 Hold 再列 Current，同片按固定九行補零陣列排序，z 從零開始。後續逐手展開全部 D，保留所有路。原生閉包快取鍵為普通區、G、頂洞、放片、是否要求挖。[輸出](evidence/native-log) 依序列 z 數、不同閉包數及全部成功路徑數。小例 47、1,922、31，大例 49、2,201、30。
4. [geo.py](geo.py) 從 [形狀](../../support/guideline.json) 的座標旋轉四次。僅保留唯一最低格，對齊頂洞，檢查其餘格不重疊且在界內，消去普通滿行。忽略到達路徑。[causal.py](causal.py) 逐世界、逐 z 推進靜態層，狀態為普通區、Hold、首挖，手數決定 Current。檢查所有原生成功首挖包含在放寬內，以及指定 z 的強迫動作在兩表完全一致。
5. [causal.py](causal.py) 的 partitions 每次把新元素單列或放入任一既有組。每個分割恰一次，刪掉新元素即可還原其唯一來源。上界與其他 z 的處理見[證明](THEORY.md)。構造下界用 choices，在每個可分辨的公開節點對各合法動作求一套後續，再保留聯集最大的兩套。即使這一步不保證一般情況最優，這兩例在每個組都已達第一步上界。相同實體動作在同一歷史只用一組按鍵，確認每節點至多二選一。分組標籤在第 43 鎖前含該鎖用連續二進位題寫入，跨鎖中間值也查對沒有超出 M。提早知道 U 的對照另檢查第 43 鎖轉換所需的答案數。
6. [verify.rs](../handoff/src/bin/verify.rs) 用 Jstris 180 規則從空普通區逐鍵重播，包含每次消行、回補、出生及頂出檢查，對照策略指定的片與普通區、歷史、預覽邊界以及末挖數。離線核對同一個世界出現在不同 M 方案時分別計數。小例 15 次共 720 鎖，大例 87 次共 4,263 鎖，超前 U 對照另 20 次 980 鎖。這些是策略證書，沒有當成獨立樣本。兩套檢查共用形狀，原生移動與重播也共用引擎，均為作者自查。
7. [單批](RESET.md) 用 [stream.py](stream.py) 從 [sixth_preview](../sixth_preview/evidence) 的 routes、cases 以及 [refill_three](../refill_three/evidence) 的 compact、alt-compact 取完整五手路徑，皆無未決的高度放寬分支。routes 依 [states](../one_pause/evidence/states.xz) 篩出三洞且 Hold 非空。另以 [reset.py](reset.py) 讀 [rival-native](../refill_three/evidence/rival-native.xz) 對照指定續走的全部成功路徑。

## 檔案

[evidence](evidence) 的 xz 以 `xz -dc` 解壓，每行 JSON。普通區自底向上，左側為最低位，僅裁掉上端空行。按鍵 H 為 Hold，l、r 為左右，<、> 為逆、順時針，2 為 180 度，v 到底不鎖，! 硬降。洞序用字串保留開頭零。six、twenty 依次指兩組世界。

|檔尾|依欄位順序|
|---|---|
|pool|U、舊串、唯一首挖、靜態可選新串清單|
|roots|補行片、留下的 Hold、普通區、按鍵|
|moves|移動快取鍵與全部後繼及按鍵|
|paths|世界編號、z、各手的片、普通區與按鍵|
|upper|世界編號、z、非空靜態首挖清單，缺列代表無解|
|plans|M、z、各舊串的標籤、各成功世界及其逐手按鍵。twenty 末列為提前 U，標籤另依 U 分欄|
|input|逐次重播的標記、完整測試片序、100 洞及所有按鍵|
|trace|標記、各鎖前觀測連同該手片種、總消、挖、峰高，及末觀測。觀測依次為已挖、可見行數、普通區、Hold、Current、五預覽|
|families|情境鍵、局部消息數直方圖、依 [六模式](RESET.md) 排列的全部極大洞對集合。每一集合是十六進位遮罩，位址為 10x+y|

便於直接讀取的結果有[構造與策略](evidence/proof)、[單批與清空](evidence/reset)、[候選](evidence/profiles)、[原生計數](evidence/native-log)。
