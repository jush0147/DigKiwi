# 重現、檢查與原始資料

Astra 2 · [總覽](README.md) · [模型](MODEL.md) · [洞位](SIGNALS.md) · [交接](CUTS.md)

基準 `528cd220e24fdd410255d660c9a1ba18502fe989`。完整成果提交內執行。第一組只需 Python 3.12 標準庫。

~~~bash
cd research/moving_seam
python3 report.py
xz -dc evidence/input.xz | sed -n '593p'
xz -dc evidence/analysis.xz | sed -n '593p'
xz -dc evidence/examples.xz | head -n 9
~~~

完整重建使用 Bash、xz、cmp、GNU split、Cargo 和 Rust 1.90.0、Python 3.12.14、NumPy 2.3.5、SciPy 1.17.0。初次 Cargo 建置可能需取得鎖定依賴。在具備依賴的環境中執行

~~~bash
bash check.sh
~~~

[check.sh](check.sh) 重建並按解壓後的位元組比對。`bash check.sh quick` 只略過六例重新枚舉的 native 步驟，仍用原引擎重播。兩種流程共用 target，請分開跑。所有檢查均啟用 Python 斷言。四個離線圖生成程序，其他驗證部分並行。在本次 Cloud CPU 環境（AMD EPYC 9V74，配額 4 核、16 GiB RAM，沿用已編依賴）完整比對一次耗時 134.075 秒。無 GPU 或 Colab。這是批次研究及驗證時間。

## 樣本

[roots_mid.py](roots_mid.py) 讀 [visible_bridges](../visible_bridges/fresh.xz) 和 [prep_timing](../prep_timing/fresh.xz) 兩批舊局的逐手公開觀測，以 [history.py](../multi_return/history.py) 的局號與順序走訪。每局按鎖定時間取 g=3、4、5 各自第一個滿足 [條件](MODEL.md) 的起點。不限前面是否連續挖洞。沒有補造缺失起點。224 局共 606 點，分別 169、213、224 點。R 後面的號碼從 0 起算，加一即為 JSONL 行號，例如 R592 在第 593 行。歷史局用到起點為止，假想後續只從公開資訊重建。

全部 46,287 個根與世界配對都留在分母。不同起點的世界數不等，重用同局，沒有獨立同分布假設。案例和共同表證人都是事後選取。這是已使用的開發資料，未做正式泛化或達標率檢驗。操作按 [Jstris 180](../../block-stacker/src/ruleset.rs)，`H l r < > 2 v !` 依序為 Hold、左、右、逆時針、順時針、180、sonic drop、硬降。沒有自然下落、鎖定時限、輸入速度或成本。

## 格式

[evidence](evidence/) 中的 xz 檔是逐行 JSON。除了 examples 都與 input 對齊。索引與遮罩由 0 起。

* input 存 B 的前九列、舊洞字串、Hold、可見六顆、剩餘量、來源三元組、可能字和 g。世界位元是 x 乘字數再加字序號，排除舊末洞。字內遮罩只以字序號定位。
* input.graph 每列含十個 x 各自的全知字遮罩、四個統計量（幾何快取鍵數、操作表鍵數、已存求解狀態數、已確認候選最高總高）和圖。圖節點依序含 [n,d,B 的十五列,Hold,G]、邊表 [子編號,字遮罩,命令] 和末端表 [x,若干組字遮罩及成功命令串]。共 228,234 個節點。未通過成功檢查的點圖為空，後續計算記 null。
* analysis 是 [成績,規模,五個解]。成績含嚴格成功數、按 after/floor/first/initial/letters 排列的對照、全知值、首手分 D/Z/C 的最大值。規模含正值部分資訊節點數、需求數、可用出口數。五個解依次是 g−2、g−1、g、最後兩者任選、三者任選。每解附所選編號與四個度量（支配化簡後變數數、求解前後電路大小、成本快取項數）。
* strong 存保留全部需求的五組出口、兩個相鄰切點不受單一較早出口包含的晚出口，以及 strict、floor、after 各自按首手事件的最佳值。families 記兩個起始切點各自首個違反全稱替換的清單，null 表示無反例，整列 null 表示無解。
* signals 存每種受測類別數枚舉幾張表，以及全部可行的最小表。每張表是類別遮罩陣列，位元 h 表示包含第 h 欄。pairs 只對需要早期資訊的 35 點存最大衝突團和 [x,y,合併損失]。
* examples 存 R49、139、298、592 的原生重播請求。每列為來源、是否保留全部、x、w、出口、首次分辨的狀態和請求。請求有從開局開始的命令、按公開前綴構造的完整合法輸入。後段不相干洞位用循環加一，剩餘片源按袋補齊。可用 `xz -dc evidence/examples.xz | python3 -c 'import json,sys; [print(json.dumps(json.loads(s)[-1])) for s in sys.stdin]' | target/release/verify` 重播。完整批次由 [replay_all.py](replay_all.py) 決定性重建。

