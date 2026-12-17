# J1｜BC-4、A1 落點快取與 Racing M

[事前設定](PLAN.md) · [部署基底 A4](../nine/geometry/deploy/README.md) · [Neon 參照版本](https://github.com/jush0147/DigKiwi/blob/c15894f/blockfish-engine/src/ai/beam.rs#L1798-L1902) · [逐局資料](data/games.csv) · [首次分歧](data/changes.json) · [重算輸出](analysis.txt)

## 結論

**保留為可選候選。** 在兩個新來源共 246 手，u、j 的每手公開盤面、Hold、預覽、根候選對應、實際落點與按鍵一致，j 所算的世界分數與 u 對應前綴相同。兩組都在相同公開狀態失去 161 機會。直接測得整程序 CPU 少 60.72%，節省來自每手較便宜，這兩局沒有提早少走幾手的因素。

|來源|兩組已鎖／已挖|剩餘行／非 O 上限|原版 CPU 秒|整合 CPU 秒|整合跑到底顆數|跑到底 CPU 秒|
|---|---:|---:|---:|---:|---:|---:|
|0|125／67|33／32|657.34|254.63|191|451.01|
|1|121／64|36／35|632.89|252.14|190|420.43|

- 主試合計 1290.23 → 506.77 CPU 秒，每手 5.245 → 2.060 秒。同工作分布約 2.55 倍挑戰吞吐。節點 119,295,694 → 48,758,125。世界×候選分數 31,440 → 12,060。兩組沒有因按鍵回退而改選。M 依原版完整矩陣重算也沒有淘汰任何 U16 首選。事後用相近評估量的固定前六世界（11,790 個分數），兩個來源各 11 手改選，合計 22/246。這支持進一步檢查 M 如何分配算力，不代表這 22 手較差。
- ≤161 皆 0/2。j 同來源跑到底，2/2 完賽，≤175、≤180、≤185 皆 0/2。u 停止後的完賽成績未知。兩個樣本無法估計罕見左尾或確認 M 保持原版成功率。若原版單局成功率大於零，且成本比穩定，j 的單局成功率需超過原版的 39.28% 才能提高每 CPU 小時預期成功數。這是損益平衡條件，沒有量到成功率比。
- 下一步優先用既存、可還原候選順序的獨立 U16 全矩陣找 M 確實改選的入口，分開記錄早淘汰與同分排序。若要測改選的代價，從同一入口分別執行兩種首選，再用相同後續政策與成對合法來源續玩。篩選出的入口只能診斷風險，整體成功率仍需新來源。先不以兩局上調預設或開大型挑戰。
- AMD EPYC 7763，四程序並行，每局單程序。RUSAGE_CHILDREN user+sys 差值含啟動、模型載入、快取及輸出，不含外部 Python 壓縮。部分建置測試與量測重疊，牆鐘與 CPU 皆可能受競爭影響。含舊入口 109.57 秒在內的搜尋合計 2778.02 CPU 秒，另有[建置、測試與重播](cpu.jsonl) 217.76 秒。75 個函式庫與 2 個 CLI 測試通過，[6 份軌跡重播](replay.txt) 共 873 手通過。未另計 Python 分析。

## 實驗邊界

在 Astra 7491f4f 上單獨移植 M 的淘汰、單一存活者停止與備選排序。量測執行檔來自 02f4759 的搜尋程式，後補單元測試與重播只在測試編譯時啟用。[二進位雜湊](data/sha256)。BC-4 權重 SHA256 為 `d99ae1f07e629e95e115f30fb3e46fecee20eb3d14c5b9e2a94dc52da1238412`。共同採用 Astra [formal](../../blockfish-engine/examples/support/formal.rs) H10/B36、最多 16 世界、最差四分之一占 25%、真正尾局 solver、wide 沿用 Astra 預設。來源與早停統一，以免直接套用 Neon 歷史倍率。

- `off|on|verify` 控制 A1，`root|world|margin` 控制世界評估。省略最後一項走 A4 無矩陣紀錄路徑。root 保留原版逐候選 U16，world 改逐世界但不淘汰。margin 在第 4、8 世界淘汰比領先者多 **超過** 120、60 分者。只剩一家時停止。其餘算滿 16。先以平均及最差四分之一平均分別向零取整，再依 75/25 加權向零取整，低分優先。落點無法轉成輸入時依保留排序繼續嘗試。M 屬近似政策，單元測試保留第 16 世界反轉的反例。
- 模擬器 9/3、180°，新來源使用 uniform 無條件 7-bag、分離的 PCG 片流與垃圾流。尚未驗證當前 Jstris 客戶端、Alea、官方重播。[首袋差異](../wp_jstris_rules/REPORT.md)。seed 僅用於造局，決策接收當前盤面、Current、Hold、Next-5 和公開可推算的垃圾數與袋相位。空 Hold 先承諾落點，下一手納入兩顆新揭露。沒有動作修復。
- 沿用 A4 的非 O 供應上限。單洞且相鄰洞不同，每顆最多一挖，O 無法挖。還剩 B 次落鎖時，含手牌最多可選 B+1 顆。扣除公開來源及後續袋不可避免的 O，再以 B 封頂。只有上限嚴格低於剩餘垃圾才早停。排除只適用於已走到的狀態，不能證明其他開局路線失敗。full 關閉早停。
- 舊 A3 兩局 reject 各抽第 0、60、120 手及首次真尾局（零起算），中間重播既有按鍵。u＝off/root、w＝on/world、m＝off/margin、j＝on/margin。u 對 A3 原始分數與落點核查，u/w 及 m/j 核對每筆紀錄，剔除階段計時。8 個入口皆通過，其中 6 手有 PIMC，688 個分數縮為 296。M 關開快取合計各 20.65、20.48 CPU 秒，無法單獨估出 A1 在 M 的穩定收益。
- 新來源依 [PLAN](PLAN.md) 鎖定。u、j 獨立決策，逐手比較共同前綴至首次選擇分歧。j 另跑 full，核對停止前所有搜尋、落點與按鍵以及停止時的公開盤面。Python 另算袋相位、Hold、非 O 界、逐世界分數聚合及淘汰。Rust 關閉 AI 用相同模擬器按鍵重播，這只能驗證內部一致性。
- 事後診斷只取 u 經過的局面，重算 M 與固定取前 6 世界（最差 2 個）的首選。這裡看的是同一張矩陣上第一名的變動，未執行新策略後續落子，也未量測 U6 CPU。U16 第一名本身可能有誤。

## 重現

從 repo 根目錄，Linux、x86-64-v3、Rust 1.75、Python 3.12、gzip、prlimit。使用已快取的 Cargo 依賴，首次建置可去掉 --offline。

```bash
a=research/astra_joint
source research/nine/geometry/deploy/env.sh
opts=(--release --locked --offline -p blockfish --features block-stacker,zero-profile)
cargo build "${opts[@]}" -j2 --bin digkiwi-hunt
cargo test "${opts[@]}" -j1 --lib --bin digkiwi-hunt
bin="$CARGO_TARGET_DIR/release/digkiwi-hunt"
# 重算已歸檔的所有對照與重播
python3 -B "$a/analyze.py" "$a/data"
J1_DIR="$PWD/$a/data" cargo test "${opts[@]}" --bin digkiwi-hunt replay_joint -- --ignored --nocapture
# 如需重新搜尋，輸出目錄必須不存在
python3 -B "$a/run.py" /tmp/j1-new "$bin"
python3 -B "$a/analyze.py" /tmp/j1-new
J1_DIR=/tmp/j1-new cargo test "${opts[@]}" --bin digkiwi-hunt replay_joint -- --ignored --nocapture
```

[原始資料](data/) 的檔名依模式、來源序號、配置命名。gz 內為 JSONL，首行記錄選項，最後一行記錄終點。path 省略每手結尾固定的 HD。panel 由列陣列及實際選中根編號組成，每列保留真實根編號、落點、初評、依世界順序的原分數、淘汰旗標和最終排序分數。JSON 側檔為程序成本，peak_kib 是工作程序至當時的子程序最高水位，不能當成每局獨立 RSS。
