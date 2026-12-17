# Learning physics like a scientist, not like a corpus

## Thesis
Modern AI gets its competence from huge amounts of passive data and weak priors, fit by
one global gradient. This experiment bets on a different source of intelligence:

1. **Act, don't just watch.** Choose interactions that discriminate between hypotheses.
2. **Assume the world is made of sparse, local, reusable laws.** Each effect depends on
   only a few causes, near where the action happened.
3. **Hunt for symmetries.** Keep the coordinate frame in which the laws are shortest
   (Minimum Description Length). A symmetry found once multiplies every later data point.
4. **Represent knowledge as discrete laws, not weights.** Laws can be read, checked,
   and applied to situations of any size.

## The Causal Rule Discoverer (`crd.py`)
- **Locality radius** starts at 1. It widens only when an observation shows a change farther away.
- **Occam search:** for every cell in the neighbourhood, it searches exhaustively for the
  smallest set of input cells (≤3) that perfectly predicts that cell's next value.
- **Frames compete:** "absolute" coordinates vs. "action-aligned" coordinates (the action
  always points forward). The frame with the lower description length wins.
- **Curiosity = disagreement:** the agent takes the action where equally simple laws
  disagree, or where the situation has never been seen.
- No gradients, no backprop, no pretraining. It uses counts, set search, and MDL.

## World (`world.py`)
A grid with walls, boxes, gems, and holes. The hidden laws: walk, collect gems, push boxes,
fill holes with boxes, get blocked. Training worlds are 7×7. The OOD test uses 15×15 worlds
with roughly twice the object density.

## Results (`run_experiment.py`, 3 seeds, Apple M1 CPU)
Metric: exact prediction of the entire next frame, on steps where the agent touches something.

| interactions | CRD active (OOD) | CRD random (OOD) | CNN (OOD) | CNN + rotation aug (OOD) |
|---:|---:|---:|---:|---:|
| 25   | 0.69 | 0.71 | 0.00 | 0.00 |
| 100  | 0.90 | 0.87 | 0.00 | 0.00 |
| 400  | 0.99 | 0.99 | 0.07 | 0.32 |
| 800  | **1.00** | 0.99 | 0.21 | 0.46 |
| 1600 | 1.00 | 1.00 | 0.44 | 0.72 |

In-distribution at 1600 interactions: CRD 1.00, CNN 0.81, CNN + aug 0.92.
Compute per seed: CRD takes 2–12 s in total, the CNN about 6 min.

These are the laws it discovered, with zero exceptions, in the action-aligned frame, R=2:
```
next[self]        <- f(ahead1, ahead2)
next[ahead1]      <- f(ahead1, ahead2)
next[ahead2]      <- f(ahead1, ahead2)
everything else   <- unchanged
```
This is the true physics, and it is human-readable.

## Experiment 2: does curiosity matter? (`curiosity_experiment.py`)
The training worlds are sparse 11×11 grids with few boxes or holes and 100-step episodes,
so rare events have to be set up on purpose. The test is the same dense 15×15 OOD world.
Results are means over 5 seeds.

| interactions | random | novelty (places) | greedy (1-step doubt) | imagination (plans to doubt) |
|---:|---:|---:|---:|---:|
| 100  | 0.76 | 0.60 | 0.78 | **0.83** |
| 200  | 0.82 | 0.75 | 0.83 | **0.92** |
| 400  | 0.85 | 0.82 | 0.89 | **0.98** |
| 800  | 0.90 | 0.88 | 0.91 | **0.99** |
| 3200 | 0.96 | 0.95 | 0.99 | **1.00** |

Median step at which "box pushed into hole" first happened: imagination 122, random 529
(never, in 1 of 5 runs), novelty 653 (never, in 1 of 5), greedy 601.
By 400 steps, the imagination agent had found all 5 kinds of box interaction in every run.

**Takeaway:** curiosity pays off when it is aimed at *gaps in the agent's own theory* and
backed by *planning inside its own learned model*. Curiosity about new places performed
worse than random. The cost is compute: the planner takes about 145 s per run, versus about 3 s for random.

## Honest caveats
- **The priors do much of the work.** Locality, "I am the cause," discrete cells, candidate
  frames, and ≤3-input laws are all built-in hypothesis spaces. The claim is not that it
  needs no priors. The claim is that a few *general* structural priors, plus search, beat
  data volume.
- **In Experiment 1, active learning did not clearly beat random play** because the world was small and crowded. Experiment 2 tests a world with rare events, where it does.
- The world is deterministic, fully observable, and discrete. Noise, hidden state, and
  continuous perception are the real frontier.
- The CNN was not tuned heavily (fixed 3000 Adam steps).

## Next experiments
1. **Rare-event worlds:** chain reactions and keys and doors, where curiosity should win
   by orders of magnitude.
2. **Hidden state:** let laws reference "invented" variables, such as memory or an
   object's identity over time. Allow the agent to posit unobserved causes when no
   ≤K law fits.
3. **Learned frames:** instead of being given candidate frames, it searches over
   transformations (rotations, reflections, translations, object-centric frames) for
   the shortest description.
4. **Noise:** replace "zero exceptions" with MDL-weighted exceptions, which is already in the code.
5. **Compositional transfer:** train in a world with boxes, then add a new object type
   and measure how few interactions it takes to learn one new law.

## Run
```
python3 -m venv .venv && .venv/bin/pip install numpy torch
.venv/bin/python run_experiment.py && .venv/bin/python summarize.py
```
