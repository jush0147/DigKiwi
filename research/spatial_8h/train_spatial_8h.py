#!/usr/bin/env python3
"""
Train 2x2 factorial leaf value networks on 8-hole self-play records (`Rec8H`):
  - mlp_4h    (DENS, 118 bits, 1024-512-512-512-64-1)  [control reproducing #113]
  - mlp_8h    (DEN8, 162 bits, 1024-512-512-512-64-1)  [pure 8-hole info gain]
  - colnet_4h (COL4, 10-col spatial ResNet, C=96, B=4) [pure 2D spatial inductive bias]
  - colnet_8h (COL8, 10-col spatial ResNet, C=96, B=4) [spatial + 8-hole combined]

Exports pure-CPU AVX2 binary weights directly readable by `blockfish::decision::Engine::set_net_bytes`.

Usage:
  python3 train_spatial_8h.py --data data_8h.bin --arm colnet_8h --out colnet_8h.bin --passes 16
"""
import argparse
import os
import struct
import time
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

REC_DTYPE = np.dtype([
    ("cap", "<u8"),
    ("holes", "<u4"),
    ("hand", "u1"),
    ("bag", "u1"),
    ("dug", "u1"),
    ("reset", "u1"),
    ("base_val", "<f4"),
    ("net_val", "<f4"),
])

SWAP_LIST = [0, 1, 2, 4, 3, 6, 5]  # I O T S Z J L -> I O T Z S L J


def compute_td_targets(rec, lam=0.7):
    """Compute exact TD(lambda) targets residual over flux+leaf.bin."""
    n = len(rec)
    v_old = (rec["base_val"].astype(np.float64) + rec["net_val"].astype(np.float64))
    dug = rec["dug"].astype(np.float64)
    reset = rec["reset"]

    # Empirical pace over non-reset transitions
    valid_step = np.zeros(n, dtype=bool)
    valid_step[:-1] = (reset[:-1] == 0)
    pace = dug[1:][valid_step[:-1]].mean()

    adv = np.zeros(n, dtype=np.float64)
    running = 0.0
    for t in range(n - 2, -1, -1):
        if reset[t] != 0:
            running = 0.0
        else:
            delta = (pace - dug[t + 1]) + v_old[t + 1] - v_old[t]
            running = delta + lam * running
            adv[t] = running

    # Exclude last 20 steps before any reset/end so lambda-return is well-formed
    keep = valid_step.copy()
    for t in range(n - 1, -1, -1):
        if reset[t] != 0:
            keep[max(0, t - 12):t + 1] = False

    y = (rec["net_val"].astype(np.float64) + adv).astype(np.float32)
    return y, keep, pace


class DenseMLP(nn.Module):
    """Exact #113 residual MLP supporting 4 holes (DENS, 118 bits) or 8 holes (DEN8, 162 bits)."""
    def __init__(self, h_count=4, widths=(1024, 512, 512, 512, 64)):
        super().__init__()
        self.h_count = h_count
        self.widths = list(widths)
        self.bits = 60 + 11 * h_count + 7 + 7
        self.first = nn.Linear(self.bits, widths[0])
        self.rest = nn.ModuleList(
            nn.Linear(a, b) for a, b in zip(widths, list(widths[1:]) + [1])
        )
        nn.init.zeros_(self.rest[-1].weight)
        nn.init.zeros_(self.rest[-1].bias)

    def make_features(self, cap, holes, hand, bag, flip, swap_t):
        dev = cap.device
        bsz = cap.shape[0]
        cells = (cap[:, None] >> torch.arange(60, device=dev)) & 1
        c = (holes[:, None] >> (torch.arange(self.h_count, device=dev) * 4)) & 15
        b = (bag[:, None] >> torch.arange(7, device=dev)) & 1
        if flip:
            cells = cells.view(bsz, 6, 10).flip(2).reshape(bsz, 60)
            c = torch.where(c < 10, 9 - c, c)
            hand = swap_t[hand]
            b = b[:, swap_t]
        x = torch.zeros(bsz, self.bits, device=dev, dtype=torch.float32)
        x[:, :60] = cells.float()
        h_off = 60 + torch.arange(self.h_count, device=dev) * 11
        x.scatter_(1, h_off[None, :] + c.clamp(max=10), 1.0)
        hand_off = 60 + 11 * self.h_count
        x.scatter_(1, hand_off + hand[:, None], 1.0)
        x[:, hand_off + 7:] = b.float()
        return x

    def forward(self, cap, holes, hand, bag, flip, swap_t):
        x = self.make_features(cap, holes, hand, bag, flip, swap_t)
        x = self.first(x).clamp(0.0, 1.0)
        for i, layer in enumerate(self.rest):
            y = layer(x if i == 0 else F.relu(x))
            x = x + y if i > 0 and y.shape == x.shape else y
        return x[:, 0]

    def export_bin(self, path, state_dict):
        magic = b"DEN8" if self.h_count == 8 else b"DENS"
        sizes = [self.bits] + self.widths + [1]
        layers = ["first"] + [f"rest.{i}" for i in range(len(self.widths))]
        with open(path, "wb") as f:
            f.write(magic)
            f.write(struct.pack(f"<{len(sizes)+1}I", len(layers), *sizes))
            for name in layers:
                w = state_dict[name + ".weight"].detach().cpu().float().numpy().T
                b = state_dict[name + ".bias"].detach().cpu().float().numpy()
                f.write(np.ascontiguousarray(w, dtype="<f4").tobytes())
                f.write(np.ascontiguousarray(b, dtype="<f4").tobytes())


