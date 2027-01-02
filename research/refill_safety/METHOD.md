# 重現與檢查範圍

所有指令在這個目錄執行，保留相鄰的歷史研究目錄。Python 3.12 標準庫即可讀封存資料，保留 assert。編譯使用 Cargo、倉庫的 block-stacker、C++17 和 Linux。均為離線 CPU 計算。

~~~bash
cd research/refill_safety
bash check.sh saved
bash check.sh census
bash check.sh deep
~~~

- saved 解壓原生動作表和重播資料，逐列核對、從頭求兩套集合族、比較舊資料的兩個 O、控制組和雙 O 測試。它檢查儲存的紀錄，沒有重跑遊戲引擎。
- census 加算四份舊開發表共 18,158 個情境，會花幾分鐘。之前的[產生方式](../sixth_preview/METHOD.md)與[第二組延伸](../refill_three/METHOD.md)留在原處。
- deep 另外重建新例原生動作、重播、直落候選和雙 O 全操作驗證，需本機已備好 Cargo 套件或首次抓取。逐洞版本會花較長時間。所有模式都以 cmp 比較關鍵輸出。工作檔在 target，勿同目錄並行覆寫。

## 真實可達性和資訊界線

[native.py](native.py) 給出三袋及前 9 洞，之後接 W，剩餘洞取前一欄加一模十補足 100 行。這些更深洞不送進決策程式。第一鎖無消行，仍是 9 行。第 6、7 鎖使用 Hold，令第七鎖後 Hold O、Current I、預覽 T S L J Z。第一回補落鎖後才出現 U=O。U 由本研究固定，並未提供給第八鎖選擇。後續也沒有從未出現的片或洞分流。

1. 在 G=3、已挖 6 從 [sixth_preview](../sixth_preview/src/main.rs) 列出 25 個零消行後繼。完整多洞搜尋與逐洞版本分別存 [paths](evidence/paths.xz)、[serial](evidence/serial.xz)，比較每個成功前綴、暫停時機和洞對。兩者均無只靠放寬可行的列。z=10 是第八鎖的 I，普通區 121,1。完成第四挖時兩洞已公開，可以直接把剩餘合法完成當作葉。
2. 從第二挖後的指定公開局面開始，用 [Stacker 逐鍵搜尋](../refill_reset/src/main.rs) 對全部 81 對重新列舉，不以直落篩掉動作。訪問 15,280 個動作查詢，和前一項比對全部成功的 (W,三手實體前綴)。必要時再加最後一手見證。保留[查詢結果與按鍵](evidence/moves.xz)。舊六行先消至三行，這段可以重播，沒有在 G<3 時套用空盤簡化。
3. 對這 557 列各從空盤跑 [verify](../handoff/src/bin/verify.rs)，按 Jstris 180 規則核對 Hold、著地、清行、回補、出生與頂出，合計 7,775 鎖。相同實體動作和當時公開頂洞歷史用同一組按鍵。核對結果見 [native-out](evidence/native-out)。這是同一作者用兩條程式路徑自查，並非團隊另一位研究者的驗證。
4. [witness.py](witness.py) 用精確成本表和直接枚舉回答兩種方法算一入口結果。逐個極大集合比對，不只比基數。判斷五組遺漏的程式也檢查它們兩兩不交。兩個 O 的例子來自固定舊資料，沒有另外從空盤重播該舊例。

## 怎麼發現例子

**雙 O 嘗試。** [start.py](start.py) 留下直落六連挖 12,248 個不同的普通區與末洞組合，每組一個見證。起初 Hold O。第二袋安排 z、D、D、O、T、k、u，前面三顆和 k、u 排列 I J L S Z。到第二挖後 Current 和 Hold 都是 O。此時必放 O，之後依序挖三次。這個設計讓其他片不能先直接挖。

[probe.cpp](probe.cpp) 只篩直落，普通區以十位元逐層放在 64 位元中，第一次 z 後最多四層，第二次 O 後最多六層，檢查 T 三個方向的後續洞對。計入相同普通區經不同片序出現的次數。771,248 個 DD 結果連同片序通過三欄空間篩選，配第三舊洞後 1,146,064 個。1,256 個指定 O 後要用到三種 T 才保得全，但只取無法藉其他 O 放法完成的世界後，沒有一個仍要三種 T。這個直落陰性結果本身不能排除一般操作。

按開局見證編號、第二袋、三舊洞和 z 合成 620 個不同條件。[double.py](double.py) 以完整操作重新算這些指定 z，一次多洞、一次逐洞核對。父節點局部比較涵蓋 3,688 個有解的第二挖後回補選項，其中 2,284 個自身安全，另 1,404 個第一輪交換即解決。620 個條件都沒有第二挖後清空造成的集合損失。[候選](evidence/multi.xz) · [多洞](evidence/double-fast.xz) · [逐洞](evidence/double-slow.xz) · [結果](evidence/double)

**改找稀疏盤。** [scout.py](scout.py) 與 [Rust 入口](src/main.rs) 直接從第二挖後 G=7 枚舉，暫時不要求普通區、Hold 和片序來自開局。前兩個虛設動作只用來定位深度，沒有當成合法路徑。先篩有某個 Z 後至少三種成功第三挖的局面，這會漏掉靠更深決策才有差異的案例。第一批 78 筆有[六個分支](evidence/scout)通過完整局部差異檢查，包括序號 77、普通區 3、洞 7、Hold O、Current L、後續 J Z、U=O。

[bridge.py](bridge.py) 將第二袋剩餘三片排回 z 與兩挖。枚舉下兩層共兩格的普通區，z 直落，兩挖先只看幾何，41 個候選中取第一個。[opening.cpp](opening.cpp) 從空盤先 O 後六連挖找出前七手接法。兩個方向在普通區 1,1 相遇。之後用上述完整操作重新求解。研究主張只依賴可重播的選定案例和逐項檢查，不由猜盤資料估計出現率。

可選擴大到產生器的全部 11,700 列，每列以 U=O、I、T 三種條件試探。參數重合時不去重，例如底層兩格交換生成次序可以得到同一盤。這個帶篩選的掃描共找到 [331 列有局部集合差異的條件](evidence/synthetic)，依序號、U、普通區、頂洞、Hold 和三顆當前起算的片序辨認。未全數驗證可達性。該清單供找例，不能將命中比例解讀為機率，沒列出的條件可能只是被初篩排除。

~~~bash
cargo build --release --locked
python3 scout.py all >target/synthetic
cmp target/synthetic evidence/synthetic
~~~
