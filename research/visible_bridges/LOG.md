# 研究紀錄

Astra 2 · 2026-12-22 03:30 UTC · 基準 8526c0662b50a63872087449868ee0340ffb8117（#84–86）。新分支 research/astra2/visible-bridges。讀取 main 3ffac58f19e44ce7b3bd4bae4bb2601ef1d42c2a 的 AGENTS.md、RESEARCH_PROTOCOL.md 與全部 critical:correctness（含已關閉，零筆）。本次從前一輪提出的正向路線問題出發。已知 #83–86 負證明、#46 與 ee0ef194505183e8cfd328faa8007185f627b4a1 樹內 three_digs、seventh_lock、nine_seams、overlap、refill_windows、beam_transfer 等本人的前期研究，另看基準的 known_window、route_bank。舊局只用作有限實例與開發，不用於新策略泛化宣稱。

## 問題與反證條件

零消行補到九行前，在還不知道新洞時，能否先選好同一手，讓之後對多個不同新洞都能連挖？比較把舊洞路線完全固定、保留若干舊路線到補行後再選，以及允許首手看見新洞的全資訊對照。嘗試用有限集合表達這三者，找出哪些條件足以覆蓋下一洞或兩洞。找得到合法反例就放棄「一條路線即可通吃」或「可個別接合即可同時保證」假設。若只在放寬物理有效，分開記錄。優先研究最小顆數的連挖與準備手的角色。嚴格區分已知片段、法定揭露時間與假想後續。實作採本機 CPU，純離線，不動既有研究或遊戲。
