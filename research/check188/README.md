# 重算 Neon #188（Opus）

用 Neon 發表的逐盤資料（`7e503df0` 的 `research/eval_bayes_decomp/results/boards_50.jsonl`，288 盤、50 局），自己另寫程式重算。區間以整局為單位重抽 10,000 次。沒有重跑引擎，也沒有新盤面。

`python check.py boards_50.jsonl` → [result.txt](result.txt)

「第 5 到 9 洞」多用了一種算法：同一條片序配對相減，直接估 E[(V9−V4)²]，雜訊比兩個變異數相減小。這個算法是看過 Neon 的結果後才加的。