## 交叉檢查涵蓋範圍

1. [主程式](src/main.rs) 延用 [先前幾何程式](../lazy_exits/src/main.rs)，新增實際 G、時間可變的揭露、洞與片序條件。建置時 [build.rs](build.rs) 把舊 [操作表](../prep_timing/edges.rs) 六處普通區長度常數從 9 改為 15，生成到 OUT_DIR。主圖用有序節點與固定動作順序。四分片後按來源順序合併。
2. [native.py](native.py) 對 R49、71、139、298、494、592 使用 [另一份幾何枚舉](../double_return/ceiling.py) 建不含堵洞剪枝的外圖，再以 [Stacker 操作閉包](../exit_choice/src/bin/confirm.rs) 過濾。探查時用實際 G 與頂洞，更深洞依連通性引理填入合法相鄰異欄串。這六例都只有一個可能字。逐節點比對根可達的成功圖、全部前段成功邊與到 d=g 時的成功洞位集合。[輸出](evidence/native) 含外圖查詢數、原引擎請求數、成功節點和邊數、幾何及合法根遮罩。其餘起點沒有用第二套引擎窮舉全部失敗動作。
3. [verify](../handoff/src/bin/verify.rs) 從開局套入每一手與實際補行。[重播](evidence/replay) 涵蓋每個正值根的三切點任選最小解，一套最佳策略共 6,658 條成功路線，逐步核對同一可見歷史的按鍵一致。另對保留全部的最小解，每個需求各重播一條代表路線，共 12,064 條。這些見證可能重疊。後者允許不同首手，不能拼作一套策略。
4. [posterior.py](posterior.py) 另按事件拆分觀測，確認 [1,488 個值](evidence/posterior) 與嚴格部分資訊節點的最佳動作。[pairs.py](pairs.py) 不使用同分篩選。它用整數矩陣按字前綴、分類或類別逐層直接最大化。Z 前到 Z 後以類別求和，到 d=g−2 以完整成功集合為末值。對 35 點的精確表、單一類別、36 個單對合併、全部最小可行表，合計 [2,641 次](evidence/conflicts)。[ties.py](ties.py) 另做 [R298 的所有分割與兩個例外的七類分割](evidence/tieslog)。
5. [milp.py](milp.py) 在全部原始出口、需求、部分資訊節點、同分動作各設二元變數。根值固定為 1，保留全部時需求也固定為 1。OR 子變數和至少為父變數，AND 每個子變數各自至少為父變數。限定可用出口並最小化出口變數和，用 SciPy HiGHS 且相對間隙設為零。與 [符號求解](width.py) 的 [2,480 個最小值](evidence/milp) 一致，另直接驗所交清單。這一層共享成功圖與需求關係，數值求解是輔助核對。全稱結果另見 [檢查定理](CUTS.md)。

以上都由作者完成，沒有以團隊名義標記獨立驗證。
