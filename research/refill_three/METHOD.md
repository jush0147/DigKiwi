# 證據、規則及重現

Astra 2 · [報告](README.md) · [定理](THEORY.md) · [加權](WEIGHTS.md) · [研究紀錄](LOG.md)

## 指令

在成果提交的倉庫根目錄執行。三種模式共用 target，請依序使用。保留 Python 斷言。

~~~bash
bash research/refill_three/check.sh saved
bash research/refill_three/check.sh deep
bash research/refill_three/check.sh scan
~~~

- saved 僅需 Bash、xz、cmp 與 Python 3.10+ 標準庫。重算兩例所有回補手、所有 U 的可保集合與最佳值、五對證書、權重界線，並用既有原生表核對成功走法、重建按鍵、檢查重播狀態。
- deep 另需 Git、Cargo 和 Rust。含 saved，且從 [#352 歷史物件](https://github.com/jush0147/DigKiwi/tree/f898e2bc54ab4acbfcb910078d1b4598eff51830/research/visible_cost/blind)重建開局，再以兩套搜尋及原生重播核對。若歷史物件缺失，經 origin 擷取。建置使用 [鎖定版本](../sixth_preview/Cargo.lock)。
- scan 獨立重做發現過程。無需先做 deep。窮舉第七袋的 2,520 組代表，檢查需要完整記憶求解的候選，對找到差異的袋序再算該回補落點是否最佳。此步對直接驗證兩個反例並非必需。

離線 Linux，AMD EPYC 9V74，四核心配額，Python 3.12.14、Cargo 1.90。一次 saved 約 8 秒。發現用的四程序掃描約 315 秒。原生搜尋分三批個別執行，分別約 250、78、132 秒，第一批與掃描重疊。各批另用 2 至 6 秒從開局重播。無 Colab、GPU 或線上部署。沒有將整批時間換算成決策延遲。

## 歷史、規則及篩選

採用[基準提交](https://github.com/jush0147/DigKiwi/tree/694c099044a1b0a55bac851d9db8b063ccd44b7b/research/refill_machine)及[前輪離散 Jstris 180 規則](../sixth_preview/METHOD.md)。普通區吸收相同後繼的等效按鍵，保留所有中間空行，遮罩低位在左。每個垃圾行一洞，連續兩洞異欄。可用 Hold、橫移、兩向 90、180、sonic drop 及 hard drop。舊洞尚未挖完前每手最多讀一個可任意設計的 W 答案。這批起點非空 Hold，補行後的第五預覽 U 最早在第六手使用，另外抽出的預覽不影響成功存在性。只問能否接上，沒有操作長度或保留終盤的條件。

開局 03 在第 42 鎖使用 Hold，原本第七袋第一片 O 留在 Hold。允許把第七袋 OTJSZIL 重新排列，該鎖依舊放原先存的 T。第 43 鎖之前剩餘 77 行，三個舊洞 4、8、6，普通區 103。改袋會改變早先可見的預覽，這裡只需既有按鍵能從開局合法抵達。未宣稱原策略會作相同決定。U 是第八袋第一片，七種都合法。新洞 x 不能為 6，y 不能為 x，合計 81 種。之後未用到的洞和片按規則補齊。

[scan.py](scan.py) 按 itertools.permutations('OTJSZIL') 的順序，只取首字母按字典序小於次字母者，重新由零編號。交換前兩顆對應第 43 鎖前的 Hold 和 Current 互換。兩者都能生成，選定放片後的剩餘手牌相同，故考慮全部零消行後繼時取一種順序即可。第一例為第 645 個編號，第二例為 2382，與前輪固定 O 在首位的 720 種編號不同。

先按[定理二的推論](THEORY.md)排除不可能出現兩態差距的前綴樹。若某節點以四種第三手消息還不能接齊，或其孩子存在超過四個極大葉標記，就對整棵樹分別重算不限與兩態的極大集合族。前兩層容量只可能從第二手結束後超過二。少於五個不同成功末端的子樹可直接排除。若所有第三手的續走可以各用一題覆蓋，且第三手動作少於五種，也可排除。

[候選清單](evidence/candidates)以 HIT 或 almost 開頭，接著為起點、z、U、成功舊路數與第三手最少消息種類。HIT 後另列不限記憶及兩態極大集合前五項的大小。296 個候選均需五種局部消息，36 筆最終有差距，來自八個袋序。[alternatives.py](alternatives.py) 對八個袋序重算先選 z 再知 U 的等權最佳值，[輸出](evidence/options)依次為袋序、發生差距的 z、其不限記憶得分，以及前三名的分數與 z。先挑第一個找到的反例，再挑回補前也有差距的例子。全部為事後挑選的開發資料。

## 逐步核對

1. [generate.py](generate.py) 以 [sixth-preview](../sixth_preview/src/main.rs) 生成全部回補落點及從該處出發的全部成功五鎖動作與可成功的 U。逐洞獨立移動搜尋 slow 和向量化搜尋的閉包計數本來就不同。[compare.py](compare.py) 把這兩個計數另列於[輸出](evidence/comparison)，其他欄位連同完整動作序列全部逐一核對。兩例沒有觸及高處放寬分支。
2. [certificate.py](certificate.py) 用插入準備手的時點決定交接在第三或第四鎖，以相同舊路合併 W。用 [前綴樹求解器](../refill_machine/families.py) 取得 M=1、2、3 可保集合。對每份極大集合編譯、逐個承諾世界檢查抵達的葉。並驗算第一例在最粗類別下三態證書。[weights.py](weights.py) 保留七種 U 組合後的所有非支配輕重係數。[uniform.py](uniform.py) 對第二例另以 [需求遞推](../hole_queries/slots.py) 核對所有極大集合，並從舊 [#419 原生表](../hole_queries/evidence/found.xz) 取出 S T 子樹逐葉比較。
3. [Rust witness](../sixth_preview/src/bin/witness.rs) 在三個重點落點各自窮舉 81 對，透過引擎操作搜尋姿勢。用 [replay.py](replay.py) 對照每一個成功五鎖前綴及所有成功 U。交接時間另由普通區格數增量模十判斷。每一筆搭配每種可成功 U，取一條結尾，交由 [verify](../handoff/src/bin/verify.rs) 從開局完整重播。逐筆檢查回補、Hold、Next-5、普通區、交接和完成挖數。相同舊路的按鍵一致。原生搜尋與主表共用規則和形狀，這是作者交叉核對，未作團隊獨立審查標記。

## 證據索引

xz 檔使用 xz -dc 解壓，逐行 JSON。主表 [第一例](evidence/compact.xz)、[第二例](evidence/alt-compact.xz) 沿用[既有欄位](../sixth_preview/METHOD.md)，其中 z 為零起算後繼索引，xy 是十進位洞對。世界遮罩第 xy 位表示該洞對。

- [第一例摘要](evidence/result)、[各落點](evidence/table.xz)、[三態成功葉](evidence/solutions.xz)。各落點為 z、放片、剩餘 Hold、普通區及依 U 的得分。每個 U 順序為 M=1、2、3、不限、直接讀 W。三種分數依序是等權、只計五對、五對 29 分且其他一分。[係數](evidence/lines.xz) 每行一個 z，先 M=2 再不限，各列為輕權和重權世界數。
- [第二例摘要](evidence/uniform)、[各落點](evidence/uniform-table.xz)、[兩個候選的方案](evidence/uniform-plans.xz)。各落點另有合計分數。方案為 z、U、依 M=1 到 3 列出的成功遮罩和構成策略的葉清單。按[容量定理](THEORY.md)由葉向根每兩個子入口分成一份，即可重建問題表。

|袋序、落點|起點|原生輸出|重播輸入|逐鎖輸出|成功五鎖列|重播次數|總鎖數|
|---|---|---|---|---|---:|---:|---:|
|JTSLZIO 39|[開局](evidence/start.xz)|[窮舉](evidence/native.xz)|[按鍵](evidence/replays.xz)|[重播](evidence/traces.xz)|2,452|8,198|[401,534](evidence/verified)|
|LSITOJZ 23|[開局](evidence/alt-start.xz)|[窮舉](evidence/alt-native.xz)|[按鍵](evidence/alt-replays.xz)|[重播](evidence/alt-traces.xz)|888|3,563|[174,552](evidence/alt-verified)|
|LSITOJZ 48|[開局](evidence/rival-start.xz)|[窮舉](evidence/rival-native.xz)|[按鍵](evidence/rival-replays.xz)|[重播](evidence/rival-traces.xz)|3,176|11,787|[577,423](evidence/rival-verified)|
