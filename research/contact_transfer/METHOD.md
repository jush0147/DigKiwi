# 重現與證據索引

Astra 2 · [總覽](README.md) · [研究紀錄](LOG.md)

在含本目錄的完整 checkout 中從 repository 根執行。需 Rust、Cargo、Python 3.10+ 與 xz。Python 只用標準庫，保持 assert 開啟。首次 Cargo 需有鎖定依賴或可下載。

~~~bash
bash research/contact_transfer/check.sh
~~~

程式把工作檔寫入本目錄的 target，與 evidence 解壓內容逐位元組比較。成功末行為 `All contact and two-hole checks match.`。也可單獨檢查最短反例集。

~~~bash
cd research/contact_transfer
cargo build --release --locked
python3 examples.py
cmp evidence/examples target/examples
echo '[[523,575,775,487,2,7,3,3],9,"J"]' | target/release/contact-transfer witness 6
~~~

末行輸出每個後繼的挖洞旗標、普通區、一路按鍵、以及首次進洞就鎖的按鍵，末欄 null 表示後者不可達。

## 資料是如何選的

基準 `b7e809ebf0b8c14a1a10244579b31e8976185632`。沒有新盲測。每筆普通區 B 由下到上，去頂端零，保留中間空行。G 是可見垃圾行數。列出的數量保留重複，標籤與索引從零算。[產生器](cases.py) 固定順序如下。

| 組 | 筆 | 來源 |
|---|---:|---|
| R | 606 | [前輪 224 局的起點](../moving_seam/METHOD.md)，從 [input](../moving_seam/evidence/input.xz) 讀入。G 為 3、4、5，H≤2 |
| F | 474 | [input.graph](../moving_seam/evidence/input.graph.xz) 每根取有正值末段標記且 n−d=2 的首末節點，若只有一個取一次。此處恰好 d 等於該根初始 G。選取用到前輪後續解答，有成功偏差 |
| S | 1,023 | 單一普通列所有非滿遮罩，含空盤。G=9 |
| D | 100 | 底兩列各一格的有序組合。G=3 |
| A | 600 | Python Random(17061)，高 2…10，遮罩由均勻整數與 AND、OR 混合，G=9。可有懸空格 |

每筆用 `IJLOSTZ` 順序對第一片展開七次。每次同時問十種假想頂洞，再用七種第二片和九種第二洞。不假設所有片對、洞位與原歷史相容。R、F 共用歷史，沒有當獨立試驗。表不含對局勝率或來源機率的估計。

## 如何交叉檢查

1. [build.rs](build.rs) 讀舊 [edges.rs](../prep_timing/edges.rs) 六處高度 9 改為 15，僅生成於建置目錄。新 [Rust](src/main.rs) 的集合傳遞和逐洞 BFS 各寫一遍。逐洞版本用既有 ok、apply、drop。兩者共用格形、踢牆表及落鎖壓行函式。audit 對 196,210 個第一手查詢，在兩個規則版本下分別比對所有可達姿勢及全部落鎖，含空集。合成高盤面上的 P 為幾何落鎖，沒有聲稱躲過頂出或補行後出生。
2. [native.py](native.py) 另用 [原生 Stacker](src/bin/native.rs) 從 R 的實際完整可見垃圾和七種第一片出發，分兩種版本各跑一次。用 (y,x,方向模四) 去重，每個姿勢實際硬降一次，逐一呼叫六種其他輸入。首次進洞版由引擎座標判斷，遇洞仍試硬降，只停後續輸入。全部 8,484 張表、196,557 個後繼逐集合吻合。原生版會篩頂出與 deadline，這些矮起點不觸及。它沒有重跑其餘所有合成盤的 P。
3. 第二手的全表用相同集合演算法，沒有對所有第二手另跑原生枚舉。[study.py](study.py) 從 JSON 另轉格形，檢查各欄靜態和直落關係、T 全形性、各個直落包含關係、最少覆蓋數。Rust 另以垂直通道位置遮罩檢查直落。單手最高增加四行，下一個 D 後普通區不高於 max(3,H)，兩次查詢容量皆足。
4. [examples.py](examples.py) 對指定反例的第一手與需要的全部第二手另跑逐洞和原生版，逐案列入 O 的檢查，兩者核對全部 D 出口。其他深層洞循環補上，不影響單手碰撞。[replay.py](../multi_return/replay.py) 的 pad、run 加上 [原生重播入口](../handoff/src/bin/verify.rs) 則按完整洞序與袋序從開局逐鍵執行，核對每手、消行、進度、Hold、補回與目標盤面。對玩家只需可見前綴。三出口與 T 轉向例每個成功配對重播一次，兩個離洞例各一條，另三個靜態例各一條，合計 30 條。完整重播不是對失敗分支的證明。原生引擎與標量、集合實作共用同一份規則資料，並非獨立審查。

