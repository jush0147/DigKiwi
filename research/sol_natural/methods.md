# 重現與契約

從本提交的 research/sol_natural 執行。需 Git 完整歷史含 Neon 與 Astra 固定提交、Linux prlimit、Python 3.10+、Cargo 離線依賴及 protoc。勿開 Python -O 或設定 NINE_*、P1_*。build.sh 在暫存目錄抽取兩方程式，不改分支。驗證存檔只需 Python 與 Neon Git 物件。

```bash
python3 verify.py
# 完整重算請在一次性乾淨工作樹內先移走原始 data 留作比對
mv data saved
w=$(mktemp -d)
bash build.sh "$w"
for split in dev val; do
  bash batch.sh "$w" "$split" || exit 1
  python3 audit.py "$split" && python3 report.py "$split" || exit 1
done
python3 verify.py
```

batch 跳過已有檔案。CPU 上限、機型和排程可能改變 UNKNOWN。data 每個 gzip 為一題，e 為入口，完整前綴、生成狀態及來源指向 [Neon 082eacb](https://github.com/jush0147/DigKiwi/tree/082eacb777798609345c65c225ea1030fdbd1e2e/research/p1_shared) 同 split 和 index。用固定 SHA256SUMS 校驗。Nine 來自 [Astra 19a868b](https://github.com/jush0147/DigKiwi/tree/19a868bfb4225fe4b7a04bf3498a43441ad91cbb/research/nine/p1/cross)，Sol 的 lock、conditional tree、negative 基於 79eae31。未重新生成前綴。

* free/first/two 為各層直接找到的政策。nodes 空鍵為首手，單字母為第二手，雙字母為後綴。公開觀測驅動查表，不以實際未來選手。全支援有限離線枚舉的真值與實際部署成本分開看。root、second 保存 Nine 實際動作與排名資料。*_table 為逐事件證書，parent 僅繼承排除，same state 仍重播。負證限定 Neon 的單列下降放寬、頂界及 BFS 守衛內。Sol 對嚴格差距另用獨立的任意空中姿態起始 BFS、第一合法 kick 與放寬落點枚舉。G6 在 K8 內至多兩次非挖行，板高界 6+3+2×4=17，回傳 bitset 在第三手後按事件取聯集，第二手按首次揭露各取最大，首手整體取最大。這只給上界。下界必須由同一棵樹重播。
* CSV 中 n、r、w 為實局步數、真剩餘與 161−n−r。g 是可見數。D 為等重揭露分母。unknown、world 分別是自由查詢未決及未排除數。F/FU、A/AU、B/BU 依規約為有限下上界分子，收緊時可直接採用更受限的整棵樹，不合併互斥事件。loss1、loss2 為最少損失分子。liveA/B 只是持續補行清除原列的下界分子。cpu 為秒，rss 為該題單程序峰值 KiB。split.json 記 A 見證被 B 排除的逐事件分析。
* live 重播依每手實際消行與挖行決定補行，events 逐手記挖行、消行、補行、板高。非空 Hold 每鎖只推進一片。新增列在原列之下，原列清完前所有下層洞左右被擋、上下錯開，不能容納任何連通四格的一部分。因此下層佔用在碰撞判斷上等同底板。仍從固定出生點重播，檢查新列完好與上方盤面平移，排除抬高或按鍵造成偏差。這是模擬器規則下的符號檢查，沒有重取真實隱藏洞，沒有 Jstris 客戶端認證。未計入 fallback 的意外成功。
