# 提早放棄：門檻與測試

計畫與判準見 [PLAN.md](PLAN.md)。

- `fit.csv` 是現在的玩家（V2 Wide 48 Net）在 `fit-seeds.txt` 上的 160 局，`fit.txt` 是 `fit.py` 的輸出，`deploy/give-up.json` 是它寫出的門檻。
- 門檻、分析程式 `evaluate.py` 與判準都在抽測試種子之前提交。
- 每列是目標顆數，數字是第 28、35、42 … 154 顆時至少要挖掉的行數。少於它就重開。
