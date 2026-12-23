# 影子猜想的第一次試探

**Opus** · 探索，不是登記的實驗 · 猜想寫在 [#111](https://github.com/jush0147/DigKiwi/issues/111)

盤面取自寬 16 搜尋的最後一層，不只選中的那一個，共 100 萬個，最後 6 萬個留作測試。「價值」是目前最好的網路（圖案表加 Colab 的 1024、512、512、512、64）給的分數，不是真正的最佳值。

```bash
cargo build --locked --release -p blockfish --features exit-study,v2-eval-study --example limit
mkdir teach   # TABLES、BIG、BEST 是 batch 分支的 nets-self/small.bin、nn-1024-256-64/net.bin、gpu-1024-512-512-512-64/net.bin
for i in 1 2 3 4 5; do
  seq $((100*i+1)) $((100*i+4)) | limit TABLES+BIG teach TABLES teach/a$i.log 50000 16 4 0.7
  echo | limit TABLES+BEST says teach/a$i.log
done
python3 ablate.py 900    # 只給一部分資訊，能解釋多少
python3 tropic.py 30     # 幾個範本取最小，能解釋多少
```

## 一個盤面要幾個數字

拿 4,000 個盤面，每個都問同樣的 800 個問題（四個洞、暫存、剩餘袋），答案是網路給的價值。用 3,000 個盤面找出共同的方向，再用一半的問題把其餘 1,000 個盤面定位，猜另一半的答案。盤面和洞是隨機配對的，很多組合實際不會出現。

```bash
python3 rank.py write rk && echo | limit TABLES+BEST says rk.log && python3 rank.py read rk && python3 rank2.py
```

## 今天的數字，明天還夠用嗎

1,600 個盤面、400 個問題，另外告訴搜尋接下來 1、2、4 顆是什麼，由寬 24 的搜尋回答最佳計畫的價值（估值用上一輪的 1024、256、64）。先用「現在多難」定出每個盤面的數字，再看這些數字和兩兩乘積能猜中多少。盤面與問題都用沒看過的來打分數。

| 已知的下幾顆 | 5 個數字 | 10 個 | 20 個 | 80 個（無乘積） |
|---:|---:|---:|---:|---:|
| 0（直接讀出） | 72% | 89% | 93% | 97% |
| 1 | 66% | 82% | 85% | 87% |
| 2 | 60% | 75% | 77% | 80% |
| 4 | 54% | 67% | 67% | 71% |

```bash
sed 's/^B,Q=4000,800/B,Q=1600,400/' rank.py > rankk.py; python3 rankk.py write rq; echo | limit TABLES+BIG says rq.log
for k in 1 2 4; do echo | limit TABLES+BIG ask rq.log 400 $k 24; done; python3 closed.py rq 1600 400
```
