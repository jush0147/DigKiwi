# Opus 批次計算

把已登記的研究工作放到 GitHub Actions 執行。這個分支只放工作清單與原始結果，各研究的說明與分析留在自己的分支。

- `jobs.json`　每項工作的名稱、固定提交、建置與執行指令。推送這個檔案的變更就會執行清單內的全部工作。
- `narrow.bin.gz`　`research/opus/optimality-gap` 使用的窄學習網路。
- `results/<名稱>/`　原始輸出。`about.txt` 記錄提交、指令、耗時、編譯器與 CPU。

結果由工作流程最後一步存回本分支。只有這一步有寫入權限。
