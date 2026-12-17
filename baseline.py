"""Conventional baseline: a fully-convolutional network trained by backprop."""
import numpy as np
import torch
import torch.nn as nn
from world import N_TYPES

torch.set_num_threads(4)


def to_input(g, a):
    x = np.zeros((N_TYPES + 4,) + g.shape, np.float32)
    x[g.astype(np.int64), np.arange(g.shape[0])[:, None], np.arange(g.shape[1])] = 1
    x[N_TYPES + a] = 1
    return x


class CNN(nn.Module):
    def __init__(self, width=64):
        super().__init__()
        self.net = nn.Sequential(
            nn.Conv2d(N_TYPES + 4, width, 3, padding=1), nn.ReLU(),
            nn.Conv2d(width, width, 3, padding=1), nn.ReLU(),
            nn.Conv2d(width, width, 3, padding=1), nn.ReLU(),
            nn.Conv2d(width, N_TYPES, 1))

    def forward(self, x):
        return self.net(x)


def augment_rot(data):
    """Hand the network the rotation symmetry by data augmentation (an injected prior)."""
    out = []
    for g, a, g2 in data:
        for k in range(4):
            # np.rot90 by k (counter-clockwise) maps action a -> (a - k) mod 4
            out.append((np.rot90(g, k).copy(), (a - k) % 4, np.rot90(g2, k).copy()))
    return out


def train_cnn(data, seed, steps=3000, batch=64, augment=False):
    torch.manual_seed(seed)
    if augment:
        data = augment_rot(data)
    X = torch.tensor(np.stack([to_input(g, a) for g, a, _ in data]))
    Y = torch.tensor(np.stack([g2 for _, _, g2 in data]).astype(np.int64))
    model = CNN()
    opt = torch.optim.Adam(model.parameters(), lr=1e-3)
    gen = torch.Generator().manual_seed(seed)
    for _ in range(steps):
        idx = torch.randint(len(X), (min(batch, len(X)),), generator=gen)
        loss = nn.functional.cross_entropy(model(X[idx]), Y[idx])
        opt.zero_grad()
        loss.backward()
        opt.step()
    return model


@torch.no_grad()
def predict_batch(model, items):
    X = torch.tensor(np.stack([to_input(g, a) for g, a in items]))
    return model(X).argmax(1).numpy()
