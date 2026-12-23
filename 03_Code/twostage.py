"""Two-stage recommender used by EXP01 and EXP02: a two-tower retriever, then a NeuMF re-ranker.

Stage 1  user tower = MLP over the firm's past ratings, item tower = embedding, score = dot product + item bias.
Stage 2  NeuMF (GMF branch + MLP branch) scores only the retrieved candidates.
Both stages use a listwise softmax loss. The user tower reads a history instead of a firm ID, so a firm without
history can be scored. Input is limited to years up to the cutoff; validation and test both use cutoff FY2023."""
import time
from itertools import product

import numpy as np
import torch
from torch import nn

import common

torch.set_num_threads(2)
YEARS = np.arange(2020, 2026)
CUTOFF, SLOTS = 2023, 3
SEEDS = (1,) if common.SMOKE else (1, 2, 3)
GRID = [(16, 1e-3)] if common.SMOKE else list(product((8, 32), (1e-4, 1e-2)))      # dimension, weight decay
EPOCHS, EVERY, PATIENCE, LR = (60 if common.SMOKE else 300), 10, 6, 0.01


class Data:
    """Firm x year x item values (NaN = unknown) and the matching inputs for any (firm, target year, cutoff)."""

    def __init__(self, firms, values, gains, features=None, item_info=None, history="sequence"):
        self.firms, self.H, self.G = firms, values, gains            # values in [0, 1]; gains >= 0, NaN = no label
        self.F, self.history = features, history                    # F: firm x year x feature, already 0-filled
        self.n = values.shape[2]
        self.info = np.eye(self.n) if item_info is None else item_info

    def inputs(self, f, t, c):
        """User vector and firm-item features. Slot 0 is the most recent year not after the cutoff."""
        H = np.where(YEARS[None, :, None] <= np.asarray(c)[:, None, None], self.H[f], np.nan)
        known, val = np.isfinite(H), np.nan_to_num(H)
        n_known = known.sum(1)
        mean = val.sum(1) / np.maximum(n_known, 1)
        pair = [mean, n_known / 4]
        if self.history == "sequence":
            seen, last = known.any(2), []
            order = np.argsort(np.where(seen, YEARS, -1), axis=1, kind="stable")[:, ::-1][:, :SLOTS]
            for k in range(SLOTS):
                j, r = order[:, k], np.arange(len(f))
                ok = seen[r, j][:, None]
                pair += [val[r, j] * ok, known[r, j] * ok]
                last.append(np.where(ok[:, 0], np.asarray(t) - YEARS[j], 0) / 5)
            user = np.concatenate([*pair, np.column_stack(last)], 1)
        else:
            user = np.concatenate(pair, 1)
        if self.F is not None:                                      # latest profile not after the cutoff
            ok = (np.abs(self.F[f]).sum(2) > 0) & (YEARS[None] <= np.asarray(c)[:, None])
            j = np.where(ok, YEARS, -1).argmax(1)
            user = np.concatenate([user, self.F[f, j] * ok.any(1)[:, None], self.static[f]], 1)
        return torch.tensor(user, dtype=torch.float32), torch.tensor(np.stack(pair, 2), dtype=torch.float32)

    def training_rows(self):
        """Targets FY2021-2023 with a one-year and a two-year gap, plus an empty history for new firms."""
        f, y = np.nonzero(np.isfinite(self.G[:, :4]).any(2))
        rows = [(f, YEARS[y], YEARS[y] - g) for g in (1, 2)] + [(f, YEARS[y], np.full(len(f), 2019))]
        return [np.concatenate(x) for x in zip(*rows)], np.concatenate([y] * 3)


def listwise(score, gain, allowed):
    """Softmax cross-entropy against the normalised gains, over labelled and allowed items."""
    ok = torch.isfinite(gain) & allowed
    g = torch.where(ok, gain, torch.zeros_like(gain))
    use = (g.sum(1) > 0) & (ok.sum(1) > 1)
    logp = torch.log_softmax(torch.where(ok, score, torch.full_like(score, -1e9)), 1)
    return -((g / g.sum(1, keepdim=True).clamp_min(1e-9)) * logp)[use].sum(1).mean()


class TwoTower(nn.Module):
    def __init__(self, n_user, n_pair, info, d):
        super().__init__()
        self.user = nn.Sequential(nn.Linear(n_user, 64), nn.ReLU(), nn.Dropout(0.2), nn.Linear(64, d))
        self.item, self.bias = nn.Linear(info.shape[1], d, bias=False), nn.Linear(info.shape[1], 1, bias=False)
        self.register_buffer("info", torch.tensor(info, dtype=torch.float32))

    def forward(self, user, pair):
        return self.user(user) @ self.item(self.info).T + self.bias(self.info).T


