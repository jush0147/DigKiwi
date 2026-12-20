# Windows 100L 的 Combo 停損

在 DigKiwi.cmd 勾選「Bound 停損」並輸入整局顆數上限即可。所有策略使用同一個判定器。設定 159 代表允許第 159 鎖完成。未勾選時不呼叫 Combo，也不更改策略、重開規則或「達標即停」的設定。

本次從 [研究版 aec483eb](https://github.com/jush0147/DigKiwi/tree/aec483eb/research/bag_cap) 移植兩個判定器，依據[涵蓋性證明](https://github.com/jush0147/DigKiwi/blob/aec483eb/research/bag_cap/PROOF_zh_TW.md)及 [Neon 的獨立審查](https://github.com/jush0147/DigKiwi/blob/5e4c425e/research/bag_cap/INDEPENDENT_REVIEW_zh_TW.md)。部署分支不需要載入研究資料或 Python。

## 何時可以停

判定在新方塊出生、尚可使用 Hold 時執行。必須是七袋、相鄰洞不同的單洞垃圾、從底部補行且垃圾高度最多九列。控制器逐次核對可見盤面、Hold 及抽片歷史。引擎只收到原來的七個觀測欄位。觀測不合法時沿用錯誤處理，不簽發停損證書。

1. 設還能鎖 B 顆、要挖 R 行。含 Hold 最多接觸 B+1 個來源。用餘袋非 O 優先得到最大非 O 數 N。若 U = min(B,N) 小於 R，沿用非 O 停損。只有 U − R 為 0、1、2 才執行 Combo。
2. 分開維護 B − R 與 N − R。準備手耗一鎖，非 O 準備手還耗一顆非 O。若抽到原可留在預算外的 O，才補扣一份非 O 供應。保留未截斷的 N，避免誤扣最後可留在 Hold 的片。
3. 只追蹤可見垃圾上方最底十一列。補行後這些列仍在二十列範圍內。普通行清除會縮短已知範圍。未知抽片逐袋無放回展開，挖完目前可見洞後不再限制未揭露洞。
4. [Fragments](../blockfish-engine/src/decision/combo/fragments.rs) 放寬準備手的垂直位置，按需要用同一方向與水平位置的切片覆蓋缺格。若未證明無解，再由 [Bag](../blockfish-engine/src/decision/combo.rs) 從原盤面搜尋全部可支撐幾何落點，允許不可達走法。兩次搜尋都涵蓋真實成功路徑。任一搜尋完整排除所有分支即可停。
5. 兩次各限 8,192 個工作節點、最多 14 鎖。達到上限、投影資訊不足、準備手暫存不足，都不構成無解。兩次都沒證明時照常選招。唯讀形狀與切片表在首次需要時建立，搜尋狀態只屬於本次呼叫。

## 停損與重開紀錄

若證明不可能清掉 R 行，整數上界可安全收緊到 R−1。保留所有既有的嚴格檢查，只有 `upper < remaining` 才接受停損。原供應不足仍用舊格式。下例剩 40 行，非 O 供應上界 40，Combo 排除全清後上界為 39。

```json
{"action":"stop","upper":39,"combo":{"target":159,"supply_upper":40}}
```

Session 及批次重開邏輯都會核對 Combo 的目標、上界及餘額。Canvas 重新確認同一盤面後才回報結果。停損當手不會送出方塊操作。兩種原因都記為 `status=bound`，Combo 的 decision 與 game 另存 `combo`。統計中的 Combo 為 Bound 子集，沒有重複計局。舊紀錄仍可顯示。模擬器的 `upper_161` 保留原本非 O 診斷值，實際停損看 decision。

## Windows 離線驗證

* 透過正式 Rust 判定器重跑 Neon 的 26 筆構造觀測及 350 條合成軌跡，共 879 筆可行觀測，沒有誤停。動態目標掃描 12 項通過。這些測試可找實作偏差，安全性依據仍是規則與涵蓋性證明。
* 對照研究版的首停點。公開 132 局各測 159、161、166，加上每局以自身完成顆數為目標，另有 Neon 修正版 900 局各測 159、161，以及本機 1,696 局前綴各測 159、161、166。共 7,416 組符合。私人前綴沒有上傳。未進行新版線上挑戰或測量實際時段吞吐量。
* 開啟 Bound 159 的 Flux 成功回放保留 159 顆、729 鍵。離線 Chrome 的兩局原生 Combo 停損只收到一次 F4，無方塊輸入。急停、失焦、取消待執行操作及一般供應停損沿用原有保護。

以下命令在 Windows 儲存庫根目錄執行。第一行負責建置及測試。兩局示範只使用本機模擬器，最後一筆 observation 對應的 decision 含 Combo 資料。

```powershell
.\deploy\build.ps1
node deploy/verify-legacy.mjs
node deploy/verify-v2.mjs
.\target\release\digkiwi-play.exe --strategy wide_v2 --seed 12156953420883861284 --trace --bound 159 | Select-Object -Last 2
.\target\release\digkiwi-play.exe --strategy convert --seed 8927141098130747419 --trace --bound 166 | Select-Object -Last 2
```

V2 Wide 範例應停在第 114 鎖後，剩 40 行，回報上界 39。Convert 範例應停在第 161 鎖後，剩 3 行，回報上界 2。