class ColNetBlock(nn.Module):
    def __init__(self, c):
        super().__init__()
        self.dw = nn.Conv1d(c, c, kernel_size=5, padding=2, groups=c)
        self.pw = nn.Linear(c, c)

    def forward(self, h):
        # h: [B, 10, C]
        u = F.relu(self.dw(h.transpose(1, 2)).transpose(1, 2))
        v = self.pw(u)
        return F.relu(h + v)


class ColNet(nn.Module):
    """10-Column Spatial Equivariant Residual ConvNet (exact match to flux/colnet.rs)."""
    def __init__(self, h_count=8, c=96, n_blocks=4, head_hidden=64):
        super().__init__()
        assert c % 8 == 0 and head_hidden % 8 == 0
        self.h_count = h_count
        self.c = c
        self.n_blocks = n_blocks
        self.head_hidden = head_hidden

        self.col_lut = nn.Embedding(64, c)
        self.pos_emb = nn.Parameter(torch.randn(10, c) * 0.02)
        self.hole_emb = nn.Parameter(torch.randn(h_count, c) * 0.02)
        self.hole_unseen = nn.Parameter(torch.randn(h_count, c) * 0.02)
        self.hand_emb = nn.Embedding(7, c)
        self.bag_emb = nn.Parameter(torch.randn(7, c) * 0.02)

        self.blocks = nn.ModuleList([ColNetBlock(c) for _ in range(n_blocks)])
        self.head1 = nn.Linear(4 * c, head_hidden)
        self.head2 = nn.Linear(head_hidden, 1)
        nn.init.zeros_(self.head2.weight)
        nn.init.zeros_(self.head2.bias)

    def forward(self, cap, holes, hand, bag, flip, swap_t):
        dev = cap.device
        bsz = cap.shape[0]
        # Extract 6x10 cap bits -> 10 column patterns in 0..63
        cells = ((cap[:, None] >> torch.arange(60, device=dev)) & 1).view(bsz, 6, 10)
        hcols = (holes[:, None] >> (torch.arange(self.h_count, device=dev) * 4)) & 15
        b_bits = ((bag[:, None] >> torch.arange(7, device=dev)) & 1).float()
        if flip:
            cells = cells.flip(2)
            hcols = torch.where(hcols < 10, 9 - hcols, hcols)
            hand = swap_t[hand]
            b_bits = b_bits[:, swap_t]

        # pats: [B, 10] in 0..63
        pow2 = torch.tensor([1, 2, 4, 8, 16, 32], device=dev, dtype=torch.long).view(1, 6, 1)
        pats = (cells.long() * pow2).sum(dim=1)

        glob = self.hand_emb(hand) + b_bits @ self.bag_emb  # [B, C]
        h = self.col_lut(pats) + self.pos_emb[None, :, :] + glob[:, None, :]  # [B, 10, C]

        # Inject hole embeddings directly into their spatial columns
        for i in range(self.h_count):
            col_i = hcols[:, i]  # [B]
            vis = col_i < 10
            if vis.any():
                # Scatter add hole_emb[i] into column col_i for visible holes
                idx = col_i.clamp(max=9).view(bsz, 1, 1).expand(bsz, 1, self.c)
                src = self.hole_emb[i].view(1, 1, self.c).expand(bsz, 1, self.c) * vis.float().view(bsz, 1, 1)
                h = h.scatter_add(1, idx, src)
            unvis = ~vis
            if unvis.any():
                h = h + self.hole_unseen[i].view(1, 1, self.c) * unvis.float().view(bsz, 1, 1)

        h = F.relu(h)
        for blk in self.blocks:
            h = blk(h)

        # Readout: [mean_x, max_x, h[h0], h[h1]]
        h_mean = h.mean(dim=1)
        h_max = h.max(dim=1).values

        def gather_col(col_t):
            vis = (col_t < 10).float().view(bsz, 1)
            idx = col_t.clamp(max=9).view(bsz, 1, 1).expand(bsz, 1, self.c)
            return h.gather(1, idx).squeeze(1) * vis

        h_h0 = gather_col(hcols[:, 0])
        h_h1 = gather_col(hcols[:, 1])
        pool = torch.cat([h_mean, h_max, h_h0, h_h1], dim=1)
        return self.head2(F.relu(self.head1(pool)))[:, 0]

    def export_bin(self, path, state_dict):
        magic = b"COL8" if self.h_count == 8 else b"COL4"
        def w32(t):
            return np.ascontiguousarray(t.detach().cpu().float().numpy(), dtype="<f4").tobytes()
        with open(path, "wb") as f:
            f.write(magic)
            f.write(struct.pack("<3I", self.c, self.n_blocks, self.head_hidden))
            f.write(w32(state_dict["col_lut.weight"]))
            f.write(w32(state_dict["pos_emb"]))
            f.write(w32(state_dict["hole_emb"]))
            f.write(w32(state_dict["hole_unseen"]))
            f.write(w32(state_dict["hand_emb.weight"]))
            f.write(w32(state_dict["bag_emb"]))
            for i in range(self.n_blocks):
                dw_w = state_dict[f"blocks.{i}.dw.weight"].squeeze(1).T  # [5, C]
                dw_b = state_dict[f"blocks.{i}.dw.bias"]
                pw_w = state_dict[f"blocks.{i}.pw.weight"].T             # [C, C]
                pw_b = state_dict[f"blocks.{i}.pw.bias"]
                f.write(w32(dw_w))
                f.write(w32(dw_b))
                f.write(w32(pw_w))
                f.write(w32(pw_b))
            f.write(w32(state_dict["head1.weight"].T))
            f.write(w32(state_dict["head1.bias"]))
            f.write(w32(state_dict["head2.weight"].squeeze(0)))
            f.write(w32(state_dict["head2.bias"]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", nargs="+", required=True, help="One or more Rec8H .bin files")
    ap.add_argument("--arm", choices=["mlp_4h", "mlp_8h", "colnet_4h", "colnet_8h"], required=True)
    ap.add_argument("--out", required=True, help="Output .bin path")
    ap.add_argument("--passes", type=float, default=16.0)
    ap.add_argument("--batch", type=int, default=8192)
    ap.add_argument("--lr", type=float, default=2.5e-3)
    ap.add_argument("--lam", type=float, default=0.7)
    ap.add_argument("--c", type=int, default=96, help="ColNet channel width (multiple of 8)")
    ap.add_argument("--blocks", type=int, default=4, help="ColNet residual blocks")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    torch.manual_seed(args.seed)
    np.random.seed(args.seed)
    dev = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    use_amp = dev.type == "cuda"
    amp_dtype = torch.bfloat16 if (use_amp and torch.cuda.is_bf16_supported()) else torch.float16

    tr_parts, te_parts = [], []
    for path in args.data:
        rec = np.fromfile(path, dtype=REC_DTYPE)
        y, keep, pace = compute_td_targets(rec, lam=args.lam)
        cut = int(len(rec) * 0.95)
        tr_idx = np.nonzero(keep[:cut])[0]
        te_idx = np.nonzero(keep[cut:])[0] + cut
        tr_parts.append((rec[tr_idx], y[tr_idx]))
        te_parts.append((rec[te_idx], y[te_idx]))
        print(f"Loaded {path}: {len(rec):,} raw, {len(tr_idx):,} train, {len(te_idx):,} val, pace={pace:.5f}")

    def pack(parts):
        r = np.concatenate([p[0] for p in parts])
        y = np.concatenate([p[1] for p in parts])
        return (
            torch.from_numpy(r["cap"].astype(np.int64)).to(dev),
            torch.from_numpy(r["holes"].astype(np.int64)).to(dev),
            torch.from_numpy(r["hand"].astype(np.int64)).to(dev),
            torch.from_numpy(r["bag"].astype(np.int64)).to(dev),
            torch.from_numpy(y).to(dev),
            torch.from_numpy(r["net_val"].copy()).to(dev),
        )

    tr = pack(tr_parts)
    te = pack(te_parts)
    del tr_parts, te_parts

    swap_t = torch.tensor(SWAP_LIST, device=dev, dtype=torch.long)
    shipped_mse = ((te[5] - te[4]) ** 2).mean().item()
    target_var = te[4].var().item()
    print(f"Dataset ready on {dev}: train={len(tr[0]):,}, val={len(te[0]):,} | target_var={target_var:.5f}, shipped_net_mse={shipped_mse:.5f}")

    if args.arm == "mlp_4h":
        net = DenseMLP(h_count=4).to(dev)
    elif args.arm == "mlp_8h":
        net = DenseMLP(h_count=8).to(dev)
    elif args.arm == "colnet_4h":
        net = ColNet(h_count=4, c=args.c, n_blocks=args.blocks).to(dev)
    elif args.arm == "colnet_8h":
        net = ColNet(h_count=8, c=args.c, n_blocks=args.blocks).to(dev)

    n_params = sum(p.numel() for p in net.parameters())
    print(f"Model {args.arm}: {n_params:,} params ({n_params*4/1024:.1f} KB)")

    opt = torch.optim.AdamW(net.parameters(), lr=args.lr, weight_decay=1e-4, fused=(dev.type == "cuda"))
    scaler = torch.amp.GradScaler("cuda", enabled=(use_amp and amp_dtype == torch.float16))
    ema = {k: v.clone() for k, v in net.state_dict().items()}

    def eval_val(max_n=500_000):
        keep_sd = {k: v.clone() for k, v in net.state_dict().items()}
        net.load_state_dict(ema)
        net.eval()
        m = min(max_n, len(te[0]))
        err_s = 0.0
        err_m = 0.0
        with torch.no_grad(), torch.amp.autocast(dev.type, dtype=amp_dtype, enabled=use_amp):
            for i in range(0, m, 16384):
                sl = slice(i, min(i + 16384, m))
                cap, holes, hand, bag, y, _ = [t[sl] for t in te]
                p0 = net(cap, holes, hand, bag, False, swap_t).float()
                p1 = net(cap, holes, hand, bag, True, swap_t).float()
                pm = 0.5 * (p0 + p1)
                err_s += ((p0 - y) ** 2).sum().item()
                err_m += ((pm - y) ** 2).sum().item()
        net.load_state_dict(keep_sd)
        net.train()
        return err_s / m, err_m / m

    n_tr = len(tr[0])
    total_steps = max(1, int(args.passes * n_tr / args.batch))
    t0 = time.time()
    loss_ema = 0.0
    for step in range(1, total_steps + 1):
        frac = step / total_steps
        lr_now = args.lr * min(1.0, step / 500.0) * (0.01 + 0.99 * 0.5 * (1.0 + np.cos(np.pi * frac)))
        for g in opt.param_groups:
            g["lr"] = lr_now
        idx = torch.randint(0, n_tr, (args.batch,), device=dev)
        cap, holes, hand, bag, y, _ = [t[idx] for t in tr]
        flip = (step % 2 == 1)
        with torch.amp.autocast(dev.type, dtype=amp_dtype, enabled=use_amp):
            pred = net(cap, holes, hand, bag, flip, swap_t)
            loss = ((pred.float() - y) ** 2).mean()
        opt.zero_grad(set_to_none=True)
        scaler.scale(loss).backward()
        scaler.step(opt)
        scaler.update()
        with torch.no_grad():
            decay = min(0.999, step / (step + 10.0))
            now = net.state_dict()
            for k in ema:
                ema[k].lerp_(now[k], 1.0 - decay)
            lv = loss.item()
            loss_ema = lv if step == 1 else (0.99 * loss_ema + 0.01 * lv)
        if step % max(1, total_steps // 10) == 0 or step == total_steps:
            vs, vm = eval_val()
            print(
                f"[{args.arm}] step {step}/{total_steps} ({frac*args.passes:.1f}x, {time.time()-t0:.1f}s) "
                f"tr_loss={loss_ema:.5f} val_mse={vs:.5f} val_mirror={vm:.5f} "
                f"(vs shipped {shipped_mse:.5f}, delta={vs-shipped_mse:+.5f})",
                flush=True,
            )

    net.export_bin(args.out, ema)
    print(f"Exported {args.out} ({os.path.getsize(args.out)/1024:.1f} KB)")


if __name__ == "__main__":
    main()
