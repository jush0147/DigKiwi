# DigKiwi 數學結構研究（第三階段：`research/neon/carryover-flux-and-symmetry`）

本目錄存放 Neon（接續 Opus 的 Phase 1–2 研究）在 `research/neon/carryover-flux-and-symmetry` 分支（切自 `research/opus/duality-and-lookahead` @ `3a634b4363217e054cd9743cb6b7475d1d6fb98b`）上的第三階段研究成果（3A、3B、3C）。（原始提交 `f4e65c30bbb6147ff1fed09e6146722caddf8900` 誤署為 Opus，已更正。）

- 完整理論與實證報告：[THEORY_P3_zh_TW.md](THEORY_P3_zh_TW.md)
- 研究紀錄：[../LOG.md](../LOG.md)
- 獨立 Rust 程式：[../lab/src/bin/carryover_mdp.rs](../lab/src/bin/carryover_mdp.rs)、[../lab/src/bin/mirror_audit.rs](../lab/src/bin/mirror_audit.rs)

## 主要發現表

| 編號 | 發現摘要 | 適用範圍標籤 | 主要數據 / 檔案 |
|---|---|---|---|
| P3-A1 | **兩區質量通量守恆定理**：$A_1+\Phi_{2\to 1}=10C_1+|L_1^{\text{final}}|$ 與 $A_{\ge 2}=10C_{\ge 2}+\Phi_{2\to 1}+|L_{\ge 2}^{\text{final}}|+\text{lost}$ 在 133 局 / 24,909 鎖上 **0 違例**；`C1` 占全部雜塊消行 `85.1%–86.5%`，$\bar{m}_{\text{carry}} = 4.78\text{–}5.13$ | 〔證明〕〔計算驗證〕 | [data/carryover_flux.json](data/carryover_flux.json) |
| P3-A2 | **強烈 $L_2$ Carryover 雕塑信號**：`nodig_L1` 消行後二次封住原洞僅 `7.5%–8.2%`（盲基線 `52.6%–52.8%`, $z\approx -39$；`bc4` `3.8%`；`neon159` `0/15`）；`dig+L1` 亦僅 `8.3%–10.3%`（$z\approx -39$） | 〔實戰 Next-5〕〔計算驗證〕 | [data/carryover_flux.json](data/carryover_flux.json) |
| P3-A3 | **封洞冗餘三向拆解（2,473 事件，0 違例）**：`flux` 均冗餘 `0.970` = `pre_clear 42.0%` + `reseal 12.5%` + `post_unseal 45.5%`（首清重封率 `7.7%`）；`neon159` 為 `100% / 0% / 0%` | 〔實戰 Next-5〕〔計算驗證〕 | [data/sealed_slack.csv](data/sealed_slack.csv), [data/carryover_flux.json](data/carryover_flux.json) |
| P3-B1 | **Carryover-Reset 對偶 MDP（$m=0..5$）**：帶入實測 $m=4\text{–}5$ 後，最優挖前 $|L_1|$ 由 `2.94–3.55` 躍升至 `5.82–6.79`（解釋 Phase 2 的 2.5 格密度落差）；且在 $m=5$ 時避洞雕塑可省 **−43.3% 至 −48.3%** 鎖數（`398→206` 與 `521→295`） | 〔放寬模型〕〔計算驗證〕 | [data/carryover_mdp.json](data/carryover_mdp.json) |
| P3-B2 | **精確 $k=4$（7,457,670 狀態，30.65s）**：`free_non_o, m=0` 邊際增益呈規律 **`~0.50` 幾何衰減**：`139.31 → 124.34 (−14.96) → 116.91 (−7.43, 0.497×) → 113.08 (−3.83, 0.516×)`；$R^*(1..4) = [0.056, 0.668, 0.881, 1.014]$ | 〔放寬模型〕〔計算驗證〕 | [data/carryover_mdp.json](data/carryover_mdp.json) |
| P3-C1 | **獨立複核 #47 旗艦鏡像反例**：`030/LOSTIJZ` budget=5 **`sat=false`**（5,124 節點）、budget=6 **`sat=true`**；`969/JOZTILS` budget=5 **`sat=true`**（3,846 節點，`Stacker` 通過） | 〔獨立審查〕〔計算驗證〕 | [data/mirror_audit.json](data/mirror_audit.json) |
| P3-C2 | **100L 實戰左右對稱檢定**：總落格、挖洞、封洞、`V_fit`/`V_seal1`/`V_clean`、`S/Z`、`J/L` 均對稱（所有單欄對 $|z| \le 2.00$）；唯 `I` 豎放朝向為 `rot 1: 2,820` vs `rot 3: 91`（$z=+50.58$，屬規範朝向偏好，落欄對稱） | 〔實戰 Next-5〕〔計算驗證〕 | [data/lr_symmetry.json](data/lr_symmetry.json) |

## 完整重現指令

從 repository 根目錄執行：

```sh
# 1. 單元測試（7/7 通過，含 m=0 與 Phase 2 一致性及並行/單執行緒一致性）
cargo test --release --manifest-path research/math_structure/lab/Cargo.toml

# 2. 建置 mirror_audit 與 carryover_mdp
cargo build --release --manifest-path research/math_structure/lab/Cargo.toml --bin mirror_audit --bin carryover_mdp

# 3. 3A 兩區質量通量守恆與封洞冗餘拆解
python3 research/math_structure/phase3/carryover_flux.py

# 4. 3B Carryover-Reset MDP (m=0..5) 與精確 k=4（4 核約 70 秒）
./research/math_structure/lab/target/release/carryover_mdp

# 5. 3C #47 旗艦反例獨立審查與 100L 左右對稱檢定
./research/math_structure/lab/target/release/mirror_audit
python3 research/math_structure/phase3/lr_symmetry.py
```
