# DigKiwi 數學結構研究（第二階段：`research/opus/duality-and-lookahead`）

本目錄存放 Opus 在 `research/opus/duality-and-lookahead` 分支（切自 `research/opus/math-structure` @ `765d8625851a1ba763bdbbd0cc296bb8602650bc`）上完成的三項互補研究（2A、2B、2C）。

- 完整理論與實證報告：[THEORY_P2_zh_TW.md](THEORY_P2_zh_TW.md)
- 研究紀錄：[../LOG.md](../LOG.md)
- 獨立 Rust 程式：[../lab/src/bin/reach_audit.rs](../lab/src/bin/reach_audit.rs)、[../lab/src/bin/duality_mdp.rs](../lab/src/bin/duality_mdp.rs)

## 主要發現表

| 編號 | 發現摘要 | 適用範圍標籤 | 主要數據 / 檔案 |
|---|---|---|---|
| P2-A | **精確 SRS+180° 可達性審計與 `V_fit` 解剖**：`reach_audit.rs` 涵蓋 **24,909 / 24,909（0 漏報）**。Phase 1 的 `V_fit` 中有 **70%–78%** 實為避開 1–2 步封洞之防禦性手（`flux`: `V_seal1` 45.7%、`V_seal2` 32.4%），`V_unreach` 僅 **0.2%–0.3%**，`V_clean` 佔 **21.8%–29.8%**（`flux` 均 6.6 次/局） | 〔實戰 Next-5〕〔計算驗證〕 | [data/vfit_anatomy.json](data/vfit_anatomy.json), [data/vfit_anatomy.csv](data/vfit_anatomy.csv) |
| P2-B1 | **$k$ 步前瞻衰減曲線 $R(k)$**：`flux` 可見組 $R(1)=0.2929$ ($z=-76.92$) → $R(2)=0.8136$ ($z=-21.30$) → $R(3)=0.9419$ ($z=-6.54$) → $R(4..8)=0.988\text{–}1.003$；隱藏洞負對照（$g \le k$）全數通過（`flags: []`，$|z| \le 2.10$） | 〔實戰 Next-5〕〔計算驗證〕 | [data/lookahead_curve.json](data/lookahead_curve.json) |
| P2-B2 | **`neon159` 結構審計**：`adj1 = 15` 偏低（面板均 `21.39`、`6.25%` 分位）；其餘統計接近常態中位（`ABA=13` 70.3%、`edge=11` 56.3%、`mean_|Δ|=3.3535` 50.0%、`LB0=116`、`LB1=117`） | 〔計算驗證〕 | [data/neon159_audit.json](data/neon159_audit.json) |
| P2-C1 | **定理 1（Run-Cover 封洞解封下界）**：列切片連通性推出 $m_{\min}(S)=\sum \lceil \ell_j/4 \rceil \ge K$ 與佇列強化 $m_{\min}^{\text{queue}}$；在 133 局、**2,473 次封洞事件上 0 幾何違例、0 佇列違例**，緊確率 `42.2%–60.0%` | 〔證明〕〔計算驗證〕 | [data/run_cover.json](data/run_cover.json) |
| P2-C2 | **定理 2（密度反單調性與 Clean-Reset 非下界證明）**：高 $|S|$ 增盲核封洞率卻降 $m_{\min}(S)$；具名反例證明 Clean-Reset 非真實遊戲下界 | 〔證明〕 | [THEORY_P2_zh_TW.md](THEORY_P2_zh_TW.md) |
| P2-C3 | **理想化 Clean-Reset 單層精確 MDP（$k=1,2,3$）**：`free_non_o` $\rho^*(k) = 1.393 \to 1.243 \to 1.169$（Δ = −15.0 / −7.4）；`iid_7` $\rho^*(k) = 2.122 \to 1.963 \to 1.889$（Δ = −16.0 / −7.3）。前瞻推高最優挖前 $|L_1|$（`2.04→3.55`）並內生誘發跳挖（`0.00% → 12.17%`），對照實戰 $|L_1| \approx 6.0$ | 〔放寬模型〕〔計算驗證〕 | [data/duality_mdp.json](data/duality_mdp.json) |

## 完整重現指令

從 repository 根目錄執行：

```sh
# 1. 單元測試（含 w1 5 項與 duality_mdp 鏡像對稱/收斂測試）
cargo test --release --manifest-path research/math_structure/lab/Cargo.toml

# 2. 建置 reach_audit 與 duality_mdp
cargo build --release --manifest-path research/math_structure/lab/Cargo.toml --bin reach_audit --bin duality_mdp

# 3. 2A：精確 SRS+180° 可達性審計與 V_fit 四子類解剖
python3 research/math_structure/phase2/prep_reach.py

# 4. 2B：k=1..8 前瞻衰減曲線與 neon159 結構審計
python3 research/math_structure/phase2/lookahead_curve.py

# 5. 2C：Run-Cover 封洞解封下界核驗
python3 research/math_structure/phase2/run_cover_check.py

# 6. 2C：Clean-Reset 單層精確平均成本 MDP（約 95 秒）
./research/math_structure/lab/target/release/duality_mdp
```

## 樣本數與適用範圍提醒

- `bc4` 僅涵蓋索引 0–3 共 4 局（`n=4`），`neon159` 為使用 `uniform` 首袋的歷史回顧單局。
- Clean-Reset MDP 屬理想化放寬基準，**不是**真實遊戲下界，亦不代表 Next-5 實戰可達成績。