class NeuMF(nn.Module):
    def __init__(self, n_user, n_pair, info, d):
        super().__init__()
        self.gu, self.gi = nn.Linear(n_user, d), nn.Linear(info.shape[1], d, bias=False)
        self.mu, self.mi = nn.Linear(n_user, d), nn.Linear(info.shape[1], d, bias=False)
        self.mlp = nn.Sequential(nn.Linear(2 * d + n_pair, 32), nn.ReLU(), nn.Dropout(0.2), nn.Linear(32, 16), nn.ReLU())
        self.out = nn.Linear(d + 16, 1)
        self.register_buffer("info", torch.tensor(info, dtype=torch.float32))

    def forward(self, user, pair):
        n = len(self.info)
        gmf = self.gu(user)[:, None] * self.gi(self.info)[None]
        x = torch.cat([self.mu(user)[:, None].expand(-1, n, -1), self.mi(self.info)[None].expand(len(user), -1, -1), pair], 2)
        return self.out(torch.cat([gmf, self.mlp(x)], 2))[..., 0]


def top_c(score, c):
    """Mask of the c best items per row."""
    keep = torch.zeros_like(score, dtype=torch.bool)
    return keep.scatter(1, score.topk(c, 1).indices, True)


def fit(kind, data, evaluate, d, wd, seed, stage1=None, c=None):
    """Train one stage. evaluate(predict) returns the validation NDCG@3, which picks the epoch."""
    torch.manual_seed(seed)
    (f, t, cut), y = data.training_rows()
    user, pair = data.inputs(f, t, cut)
    gain = torch.tensor(data.G[f, y], dtype=torch.float32)
    allowed = torch.ones_like(gain, dtype=torch.bool) if stage1 is None else top_c(stage1.raw(user, pair), c)
    net = kind(user.shape[1], pair.shape[2], data.info, d)
    opt = torch.optim.AdamW(net.parameters(), LR, weight_decay=wd)
    best, state, wait, start = -1, None, 0, time.time()
    for e in range(1, EPOCHS + 1):
        net.train()
        opt.zero_grad()
        listwise(net(user, pair), gain, allowed).backward()
        opt.step()
        if e % EVERY == 0:
            m = Fitted(net, data, stage1, c)
            v = evaluate(m)
            if v > best + 1e-9:
                best, state, wait, epoch = v, {k: x.clone() for k, x in net.state_dict().items()}, 0, e
            else:
                wait += 1
                if wait >= PATIENCE:
                    break
    net.load_state_dict(state)
    m = Fitted(net, data, stage1, c)
    m.val, m.epoch, m.seconds = best, epoch, time.time() - start
    m.parameters = sum(x.numel() for x in net.parameters())
    return m


class Fitted:
    def __init__(self, net, data, stage1=None, c=None):
        self.net, self.data, self.stage1, self.c = net, data, stage1, c

    @torch.no_grad()
    def raw(self, user, pair):
        self.net.eval()
        return self.net(user, pair)

    def scores(self, f, t):
        """Scores for firms f in year t from data up to FY2023. Items outside the candidates rank below all candidates."""
        f, t = np.asarray(f), np.asarray(t)
        user, pair = self.data.inputs(f, t, np.full(len(f), CUTOFF))
        s = torch.log_softmax(self.raw(user, pair), 1)
        if self.stage1 is not None:
            first = torch.log_softmax(self.stage1.raw(user, pair), 1)
            s = torch.where(top_c(first, self.c), s, first - 1e3)
        return s.numpy().astype(float)


def tune(kind, data, evaluate, stage1=None, c=None):
    """Grid search on validation with every seed. stage1 is a dict seed -> retriever. Returns the chosen fits and the grid."""
    fits = {(d, wd, q): fit(kind, data, evaluate, d, wd, q, stage1 and stage1[q], c) for d, wd in GRID for q in SEEDS}
    mean = {g: np.mean([fits[(*g, q)].val for q in SEEDS]) for g in GRID}
    g = max(mean, key=mean.get)
    rows = [{"stage": kind.__name__, "dim": k[0], "weight_decay": k[1], "seed": k[2], "best_epoch": m.epoch, "val_NDCG@3": m.val,
             "seconds": m.seconds, "parameters": m.parameters} for k, m in fits.items()]
    return {q: fits[(*g, q)] for q in SEEDS}, g, rows
