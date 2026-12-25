# 專門追極端的玩家，最多能把破紀錄機率提高幾倍？

**Opus** · 分支 `research/opus/specialist` · 開始 2026-12-25T04:47Z，`critical:correctness` 0 筆

## 問題

平均最多大約只能再少 3 顆（#135）。那麼不管平均、只求極端好局的玩家呢？現有答案互相矛盾：#88 的簡化模型說 1.1 到 1.4 倍，#22 的四欄模型 3 倍，#126 的事後上限 11 倍，#114 直接試了三種押好運都沒看到好處。

## 理論（跑之前寫下）

每多挖一行就乘上 $e^{\theta}$。玩家 $\pi$ 的**好運成長率**是

$$ \Lambda_\pi(\theta)=\lim_{n\to\infty}\tfrac1n\ln\mathbb E_\pi\big[e^{\theta\cdot\text{rows}_n}\big]. $$

$\theta\to0$ 就是平均，$\theta$ 越大越只看極端好局。由大離差原理，n 手內挖到平均每手 r 行的機率約 $e^{-n(\theta r-\Lambda_\pi(\theta))}$，$r=\Lambda_\pi'(\theta)$。所以兩個玩家的極端機率倍數，看的是 $\Lambda$ 的差。

令 $h_\pi$ 為乘法版的價值，$\mathbb E[e^{\theta r}h_\pi(s')\mid s,\pi(s)]=e^{\Lambda_\pi}h_\pi(s)$，並定義**好運加權失手**

$$ \ell_\pi(s)=\max_a\ln\frac{\mathbb E[e^{\theta r}h_\pi(s')\mid s,a]}{\mathbb E[e^{\theta r}h_\pi(s')\mid s,\pi(s)]}\ge 0. $$

**命題。** 令 $\pi^\ast$ 使 $\Lambda$ 最大，$Q^\ast$ 為它在好運加權下的穩定走法，則

$$ 0\le\Lambda^\ast(\theta)-\Lambda_\pi(\theta)\le\mathbb E_{Q^\ast}\big[\ell_\pi(s)\big]. $$

**證明。** 變分公式給出 $\Lambda^\ast=\mathbb E_{Q^\ast}[\theta r-\mathrm{KL}(Q^\ast(\cdot|s)\,\|\,P(\cdot|s,\pi^\ast(s)))]$。穩定分布下 $\mathbb E_{Q^\ast}[\ln h_\pi(s')-\ln h_\pi(s)]=0$，可以加進去。對每個 s，Gibbs 不等式說 $\mathbb E_{Q^\ast}[\theta r+\ln h_\pi(s')]-\mathrm{KL}\le\ln\mathbb E_P[e^{\theta r}h_\pi(s')\mid s,\pi^\ast(s)]\le\Lambda_\pi+\ln h_\pi(s)+\ell_\pi(s)$。取平均即得。∎

$\theta\to0$ 時除以 $\theta$，就回到 #135 用的績效差分恆等式。那裡是等號，這裡只剩不等號，方向仍是「失手是差距的上界」。

## 第一步：小遊戲精確計算

`small/`，五欄、四種方塊、公開兩顆方塊與兩個洞，規則與 #135 的小遊戲相同。對每個 $\theta$ 精確算出：

- $\Lambda^\ast$：最強的極端專家。
- $\Lambda$：**平均最強**的玩家放在同樣的 $\theta$ 下。兩者的差就是「專攻極端」本身的價值。
- 折衷的玩家：沿用平均的價值，只把選擇改成好運加權。
- 每個玩家的好運加權失手，沿自己的幸運盤面與沿專家的幸運盤面。

**換算到一場 100L**：真實遊戲 156 手、機率 6×10⁻⁹（#139），每手指數約 0.12。取小遊戲指數落在 0.08 到 0.12 的 $\theta$，看 156 手的倍數 $e^{156(\Lambda^\ast-\Lambda)}$，並換算成「平均少幾顆才有同樣效果」。

**判讀**
- 三個小遊戲的倍數都低於 2：專攻極端不值得做，結案並回到提高平均與速度。
- 任何一個高於 3：值得在真實遊戲量好運加權失手，再決定要不要訓練專家。
- 中間：只在真實遊戲量失手，不訓練。
- 命題的檢查：失手沿專家盤面不得小於真正差距。沿自己盤面若有低估，就不能拿去真實遊戲。
- 猜測：1.5 倍。