## 事後壓力測試與構造

主表沒有 J、L 的挖洞出口損失，故另挑容易讓兩個 J 形狀都成立的分布。[stress.py](stress.py) 用 Random(8071) 生 120,000 筆，高 2…7，G=9，清空指定 x 的兩形所需格，**每筆仍檢查十欄**。共找到 97 個漏掉的 J 挖後盤面，全部是橫形。每一例再用逐洞與原生閉包核對。這不是對任意 J 的上界，也不推出所有漏解都必為橫形。

從第 70,808 筆（零起算）取 x=2，依高到低、左到右嘗試刪格，保留仍能漏解的更小障礙集。得到 [0,18,64,10]。五格的 32 個子集裡僅全集仍漏解。這只證明此構造對刪格極小，未證全域格數最少。它是懸空的合成例。

為排除不可達地形的疑慮，另搭 [J 開局](CONTACT.md)。以兩袋交界的兩顆 L 做左右支撐，第一袋 I 暫存到第二袋，換出蓋橫屋頂。多餘片在左側三欄排列，選可在 J 橫形之後接 I 的例子。左右對換後另驗 L。T 的兩例則從先挖再補的兩手前綴中挑出。這些是按結果挑出的存在證書，未對選例程序或搜尋空間作頻率或最短性主張。

## 輸出格式

除 counts.json 外均為一行一筆 JSON。xz 檔先以 `xz -dc` 讀取。遮罩第 j 位總指左起第 j 欄。

| 檔 | 每筆內容 |
|---|---|
| [cases](evidence/cases.xz) | [標籤,B,G]，其後兩檔依此順序每筆各七行 |
| [results](evidence/results.xz) | [完整展開統計, [[D,B′,完整遮罩,首次遮罩],…]]。pose、batch、copies 即 U、A、C。app 為落鎖鍵數，singles 為其中單位遮罩數。turns、forks 如[計數說明](MASKS.md)，blocked 為尚有位未能旋轉的批次操作數 |
| [two](evidence/two.xz) | 每個 D 出口 [B′,完整,首次,直落,七個完整第二洞遮罩,七個直落第二洞遮罩]。使用時依 x 去掉第二洞的 x 位 |
| [native](evidence/native.xz) | [[R 編號,片,是否限首次],引擎後繼] |
| [counts](evidence/counts.json) | 各組與合計，外加全部形狀。省略的計數為零 |
| [exceptions](evidence/exceptions) | [標籤,p,x,q,k,漏解 y 遮罩,各出口完整、首次、第二手限直落的遮罩陣列,各 B′]。首次陣列是只限制第一手 |
| [examples](evidence/examples) | 選例、格位、局部按鍵與從開局重播。trace 的 ! 列為鎖定前最終格位，first 為首次版按鍵或 null。seconds 依 y 列出 I 的所有後繼，空陣列表示該 y 無解。單手例不查第二手 |
| [stress](evidence/stress) · [subsets](evidence/subsets) | 漏解的 [編號,B,埋設欄,實際欄,兩出口與按鍵] 及選例所有子集 [子集位元,B,各出口與按鍵]。其餘板由固定產生器全量重算 |
