"""Perception from pixels, no labels: RGB frame -> grid of perceived objects (shape class, colour).
1. Cell size: smallest period p (4..32) at which the image best matches itself shifted by p (autocorrelation), along x and y.
2. Each p x p tile: background = black-ish; mask = pixels differing from the tile's darkest colour; colour = most common non-dark RGB.
3. Shape class = hash of the binarised mask (colour-free); identical masks -> same class. Classes are discovered, not given.
Scored against the true grid only for evaluation."""
import numpy as np


def cell_size(img, lo=4, hi=40):
    """Smallest period whose self-match error dips well below its neighbours (repeating tile structure)."""
    g = img.astype(float).mean(2)
    err = {p: np.abs(g[:, p:] - g[:, :-p]).mean() + np.abs(g[p:, :] - g[:-p, :]).mean() for p in range(lo - 1, min(hi, g.shape[0] // 2) + 1)}
    dip = {p: (err[p - 1] + err[p + 1]) / 2 - err[p] for p in range(lo, min(hi, g.shape[0] // 2))}
    best = max(dip.values())
    return min(p for p, d in dip.items() if d >= 0.6 * best)


def tiles(img, p):
    """(x, y) -> (shape class, main colour, second colour). Masks are pixels clearly above black, inside the tile border."""
    H, W = img.shape[0] // p, img.shape[1] // p
    out = {}
    inner = np.zeros((p, p), bool); inner[1:-1, 1:-1] = True
    for y in range(H):
        for x in range(W):
            t = img[y * p:(y + 1) * p, x * p:(x + 1) * p].reshape(-1, 3).astype(int)
            lum = t.sum(1)
            # object pixels: at least half as bright as the tile's brightest pixel (colour-independent; handles anti-aliased edges)
            mask = (lum > max(60, 0.5 * lum[inner.ravel()].max())) & inner.ravel()
            if mask.sum() == 0:
                out[(x, y)] = ("empty", (0, 0, 0), (0, 0, 0)); continue
            vals, cnt = np.unique(t[mask], axis=0, return_counts=True)
            order = np.argsort(-cnt)
            c1 = tuple(int(v) for v in vals[order[0]])
            c2 = tuple(int(v) for v in vals[order[1]]) if len(order) > 1 and cnt[order[1]] >= 2 else (0, 0, 0)
            out[(x, y)] = (hash(mask.reshape(p, p).tobytes()), c1, c2)
    return out
