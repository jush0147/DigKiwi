
## 單獨重播 V235 並讀取 H116 的回補

下例只需建置重播器與現有證據。第一段讀出真正的 8 → 9。第二段驗 V235 的兩個極大目標，各印一條 JI 見證。輸出末端應為 100 行、剩餘可見垃圾 0。

~~~bash
cargo build --release --locked --bin verify
python3 - <<'PY'
from source import inputs, info, run
from history import events
import json, lzma
x, game = next(p for i,p in enumerate(inputs()) if i==116)
for t in [167,168,169,176]:
    print(t,events(game)[t-1],info(game[t]['observation'])['holes'])
v, root, certificate, table = json.loads(next(lzma.open('evidence/selected.xz')))
assert v == 235
for goal, keep, cuts, (paths, inputs100), solo in certificate[1]:
    replay = run(inputs100)
    assert all(rows[-1][:2] == [100,0] for rows in replay.values())
    print(next(p for p in paths if p[0]=='JI'), replay['JI'][-1][:2])
PY
~~~

## 讀取封存

[evidence](evidence) 的 xz 檔均為逐行 JSON。未壓縮 log 直接可讀。行號、局號、欄號、字序號、條件序號都從 0 起，局號在各來源內計。位置遮罩最低位是欄 0，普通區最底列先寫。字集合為整數，最低位表示該點 words[0]。

* `input`、`v` 分別為歷史與改動，id 為來源名、局號、已鎖手數。cut 是前輪交接表的索引，cross 是還要挖幾行到切點。b、holes、tape、hold 分別是普通區、由上往下的洞、當前加預覽、Hold。seen 是已知袋內尾部。v 的 root 指回 input。
* `input.result`、`v.result` 各列依序為計數、編號表和成功記錄。計數為最大後繼總高、試過的落定後繼數（含重訪）、展開去重集合大小、全部狀態數、動作快取鍵數、成功記錄數。編號表只列見證用到的 [n,d,普通區,Hold]。記錄為 `[[[a,b,e],已用字首],按鍵陣列]`。合計歷史 61,646 筆，改動 149,213 筆。
* `summary`、`vsummary` 依序為限手、最快。每種依序記全知字數、嚴格最大字數、單出口嚴格最大字數、成功出口數、全域極大出口數、相異全域極大遮罩數、只留全域極大出口的嚴格分數、最大單出口全知字數、出現在成功路中的首手數。
* `menus` 兩種口徑同序，無解為 null。有解依序為按最少非挖手數分組的字遮罩、極大目標、全知最小清單、均勻最小清單、跨權重最小清單、逐動作代換後的清單、均勻策略 [首手,各 q 的次手,各字序號的出口]。由 [menus.py](menus.py) 在代換後做組合枚舉，與 [dual.py](dual.py) 從完整表算出來的最小值比較。
* `proofs` 每列 [歷史行號,口徑,證書]，口徑 0 限手、1 最快，只列有解者。`selected` 每列 [改動行號,起點,限手證書,各首手剪前與剪後分數]，只列四個失分案例。這四例所有解均用八手，兩個口徑相同。
* 證書為 [均勻所選目標,各極大目標資料,[跨權重清單,必要條件]]。每個目標的資料為 [目標,單目標清單,必要條件,跨權重見證,需要時另附均勻見證]。見證含 [字,[a,b,e],按鍵] 的陣列及完整開局重播請求（歷史檔可從原局重建，省略後者）。必要條件各記 [目標,出口清單,由 a 查得的 [q,由 b 查得的單字遮罩]]。
* `packing` 每列 [H 或 V,行號,口徑,用來證明跨權重下界的兩兩不交條件序號]。V280 為 null，改用分支核對。
