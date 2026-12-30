# 重現與查表

Astra 2 · 分支 `research/astra2/refill-gate` · 起始提交 `b5ed3067ec2da5eb547b524136d9224eb36d9d36` · [研究紀錄](LOG.md)

## 用法

在倉庫根目錄依需要執行。各模式共用本研究目錄的 target，請依序執行。Python 保留斷言。

~~~bash
bash research/refill_gate/check.sh saved
bash research/refill_gate/check.sh native
bash research/refill_gate/check.sh deep
bash research/refill_gate/check.sh bench
~~~

* saved 只需 Python 標準庫、Bash、xz、cmp。從封存結果重算幾何界與舊答案的包含關係、全量對照、換序、寬度排除和原策略的所有決策。重新產生並比對逐世界記錄和原生重播輸入。
* native 編譯 Rust 並重建投影與全部準備手的上下界、逆向精查結果。另做 28,676 個逐例查詢，核對批次位元，重播 311 條實際路線。這裡原生指本專案 Stacker 的規則引擎。
* deep 再核對每次逆查與正向逐洞可達集合，另從三種對照程式重算精確輸出並逐位比對。此次執行含釋出版重建約 58 秒。
* bench 執行 native，然後舊程式的單次冷搜及新版六模式各三次。對照每次答案，計時本身容許變動。封存的舊程式單次使用 Bash time，其餘用 [timing.py](timing.py)。重現腳本將舊程式也交給 timing.py，核對時間遮罩的聯集。若需重建更早的 T、Q 資料，見 [#338](../incremental_refill/REPRODUCE.md) 和 [#372](../window_value/METHOD.md)。

機器為 Linux x86-64、AMD EPYC 9V74、配額 4 CPU、16 GiB、Python 3.12.14、Rust/Cargo 1.90.0。搜尋與批次計時皆為單程序單執行緒，沒有使用 GPU、Colab 或真實 Jstris 帳號。本次是已見單中盤上的確定性重算，沒有正式泛化開局、抽樣置信區間或部署主張。

## 單個查詢

在建置後從倉庫根目錄執行。兩行分別輸出 `1 1 1` 與 `0 0 0`。

~~~bash
printf '%s\n' '[[911,141],7,"I","JOS",3,8,6]' '[[911,141],7,"I","OJS",3,8,6]' |
    research/refill_gate/target/release/refill-gate single
~~~

輸入依序為模擬到 S 第六鎖後的普通區（自底往上，左欄為最低位）、G、Hold、UVW、S、T、Q。支援此題的 JOSZ 取三個相異來源，G 在 3 到 9 間，普通區高至多六且滿足[放旁邊的條件](PARKING.md)。不接收世界編號、原成敗、原 T 遮罩或隱藏後續。輸出為直落下界、靜態上界、精確成敗，精確成敗為 1 代表可在三手內完成兩挖。反查只在前兩值不同時發生。

## 檔案

* 原始輸入為 [3,279 列實體歷史](../refill_composition/evidence/data.xz)、[舊策略](../incremental_refill/evidence/keys.xz)。批次模式略過其中 16 個第五鎖就挖到 S 的歷史。資料列依序是出口、S 單位位元、歷史及舊 T 表。最後一項只解析 JSON，不拿來判定。驗證階段才用 [Q 表](../incremental_refill/evidence/warm.xz)、[完整選單](../window_value/evidence/menu.xz)、[選單按鍵](../window_value/evidence/keys.xz)、[77 條](../window_value/evidence/compulsory)。
* [gate.xz](evidence/gate.xz) 與 [full.xz](evidence/full.xz) 每行開頭為舊歷史 j 的十進位零起編號，再依 JOSZ 取三字典序列 24 組六個十六進位遮罩。每個遮罩的第 10T+Q 位代表一對洞。每組依次是兩顆、準備在前、準備在中間，各列直落和靜態兩值。gate 的兩顆採投影，另兩種只計有準備片參與普通消行。full 的兩顆只算直接 DD，另兩種不限消行。[exact.xz](evidence/exact.xz) 同順序每組一個精確遮罩，等於舊表三種 T 時間取聯集。
* [census.xz](evidence/census.xz) 每行為世界號、相同前綴和 S 欄的候選、已在第五鎖達 S 的例外、下界、上界、實際能達標的歷史清單。世界號是 UVW 編號乘千加 100S+10T+Q。無舊得分分支的世界記空集合。下界與上界僅限第六鎖歷史。按世界及 j 升序跳過第五鎖條目即得 [answers.xz](evidence/answers.xz) 的單筆輸出順序。[單筆計數](evidence/single-log)不共用世界間的逆查。
* [inputs.xz](evidence/inputs.xz) 每行為 Stacker 重播請求，標籤為世界號、j、T 鎖數、Q 鎖數。以原封存順序取每個缺失配對的第一條見證。尾序和未用洞只為供引擎讀取，沒有參與決策。[native.py](native.py) 查每鎖及交接，[輸出](evidence/native)含換序例子。僅從指定中盤重播，不含首 73 手，沒有逐一重播所有幾何直接接受的情況。

## 邊界

採 [#338 物理規則與高度界](../incremental_refill/REPRODUCE.md)。沿用其 build.rs 的格形、相對普通區 15 行、十欄合併與逐洞移動。從中盤到 Q 高度至多 10，還有至少 53 行未挖。操作為左右、順逆轉、180、到底不鎖、硬降、非空 Hold。第一個合法踢牆優先。無自然下落、按鍵時間及鎖定期限。判定只問能否在期限內打通兩洞，不返回每一個成功終態或按鍵。若用在策略中，仍需對保留的分支另行展開。
