# 驗證與重現

Astra 2 · [命題](PROOF.md) · [資訊與保證](INFORMATION.md) · [探索紀錄](LOG.md)

從成果 Issue 的完整提交取出倉庫。Linux、Rust 1.90.0、Python 3.12.14 標準庫，另用 Bash、GNU coreutils、xz。重做候選掃描才需要 g++ 14.2（C++20）。第一次 cargo build 要能取得鎖定依賴或已有快取。開啟 Python 斷言，兩個腳本依序執行，預留 1 GiB。

~~~bash
cd research/sharp_bound
bash check.sh
bash scan.sh
~~~

[check.sh](check.sh) 直接檢查兩個構造和定理所列的計算結果，無需重找候選。[scan.sh](scan.sh) 重做找到例子的兩次完整網格搜尋。腳本以 cmp 核對已發表的原始資料和摘要。若只核對幾何不可能性，可在此目錄執行以下指令，四舊洞六條剩餘路徑還需後續動作檢查。

~~~bash
mkdir -p target
python3 upper.py >target/upper
cmp upper.txt target/upper
cmp six.jsonl target/six
~~~

## 構造的驗證鏈

1. [origins.py](origins.py) 從 [#93](../visible_bridges/fresh.xz) 與 [#100](../prep_timing/fresh.xz) 提取指定開局的按鍵、袋序和垃圾洞，保留已消耗的部分，重建 [origin.json](origin.json)。actions 到 a 前為止，pieces 從第一顆到 q，holes 從第一行到 y。普通區數字由下向上，每行最低位在左。各案例固定 a 後可見的局面，沒有估計該開局會由特定玩家自然產生的比例。
2. [upper.py](upper.py) 使用[獨立 Python 幾何枚舉](../double_return/ceiling.py)，不使用 Rust 求解器的落點或剪枝。輸出 [upper.txt](upper.txt) 包含每層的深度、片種、狀態數與挖行數集合。星號允許任選。四舊洞先鋪時 [six.jsonl](six.jsonl) 每步依次為普通區、實下片、後繼、當前頂洞、是否挖。
3. [certify.py](certify.py) 調用[上輪求解器](../second_hole/src/main.rs)，從動作前綴重建[完整確定性前沿](../second_hole/frontier.py)。drop 只允許直落，free 只要求有支撐，lazy 是直落加必要時的旋轉閉包，force 每步查閉包，raw 拿掉阻擋剪枝，native 在實際高度調用原引擎。後四者要求成功標記逐項相同。[cert.txt](cert.txt) 的 calls 是移動快取鍵數，rows 是成功前綴與揭露標記數。drop 再要求 D、P 各有一段固定長 g−2 的共同回應，對所有指定後續皆有合法解。
4. [原引擎找鍵器](../second_hole/src/bin/replay.rs) 從 a 之前重建成功按鍵，另由[本輪重播器](src/main.rs) 從只有九行垃圾的初始 100L 狀態，檢查每次操作、預覽、Hold、補行、deadline、頂出、後繼與期限。驗證器才持有完整測試序列。每個策略固定前 g−2 個回應，之後可見整段相關字串。y 以下循環補相鄰不同的欄，未使用的袋尾以剩下的片種排序補齊。另對六條幾何路徑，以原始 Stacker 的[動作閉包](../visible_bridges/native.rs)查核挖洞步驟，連先前的 P 一律當作可達。[重播摘要](replay.txt) 的落鎖次數包含重複的開局前綴。
5. [routes.xz](routes.xz) 解壓為 493 行 JSON。每行為候選編號、首手類別、x、y、以 q 起頭的抽片字、逐手紀錄。每步為實下片、按鍵、頂洞、消行數、是否挖垃圾、補行後垃圾行數、Hold、普通區。H 換片，l/r 左右，&lt; 與 &gt; 逆順轉，2 轉 180，v 降到底，! 落鎖。每條以 a 開始。若只要查看兩組的首條先鋪成功例，執行 `xz -dc routes.xz | sed -n '43p;289p'`。
6. [signals.py](signals.py) 核對字串覆蓋集並求不同揭露下的前沿，[signals.txt](signals.txt) 為結果。[guards.py](guards.py) 用與上輪相同順序重建根，讀取公開成功表，獨立核對保證集合。[guards.txt](guards.txt) 每行為根索引、g、保 X 的 b,x 數、保 Y 的 b,x,y 數，末兩行為總數。

## 如何找到極值局面

兩組都是目的性篩選，候選索引只在各自網格中有意義。每次先快速試直落，再用完整動作模型確認候選。負篩選不能排除其他合法極值例。最終證明不依賴掃描器找齊所有解。

* [search.py](search.py) 的 grid5 從 [#183 的第 1536 根](base.json) 出發。四個指定洞串、[上輪雙改表](../second_hole/two.txt)中比值大於 15 的代表串、七種舊洞搭配部分內欄新洞，依序去重得 203 串。每串配 720 種袋尾順序。[screen.cpp](screen.cpp) 以 90 位普通區枚舉有支撐的直落，若頂洞欄上方有遮擋，直落前所有遮擋行都須先用 P 補滿。依 b、c、d 的資訊時序逐層聚合 X 優先和 Y 優先。每一分量至多 210，以 256 為進位。[grid5.xz](grid5.xz) 每行為編號、先保 X 的 u,v、先保 Y 的 u,v。[23 個直落命中](grid5.txt) 經完整動作重算剩 17 個，含本文 81024。其餘六個先保 X 時還能保 60 種 Y。
* grid4 對已看過的根 119、345、1133，固定第一、第二舊洞，第三、第四舊洞各 9 種，袋尾 720 種排列，共 174,960 個輸入。[four.cpp](four.cpp) 共用直落幾何，合併掃 x,y。可保全部 X 的 b 稱為 strong，由 r=O 判定。其他 b 若要在 r≠O 時保全部 Y，需在每個 r≠O 下保 s=O 的 Y。此時第七手必須用 r 挖 x（若不使用 r，則 r=O 也可達 X），第八手必須用留在 Hold 的片挖 y。程式枚舉六手後恰挖四行的狀態，將這兩個條件化為片種遮罩及 y 欄集合。若第四行較早挖完，對每個 x 分別續算。只要曾有早到 X 的路，該 b 已是 strong。
* [grid4.xz](grid4.xz) 列出弱 b 能在六種非 O 的 r 全保 X 且至少五種保 s=O 的 Y 的候選。每行為編號、a 後 Hold 加六顆已知片、舊洞加 x,y、是否另有 strong、最佳覆蓋種數。缺行表示沒有通過，輸入可由 grid4 生成。1,729 行中三行兼有 strong 且覆蓋數六，[完整重算](grid4.txt)中兩行達極值，選 116178。另一行先保 X 仍可保 30 種 Y。兩個網格的 txt 依序記編號、來源根、片帶、洞串、直落前沿、完整前沿與末行總數。
