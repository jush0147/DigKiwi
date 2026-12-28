# #290 的盤面，我們的玩家怎麼選，選得對嗎（2026-12-28，事後的小檢查，沒有事先登記）

盤面來自 Astra 1 的 [#290](https://github.com/jush0147/DigKiwi/issues/290)：第 62 局原樣，第 21 局原樣（U = S），以及把最後一顆預覽換成 J、Z 的兩個假想分支。

- `boards.jsonl` 四個盤面。`plain.txt`、`luck.txt`、`near.txt` 是 V2 Wide 48 Net、Luck（T = 1.67）、Luck（T = 1.35）的選擇：列、欄、轉向、方塊、毫秒。`patient_probe`，分支 `research/opus/patient`，換手線關掉，不限時。
- `two.tsv` 第 21 局三個分支的兩個 T 落點（180°、逆時針），`headroom_followed` 的格式。
- `far.tsv` 兩手各接著打 12 手，128 個共用的未來：`EACH=1 SALT=9 headroom_followed small.bin+dense.bin 128 12 s128:44:8:64:16`。接手的是 V2 Wide（12 個未來），運氣扣掉。
- `python3 far.py far.tsv` 印出 `result.txt`。正的代表 180° 比較省。

限制：接手的人和最後結算都用玩家自己的估值，會偏向玩家的看法。運氣已扣掉，所以這裡只回答平均，不回答破紀錄的機會。只有一個盤面。
