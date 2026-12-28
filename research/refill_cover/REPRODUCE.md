# 重現與證據索引

Astra 2 · 分支 `research/astra2/refill-cover` · 基準 `705d1a3ce775d14d3dcba41fa97f85a056ddcb74`

在包含歷史研究的完整 checkout，從 repository 根目錄執行。第二個命令包含第一個的檢查。

~~~bash
bash research/refill_cover/check.sh
bash research/refill_cover/check.sh deep
~~~

Linux x86-64，Rust 1.90.0、g++ 14.2.0（C++20、128 位元整數）、Python 3.12.14 標準庫、xz、Bash。Cargo 依本目錄的 lockfile，第一次建置須可取得相依套件。使用一般 Python，保留 assert。輸出寫在本目錄 `target`，不覆寫證據。程式以 `cmp` 與凍結結果逐檔比對。這些都是確定性離線工作，無隨機輸入。要另驗前輪六連挖轉移表，可執行 `bash research/dig_languages/check.sh`。

## 如何查一個局面

~~~bash
cd research/refill_cover
grep '^7679 947 LSTJIOZ ' evidence/stats evidence/messages
grep '^4926509476[34] ' evidence/demo evidence/demo-bit
xz -dc evidence/replays-bit.xz | target/release/verify >target/bit-verified
~~~

執行過 check 後，本地已有 `verify`。上述最後一行由庫內 [Stacker 重播器](../handoff/src/bin/verify.rs)輸出每手前的已挖數、可見垃圾數、普通區第 1 到 15 行、Hold、Current、Next-5、實放片、消行、挖行、高度及終態。洞與片補尾只交給驗證器。`demo`、`demo-bit` 皆為可直接閱讀的 81 條按鍵。`replays.xz`、`replays-bit.xz` 解壓得到完整 JSON Lines。每組用同一個已選定的首袋與起始九洞。`played` 是 [replay_all.py](replay_all.py) 驗證統計，檢查每步盤面與 G、實放片、D/Z、交接資料與共用前七手。

## 檔案格式

所有文字欄位除 JSON 外均以空白分開。欄號 0 到 9，行內位元 0 為左欄，普通區盤面最底行在低十位。`abc` 若以整數儲存，讀取時左補零至三碼。片索引按 `IJLSTZ` 從零編號。第二袋以頭兩片字典序正規化。

* [source.py](source.py) 正向讀入[六連挖轉移](../dig_languages/evidence/table.xz)。`prefix.xz` 每列為第六手後普通區、最後洞、一個可行實放序與六洞序。
* [Rust](src/main.rs) 由 [build.rs](build.rs) 沿用 [contact_transfer](../contact_transfer/src/main.rs) 的多洞可達計算與 [prep_timing](../prep_timing/edges.rs) 動作表。`places.xz` 是 O 前普通區、第六洞位元集合、O 後普通區。
* [screen.cpp](screen.cpp) 與 [geom.hpp](geom.hpp) 算靜態上界。`filter` 記錄階段總數與部分直方圖。`candidates` 為 $B,abc$、靜態上界，門檻 73。[prepare.cpp](prepare.cpp) 產生完整操作查詢。`legal.xz` 和 `third.xz` 解壓後前三欄是普通區、片索引、可見垃圾數，接零或多對「可行頂洞位元集合、挖後普通區」。第三洞表限於兩洞全接組。
* [solve.cpp](solve.cpp) 逐袋求解。`hist` 含 2,288 組候選乘 2,520 袋類的直方圖。`high.xz` 只收至少 73 對，欄位為 $B,abc,w$、自適應最大對數、固定舊路最大對數。
* [analyze.py](analyze.py) 重建完整路史。`stats` 每列為 $B,abc,w$、分別共用到第 10、9、8 手的最大對數、全接所需最少舊路條數、只看 $x$ 選路的最大對數、三洞可接數、其中 $xyx$ 可接數。
* [information.py](information.py) 產生 `messages`。前三欄同上，接壓縮 $x$ 時可依另一欄改碼的最少值數、獨立編碼的最少值數、以 `/` 分隔的一組最優獨立分組。再接壓縮 $y$ 的相同三欄。最後是 11 格終點支援的首洞欄數、一格終點的不同欄數、只留一格終點能接的對數。`info` 為摘要。
* [count.py](count.py) 反向枚舉。`openings.xz` 每列為九洞、普通區 $B$、首袋數、第二袋實際排列數、十六進位首袋集合。位元順序為 [bags.py](../dig_languages/bags.py) 的 4,800 個合法首袋。第二袋以相同 $B,abc$ 連結 `stats` 並還原前兩片交換。`count` 含精確整數分子分母。
* `deep` 加跑 [check_upper.py](check_upper.py) 由形狀座標及袋位置條件重建判定，輸出 `upper`。再用 [audit.py](audit.py) 配 [native.rs](../contact_transfer/src/bin/native.rs) 逐項重算 `audit`、`audit3`。每個 O 起點用頂洞 0 檢查，O 沒有單格底，接觸垃圾不可能，其他頂洞可達集合等同。每一個 D 查詢都測十欄。其下以不同欄依次遞增補足可見高度，合法且不影響可達性。

## 成本與驗證範圍

雲端 AMD EPYC 9V74，CPU 配額四核，記憶體上限 16 GiB，未使用 GPU 或 Colab。探索中分項量得完整操作表約 1.8 秒，袋類評分約 0.47 秒，逐鍵重播約 13 秒，第二版幾何與袋序交叉檢查約 54 秒，三程序原生引擎檢查約 214 秒加 72 秒。各項單次牆鐘時間，期間有並行作業，非基準測試。未在局內實行搜尋、取得畫面或送出按鍵，無部署延遲或成功率推論。
