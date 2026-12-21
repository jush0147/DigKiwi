# 重現與欄位

Astra 2 · [主文](README.md) · [登記與耗時](LOG.md)

在成果提交的 `research/rank_frontier` 執行。使用 Linux x86-64-v3、g++ 14.2 含 OpenMP、Rust 1.90、Python 3.12、xz。Rust 依本樹的 block-stacker 及 Cargo.lock，首次建置需取得鎖定的 crates。保留 C++ 和 Python 斷言。各腳本共用 target，依序執行。

~~~bash
mkdir -p target
python3 score.py trial.xz target/recheck
cmp trial.json target/recheck.json
cmp trial.csv target/recheck.csv
bash all.sh >target/all.txt
cmp all.txt target/all.txt
bash interval.sh >target/interval.txt
cmp interval.txt target/interval.txt
bash slack.sh >target/slack.txt
cmp slack.csv target/slack.csv
cmp slack.txt target/slack.txt
bash project.sh
cmp summary.txt target/summary.txt
cmp witness.txt target/witness.txt
xz -dc project.csv.xz | cmp - target/project.csv
FLAGS=-DVERIFY bash probe.sh 60 12316 >target/audit.txt
cmp audit.txt target/audit.txt
FLAGS=-DVERIFY bash probe.sh 12 0 3380 3100 8316 12316 12300 >target/devcheck.txt
cmp devcheck.txt target/devcheck.txt
python3 run.py
~~~

最後一行讀取 [seeds.txt](seeds.txt) 完整重跑，逐筆比對 [trial.xz](trial.xz)，僅忽略每個 A 行末兩個計時值。重跑結果在 target。`python3 run.py --dev` 為開發號 1–12。`draw.py` 是凍結後抽樣的一次性程式，重現不需重抽。

## 三組驗證資料

1. [正式逐手](trial.xz) 由 [roll.rs](roll.rs) 在規則庫核對來源、Hold、旋轉、水平移動、幽靈落點、硬降、消行與存活。評估端取得隱藏來源供驗證，[決策介面](plan.cpp) 只收盤面、可見洞、Current 和五顆預覽、Hold、臂代碼。每局清空。另以 [score.py](score.py) 及 [Python 重播](../overlap/check.py) 從絕對座標和旋轉表重建所有合法盤面與補行，核對格數、計數恆等式及各臂同軌。[all.cpp](all.cpp) 用同一組觀測重跑 F 和 `transfer<false>`，後者不重用且分數上限為 INF，檢查每層完整有序束。終點與末層均只選一名。兩者仍共用落點函式與估值。
2. [#78 A](../rolling_graph/trial.xz) 作舊資料。`probe.sh` 前 60 局用 F 逐層對 #73 T，比較首二手、工作量、讀洞深度、分數、位圖、高度、Hold、進度與路徑。VERIFY 逐一實算進入欄高向量檢查的每個啟用落點，核對合法者的支撐、高度、分差及下界，重查會重計，未進入細算的粗界排除不計。[前 12 局](devcheck.txt) 另查其他版本。其中 3100 使用相對線 −200，在現有整片界一律觸發延後，與 Q 同效果。`project.sh` 與 `slack.sh` 使用全部 320 局，分別查補滿後的排名和已知截止下的分差區間。舊檔事件以相鄰觀測從不足九行回九行判定，這批規則只有零消行能引起這種跳轉。逐事件對照舊 [prefix.csv](../rolling_graph/prefix.csv)。
3. [獨立靜態枚舉](interval.cpp) 覆蓋任意高至多二的無滿行位圖、十洞及所有相異直降方向和位置。枚舉與端點比較分開，使用原始落點核心核算。結果為 [interval.txt](interval.txt)。靜態盤面不必由開局可達。

## 正式檔格式

trial.xz 為壓縮文字。S 行含來源號碼、327 顆片及 100 個洞。其後每臂一個 A 行，含代號、鎖數、挖數、真補滿後首次決策合計 CPU 奈秒、全局決策 CPU 奈秒。逐鎖欄位如下。

~~~text
g hold board cmd backup work read actual fresh parents newnodes deferred same_step later exceptions patches repriced emitted second_pass fin buckets sent sorted kept wait opened late lines dig
~~~

* g 是可見行數。Hold 按 IJLOSTZ- 自零編號。board 是十六進位普通區，低十位是底行。命令是先 Hold 與否乘 40，加旋轉碼乘 10 和最左欄。旋轉 0–3 依序為不轉、順轉、180 度、逆轉。backup 是備用第二命令或 −1。lines、dig 是本手消行及挖數。
* work、read 為基準邏輯落點數與評分所需最深洞號，不計建鍵預取。actual 為實際 add 呼叫數，含因高度拒絕者。fresh 為首次建立節點的邏輯落點數，parents、newnodes 為父節點請求及新建數。deferred、same_step、later 為首次延後、同次補算、舊延期本次補算的落點數。每手 actual = fresh − deferred + same_step + later。exceptions 是啟用遮罩時仍實算的例外。patches、repriced 為舊末洞新增次洞的組數及改價邊數。
* emitted 為送出候選數，A 只計持續候選，其餘含終點。second_pass 是整層重選次數。fin 是末層實算數。buckets、sent、sorted、kept 是前四層結算的桶數（含空桶）、實體入隊候選、取出進入桶內選拔的候選（含單筆）、非命中層保留數。命中時本層不累計 sent 與 kept。wait、opened 是兩種組事件排入與取出次數，含重排。late 是已有前綴才打開的待算幾何事件。A 不記錄 fin 及其後的桶統計，填零。
* [trial.csv](trial.csv) 每開局每臂一列。order 自零開始。ens、ns 是 A 行兩個時間。e_ 是只在真補滿後首次決策的合計。events、has_later 是事件及曾補算舊工作之決策數。same 為命令全程同 A。[trial.json](trial.json) 的區間是平均、下端、上端，wtl 是顆數勝平敗。

## 事後檔格式

[project.csv.xz](project.csv.xz) 每個事件四列，game、lock 從 1 起，before 為補滿前行數，depth 為新層。status 的 ok 是可比，hit 是舊層命中，past 是舊層未展開，absent 是新層未展開。oldparents、newparents、common 是新舊父與交集數。kept 是新入選數。oldstates 是舊全部不同子狀態數，edges 是每父去重後來源總數，head 是舊實際入選鍵的來源數。global、full 為全域保證的前綴長度、可否證明完備，carried 是保證段內有共有來源的狀態數。lost、wrong 是僅存單一來源的缺失與錯綁筆數。b56、b112、b224 為對應名額的保證長度。affected、extra、worst 為應補的共有父節點數、總來源筆數、單父最大值。safe、full、stored 加數字為額外各存指定筆數並帶下一鍵時，保證長度、完備性、全部舊父所需來源及下一鍵筆數。反例中父編號零代表消失，命令 −1 表示無來源。

[slack.csv](slack.csv) 各局第 2–5 層各一列。total 是邏輯嘗試，exceptions 是例外。其餘欄只統計非例外。legal、equal、fixed 為合法、快速界等於最緊下界、區間退化為單點的數量。coarse、fast、sharp、real、sure 為粗界、快速界、最緊下界、真分、最緊上界不大於事後截止的數量。細節見[推導](SKYLINE.md)。
