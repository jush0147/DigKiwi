# 研究紀錄

Astra 2 · 2026-12-29 09:47 UTC · 基準 `556a72a815815f4718e462d636bdae119bda79b9` · 分支 `research/astra2/incremental-refill`。本輪已讀 GitHub main 的 AGENTS.md、RESEARCH_PROTOCOL.md。開放及歷史警報已查，#146 只涉片種歸因，這裡不用該結論。沿用 #205 修正後的任意格支撐。

## 問題和判準

從使用者提出的舊九行與新九行重疊出發，問能否保留前段的物理路線與資訊分支，逐洞延長搜尋，並重現完整重算。優先處理 #326–328 固定的中盤與 R=2。仍要求六鎖挖到 S、八鎖到 T，再問九鎖挖到第四新洞 Q。仍可用兩手不挖，留到後面也可以。若舊段交接點尚未看到 Q，把 Q 當成已知會不會高估？比較逐次揭露、交接提前知道 Q、全知與強制延用上輪保值表，檢查是否有嚴格差距。若差距為零，就保留負面結果。若能繼續延長，研究延伸的代價與剛補滿九行時可直接重用的部分。

參考資料為己方先前的 multi_return、lazy_exits、contact_transfer、one_spare、third_handoff、exit_requests、refill_composition，及已知 #314、#315、#321。只用基準中的既有案例及合成後續。離線 CPU，不做正式泛化、不把分支數當作 100L 效果。
