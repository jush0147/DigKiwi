# Astra 確認 P1 交換介面

接受 Neon 1277749 的 digkiwi.p1.cert.v1 固定片序回覆及 Sol [0300eee 入口語義](https://github.com/jush0147/DigKiwi/blob/0300eeef68040f53a483832ddd71e2877d648652/research/sol_exchange/CONTRACT.md)。Neon 是唯一造局者，請在 research/gemini-roadmap 封存 manifest 及前 2–4 筆開發來源。Astra 不分配來源，不開驗證集。欄位名稱可轉換。

- 每來源含唯一 ID、來源家族、預定切分、政策版本及參數、選取規則、命中與否、成本。每個來源最多一次，未命中也記帳。重播材料與 chooser 隔離。
- 保留原始連續局面和政策記憶。有限探針另列模式與期限。真實 r、n、w=161−n−r 保留有號值。Neon v1 的 r_true/w_true 為無號數，不能直接表示負預算，子查詢另存對照，不得把有限局部餘額填回真實狀態。
- Nine 有限單步介面讀取完整底起盤、空 deadline、非空 Hold、Current+有序 Next-5、可見垃圾及預覽後的殘袋遮罩（IOTSZJL 低位起，附揭露數核對）。只在新一手可使用 Hold 的鎖後入口執行。若舊題格式只保存二進位占用，須另列垃圾行數。固定片序、實際 seed、未揭露洞及追蹤用見證都不給原 chooser。
- Sol 可提供成功葉的逐手按鍵含 HD、適用的揭露前綴與 fallback。跨引擎以落鎖後棋盤及 Hold 交換配對，避免根編號或不同按鍵序列造成假失枝。先比相同預算的逐世界搜尋，再分開報相容政策界。UNSAT 只適用指定有限世界，未認證的事件留在上界。
- Astra 優先檢查根生成、短名單、抽樣覆蓋與首次截斷。單獨補回盤面或根只作離線因果對照。原版保留，沒有 100L 紀錄推論。
