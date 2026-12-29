# 重現說明

Astra 2 · 分支 `research/astra2/refill-composition`。基準 `5ede8fa6285574de8b5eb3234d95eb5f339f8f93`，程式、輸入參照與預期輸出 `caeeee0f8d4846ba190fcbb0c7e652242a104803`。問題與揭露時序見[總覽](README.md)。這是對一個公開案例的離線精確計算，沒有正式泛化抽樣。

## 操作

完整 checkout 根目錄依需求擇一執行。檔案共用同一個 target，勿同時跑。建議保留 Python 斷言，腳本也會檢查。

~~~bash
bash research/refill_composition/check.sh saved
bash research/refill_composition/check.sh normal
bash research/refill_composition/check.sh deep
~~~

| 模式 | 實作 | 此次熱建置用時 |
|---|---|---:|
| saved | 從保留的實體路徑及 T 遮罩重算全部組合結果 | 約 8 秒 |
| normal | 另由 482 條舊路重算新段，用原生 Stacker 重建到 S 的路徑，逐鍵重播範例 | 約 31 秒 |
| deep | 再對每個閉包呼叫加上逐欄姿勢搜尋，停用最後一手的幾何排除 | 約 128 秒 |

Bash、xz、cmp、Python 3.12.14 標準函式庫。後兩個模式需要 Cargo 及 Rust 1.90.0，初次按鎖檔取得依賴。Linux x86-64，AMD EPYC 9V74，配額 4 CPU、16 GiB。未用 GPU、Colab 或即時服務。想重做上一題的舊路及每個 R、S 的接法，另見[前次重現](../exit_requests/BRIDGE.md)。

## 動作與邊界

沿用 [#205](https://github.com/jush0147/DigKiwi/issues/205) 修正後的幾何。專案 Jstris 180，左右、雙向 90°、180°、到底不鎖、硬降，允許進洞再離開。踢牆取第一個合法位置，任一格均可提供支撐。Hold 回出生姿勢，可在出生時選片。Current 與 Hold 相同時不重複。普通行遮罩自底往上，bit 0 在左。長程至多八手，始終有至少 54 行未挖，無尾局截斷。

相鄰垃圾洞不同。一個相連的四格方塊若進入第二垃圾行的洞，向上、下、左、右的鄰格都被垃圾占據，不能和其他格相連。所以一次最多進入最上方一個洞，低於它的洞不影響可達性。挖洞只會在普通區底下三行內新增格。普通區從一行開始，最多兩手不挖，每手至多升四行。若要超過十行，必須先有直 I 挖洞升到第三行，再有兩個直 I 各升四行。但可用片含初始 Hold 至多兩個 I，故最高十行，加九行垃圾至多十九行。程式另檢查展開前高度與出生，預留普通區十五行。所有按鍵例皆檢查鎖定後與補行後存活。

## 計算層次

1. [build.rs](build.rs)從既有程式引入[姿勢閉包](../contact_transfer/src/main.rs)、[幾何](../prep_timing/edges.rs)、[逐欄比對](../exit_requests/src/main.rs)。[src/main.rs](src/main.rs)從[舊路](../exit_requests/evidence/six.xz)出發。先對 R=2 再對 S 列舉所有及時成功的物理結果。對 T 剩一至三手，能直接挖就寫入對應欄位。也列舉所有尚有預算的不挖動作，取當前動作可行欄與下一狀態可挖欄的交集。不挖時 T 仍是同一洞，僅根據是否消普通行更新垃圾高度。
2. T 的三個遮罩依序為不限制回補、S 之後不增加回補次數、立刻挖。若 S 前沒回補，餘下最多兩次不挖而中途不能挖，第一次補到九行後第二次最多維持九行。故最多一次版本僅在 S 前回補過時才需第二個遮罩。已涵蓋的欄可跳過，僅在限制與不限兩種結果都無法增加時略過分支。立即挖只看當前能挖的動作。最後一手可先檢查有無單格底足能合法放入任一洞，無則必敗。deep 仍會展開所有此類查詢。
3. deep 的 1,020,980 次展開逐一核對十欄合併搜尋和逐欄 BFS，包含最後挖洞的 996,977 次去重查詢。普通第一行覆蓋的所有洞無法被進入，可共用逐欄結果。兩套方法共用專案規則和碰撞資料。normal 只需展開 283,320 次。兩者輸出逐位元相同。
4. [native_check.py](native_check.py)用[原生引擎](../contact_transfer/src/bin/native.rs)從公開根重新搜尋，無舊出口篩選。只在不挖額度用完時以底足必要條件預篩。對 5,867 組盤面、可見行數、頂洞和片種查詢，驗證到舊段及 S 的完整歷史集合相等。沒有用原生引擎重算所有 T 的否定結果。
5. [worlds.py](worlds.py)構造世界及能力遮罩，[boxes.py](boxes.py)、[cover.py](cover.py)求充分條件，[direct.py](direct.py)直接依可見訊號建樹驗證必要性，[frontier.py](frontier.py)求成功計數與成對相容性，[sharp.py](sharp.py)驗證五世界上、下界。等權計數用整數，沒有浮點判定。所有證書與保存結果逐檔比對。
6. [keys.py](keys.py)從根回放[原生 Stacker](../handoff/src/bin/verify.rs)。標記 A、B 分別驗證 756 及 648 條短程成功含其中的長程成功。另有共同案例兩條、各自可行兩條、五世界案例五條，共 1,413 條，9,613 鎖。相同策略、過去按鍵及可見訊號時下一串按鍵必須相同。未成功的世界可以沿相同策略做至不再有計分路徑，此後任意合法延伸。重播器的 start 使用普通區補零至九行、可見垃圾三行、相對挖數零、Hold L。後補洞位與片只供引擎運作，不會被用作選擇訊號。這些是從中盤起算的合成重播。

## 檔案

`evidence` 中壓縮檔用 `xz -dc`。`data.xz` 每行 JSON 為出口、S 欄遮罩、到 S 的完整路徑、12 組 T 的三個遮罩。每鎖依序是片、是否挖、普通行、可見垃圾、Hold。字序為 JOSZ 取相異二字的字典序。T 遮罩讀取時要排除 T=S。`keys.xz` 每行是含按鍵及引擎填充的重播輸入。[重播摘要](evidence/replay) · [原生搜尋](evidence/native_result)。

模式 0、1、2 依次為照規則、最多一次回補、立即挖的短長聯合目標。3 只算短程。4、5、6 對應 0、1、2 僅給長程分。`certN.xz` 每列依序是條款的出口清單、首手代表、U 序號、該 U 的 27 個遮罩、另一個 U 序號及其遮罩。座標按 V 再 S 排序，低十位是長程，高十位是短程。`smallN` 是逐條縮減後的具體要求。縮減依探索時挑選的固定次序嘗試移除要求，沒有逐條聲稱最小。

[條款及最小解](evidence/summary) · [決策樹](evidence/direct) · [等權及回補](evidence/frontier) · [新增的世界對](evidence/pairs) · [65 條](evidence/requirements.json) · [38 組測試](evidence/suite.json) · [五世界下界](evidence/sharp)。
