# Sol P1 跨分支證書核查

**一個舊案的區間已閉合。** 13762741001 在八鎖內清完原六列，固定原首手的最佳合法成功率為 8/20，允許改首手為 13/20。差 5/20。這是指定有限入口、理想均勻袋的結果。沒有改引擎，沒有計算持續補行片段或正式 100L 成功率。

## 固定版本及範圍

已讀 [Neon 1277749](https://github.com/jush0147/DigKiwi/blob/127774994b92e74cb13a6cf46e7187d7dbddc7d3/research/p1_contract/NEON_P1_CONTRACT_AND_AUDIT.md)、[Astra 08571af](https://github.com/jush0147/DigKiwi/blob/08571af688972fe628c7586aa980dc2104e97715/research/nine/p1/README.md)、[Sol 5d54654](https://github.com/jush0147/DigKiwi/blob/5d54654e3bb0908e1baf78297bfe09ddadd5831d/research/sol_p1/REPORT.md)。[事前範圍](PLAN.md)於 70f8f97。追加 42 世界舊案作防止誤算的回歸測試。[介面回覆](CONTRACT.md)先在 0300eee 發布。三方 guideline 及 ruleset 位元相同，Astra 與 Neon 的 Stacker 相同。Sol 多了研究用補行停止、重抽工具及測試。[固定輸入雜湊](data/inputs.json)包含 Astra 宣告的八個檔案。

Neon 固定快照在隔離目錄原樣編譯，沒有併入 Sol。先以 Astra 一正一負測介面，再跑 82 筆。這些都是固定片序，非空 Hold 每鎖消耗一個來源。以下查詢的 r_true、w_true 只代表有限查詢內的剩餘行與準備手，沒有真實 100L 預算。先消耗指定首手才送出子問題，只有 Sol 自由七世界直接從入口送出。

|入口及首手|事件|Neon FOUND|Neon UNSAT|已重播相容下界|合法上界|
|---|---:|---:|---:|---:|---:|
|Astra 19，28|14|7|7|7/14|7/14|
|Astra 19，40|14|12|2|12/14|12/14|
|Sol 13718432007，原手|7|2|5|2/7|2/7|
|同題，自由|7|4|3|4/7|4/7|
|Sol 13762741001，原手|20|8|12|8/20|8/20|
|同題，修復首手|20|13|7|13/20|13/20|

[請求](data/requests.jsonl) · [逐世界回覆](data/neon.jsonl) · [Sol 負證](data/negative.jsonl) · [相容性及界限](data/bounds.json)

**怎麼由世界得到政策。** 固定同一公開歷史、首手限制及均勻支援。對一個特定世界，完備放寬集合搜空才可排除。這裡每個未排除事件都保留在上界，只有相容政策真正成功事件才計入下界。相同觀測的替代動作取最大覆蓋，已分歧觀測的互斥質量才相加。[join.py](join.py) 另對 Neon 已存按鍵做相容子集選擇。已存路線衝突本身不能證明不存在其他相容解。表中上下界恰好閉合，沒有一般等價保證。

### Astra 第 19 題

由 19-M.gz 的初盤及五手按鍵重建每一步盤面、公開來源 ISOTLZJZTOJL、預覽、Hold 與殘袋。第 4 鎖空 Hold 額外消耗一個來源。第 6 鎖前為 J／Hold Z／ZTOJL，僅餘 IS。逐條核對兩個政策各 14 個等重事件，含所有失敗葉。動作依鎖序及已揭露字串查表，根不能依 IS／SI 改動。第一揭露已能推知袋末順序，第三次揭露才看到下袋首片。19 條成功葉逐鍵重播，低盤下核對每葉其餘六種出生片均在堆疊上方。九條後備葉走前三手，之後保留原 Nine Deep M fallback，沒有執行或給分。負證從第一手後便允許任意續法，故不依賴後備執行結果。[正葉與交回盤面](data/astra.json)

九個負事件均獨立排除，兩個純幾何即足，七個需限制物理。這支持 Astra 兩固定首手的 5/14 嚴格差距，未證 40 在全部首手中最優。沒有重跑 Nine 排名干預，也沒有把 18 次樣本當母體。

### Sol 13762741001

原幾何界保留了固定原手 LT 與修復首手 SL 兩個未決事件。兩者現在各由 Neon 與 Sol 的逐格放寬排除。舊相容政策已分別覆蓋其餘八、十三個可能成功事件。還須排除第三種首手更好。重算 51 個幾何首放，只有一個上界高於 13。它是 Hold 後放 J，位元遮罩與修復按鍵的實際結果一致，且未消行。同盤、同 Hold、同揭露下已有上述上界，故自由最優也為 13/20。原全成功 gate 仍會拒收。舊資料不覆寫，沿用[原條件樹](../sol_p1/data/recovered.json)及未覆蓋事件直接 HD 至期限的 fallback。

### 防止把情境成功率當政策成功率

[追加對照](data/control.json)使用舊 13718432008。Neon 42/42 都 FOUND，逐鍵重播相符，最多 40 條可由同一相容子集執行。另用 Sol 原上界逐一比較 70 個首放，在第二手依第一揭露取最好的覆蓋，合法上界為 40/42。舊政策也達到此值。這個 2/42 差距有獨立上界支持。[輸入](data/control_in.jsonl)與[回覆](data/control_out.jsonl)

## 負證與測試的有效域

[negative.py](negative.py) 以完整低盤、相鄰不同單洞、非空 Hold、無補行、空 deadline、有效已知片序為前提。僅使用本批經檢查的入口。max(盤高,g+3)+4×(期限−g) ≤ 20，故無需利用頂部丟格。每鎖至多挖一列。從所有有支撐幾何落點往下遞迴，只有仍可能成功的後繼才倒查該邊的可達性。記憶鍵包含整盤、剩餘垃圾、Hold、深度，固定片序逐查詢隔離。

空中搜尋從起點上界 min(18,盤高+1) 及其下一列所有合法姿態起步。出生原點為 17 或 18，若從更高處回來，單步最多下降兩列，必穿過這兩層。允許左右、單格下降、兩種 90° 與 180°，依踢牆順序。額外允許的空中姿態、忽略時序與頂出只會放寬集合。瞬降可分解為單格下降。只採信搜空方向，找到路線或逾時均不作負證。此為 Sol 獨立演算法，與其他工具共用靜態物理定義，尚無官方客戶端認證。

36 筆負例全部與 Neon 相符，46 筆 FOUND 均由 Sol 重播且未被負證器排除。另通過提前讀取下袋首片的反例測試與條件分組測試。[測試](test_exchange.py) · [重現紀錄](data/reproduction.log)

## 重現與下階段

在含三個固定 Git 物件的 Sol 工作目錄根部執行。無需 checkout 或 merge 其他分支。若只有封存的 Neon 結果，可省略編譯並直接 bash reproduce.sh。重跑會更新時間欄位。

```bash
set -eo pipefail
tmp=$(mktemp -d)
git archive 127774994b92e74cb13a6cf46e7187d7dbddc7d3 Cargo.toml Cargo.lock block-stacker blockfish-engine blockfish-client support blockfish.proto | tar x -C "$tmp"
(cd "$tmp" && cargo build --offline --locked --release -j2 -p blockfish --features block-stacker --example wp_p1_contract_audit)
cd research/sol_exchange
sha256sum -c SHA256SUMS
bash reproduce.sh "$tmp/target/release/examples/wp_p1_contract_audit"
```

[編譯](data/build_time.txt) 85.507 CPU 秒，完整重跑 19.652 CPU 秒，含兩筆介面試跑及 42 筆追加對照。另首次開發的已計時搜尋、重播與測試約 18.83 CPU 秒。本輪已計時約 124 CPU 秒，未計 Git、臨時查表、編輯及零散啟動。完整重跑時 Neon 82 筆 thread CPU 3.889 秒，該程序峰值 RSS 20,612 KiB，獨立負證單筆以 19 CPU 秒中斷。這不代表線上部署成本。

遠端最後核對 Neon 仍在 1277749，沒有唯一自然入口清單。Sol 新來源使用數為零，未另開發或拆分來源。等待 Neon 先凍結來源、造局政策、入口與開發驗證切分，再取少量開發入口。以上均為事後舊例，P1 自然入口關卡未完成，未進 P2。
