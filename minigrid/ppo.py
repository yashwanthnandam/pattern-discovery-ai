"""PPO baseline (standard model-free RL) on BabyAI-UnlockLocalDist with the SAME colour split as our learner:
train only on levels whose objects all have training colours; test zero-shot on levels whose locked door has an unseen colour.
Input: the standard 7x7x3 symbolic egocentric observation (embedded), small conv net, CPU. Reports success vs frames."""
import os, sys, time
import numpy as np
import torch, torch.nn as nn
import gymnasium as gym
import minigrid  # noqa
from minigrid.core.constants import COLOR_TO_IDX

TRAIN, TEST = {0, 1, 2, 3}, {4, 5}
SAMPLE = True   # standard MiniGrid evaluation samples from the policy (argmax policies loop)


class ColourSplit(gym.Wrapper):
    def __init__(self, env, mode):
        super().__init__(env); self.mode = mode

    def reset(self, **kw):
        while True:
            obs, info = self.env.reset(**kw); kw.pop("seed", None)
            objs = [o for o in self.env.unwrapped.grid.grid if o is not None and o.type in ("key", "door", "ball", "box")]
            door = [o for o in objs if o.type == "door" and o.is_locked]
            cols = {COLOR_TO_IDX[o.color] for o in objs}
            if self.mode == "train" and cols <= TRAIN:
                return obs, info
            if self.mode == "test" and door and COLOR_TO_IDX[door[0].color] in TEST:
                return obs, info


def make(mode):
    from minigrid.wrappers import ImgObsWrapper
    return lambda: ImgObsWrapper(ColourSplit(gym.make("BabyAI-UnlockLocalDist-v0"), mode))


class Net(nn.Module):
    def __init__(self):
        super().__init__()
        self.emb = nn.Embedding(32, 8)
        self.conv = nn.Sequential(nn.Conv2d(24, 32, 2), nn.ReLU(), nn.Conv2d(32, 64, 2), nn.ReLU(), nn.Flatten())
        self.pi = nn.Sequential(nn.Linear(64 * 25, 128), nn.ReLU(), nn.Linear(128, 7))
        self.v = nn.Sequential(nn.Linear(64 * 25, 128), nn.ReLU(), nn.Linear(128, 1))

    def forward(self, x):
        x = torch.as_tensor(x, dtype=torch.long)
        x = x + torch.tensor([0, 11, 22])                       # separate embeddings for type/colour/state
        h = self.emb(x).flatten(3).permute(0, 3, 1, 2)          # B, 24, 7, 7
        h = self.conv(h)
        return self.pi(h), self.v(h).squeeze(-1)


def evaluate(net, mode, n=100):
    env = make(mode)(); ok = 0
    for i in range(n):
        o, _ = env.reset(seed=10_000 + i); done = False
        while not done:
            with torch.no_grad():
                logits, _ = net(o[None])
            a = int(torch.distributions.Categorical(logits=logits).sample()) if SAMPLE else int(logits.argmax(-1))
            o, r, term, trunc, _ = env.step(a)
            done = term or trunc
        ok += int(r > 0)
    return ok / n


def train(frames, seed, n_env=16, T=128):
    torch.manual_seed(seed)
    envs = gym.vector.SyncVectorEnv([make("train") for _ in range(n_env)])
    net = Net(); opt = torch.optim.Adam(net.parameters(), 7e-4)
    o, _ = envs.reset(seed=seed); done_frames = 0; t0 = time.time(); log = []
    ep_ret = []
    while done_frames < frames:
        O, A, LP, V, R, D = [], [], [], [], [], []
        for _ in range(T):
            with torch.no_grad():
                logits, v = net(o)
            dist = torch.distributions.Categorical(logits=logits); a = dist.sample()
            o2, r, term, trunc, _ = envs.step(a.numpy())
            O.append(o); A.append(a); LP.append(dist.log_prob(a)); V.append(v); R.append(torch.tensor(r, dtype=torch.float32))
            D.append(torch.tensor(term | trunc, dtype=torch.float32)); ep_ret += list(r[term | trunc])
            o = o2
        with torch.no_grad():
            _, v_last = net(o)
        adv = torch.zeros(T, n_env); last = torch.zeros(n_env)
        for t in reversed(range(T)):
            nv = v_last if t == T - 1 else V[t + 1]
            delta = R[t] + 0.99 * nv * (1 - D[t]) - V[t]
            last = delta + 0.99 * 0.95 * (1 - D[t]) * last; adv[t] = last
        ret = adv + torch.stack(V)
        Ob = np.concatenate(O); Ab = torch.cat(A); LPb = torch.cat(LP); ADV = adv.flatten(); RET = ret.flatten()
        ADV = (ADV - ADV.mean()) / (ADV.std() + 1e-8)
        for _ in range(4):
            idx = torch.randperm(len(Ab))
            for s in range(0, len(Ab), 256):
                b = idx[s:s + 256]
                logits, v = net(Ob[b.numpy()])
                dist = torch.distributions.Categorical(logits=logits)
                ratio = (dist.log_prob(Ab[b]) - LPb[b]).exp()
                pl = -torch.min(ratio * ADV[b], ratio.clamp(0.8, 1.2) * ADV[b]).mean()
                loss = pl + 0.5 * ((v - RET[b]) ** 2).mean() - 0.01 * dist.entropy().mean()
                opt.zero_grad(); loss.backward(); nn.utils.clip_grad_norm_(net.parameters(), 0.5); opt.step()
        done_frames += T * n_env
        if len(log) == 0 or done_frames // 100_000 > log[-1][0] // 100_000:
            sr = float(np.mean([x > 0 for x in ep_ret[-200:]])) if ep_ret else 0.0
            log.append((done_frames, sr, time.time() - t0))
            print(f"seed {seed} frames {done_frames} train success (last 200 eps) {sr:.2f}  {time.time() - t0:.0f}s", flush=True)
    return net, log


if __name__ == "__main__":
    frames = int(sys.argv[1]); seed = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    torch.set_num_threads(int(os.environ.get("THREADS", 2)))
    net, log = train(frames, seed)
    print(f"seed {seed} FINAL: train-colour levels success {evaluate(net, 'train'):.2f} | UNSEEN-colour door levels success {evaluate(net, 'test'):.2f}")
