# Concept invention: can a learner invent what it cannot see?

**World:** the grid world plus keys and doors. A picked-up key vanishes from view. A door opens
only if you carry a key, which is then used up. No law over visible cells explains the doors.

**Learner (`concept.py`):** Occam law search, plus *concept invention*. When laws keep having
exceptions, it proposes a hidden variable h: a small counter that changes on observed events and
resets each episode. It then **re-derives its laws from scratch with h available** and keeps h only
if the total description (laws + exceptions + concept) gets shorter.

**Built-in assumption:** hidden variables take the form of small event-driven counters.
**Discovered:** which events change h, how many values it has, and which laws use it.

## Results
Invented in 5 of 5 runs (2,000 moves), with no mention of keys or carrying:
> h ∈ {0,1}: +1 on [key→agent ahead], −1 on [door→agent ahead]; used by the laws for self and ahead-1

| Test | Learner (training moves) | Door correct | Door, key carried long* |
|---|---|---:|---:|
| 7×7 worlds | Visible-only laws (2,000) | 77% | 14% |
| | Last-5-events memory (2,000) | 87% | 15% |
| | **Concept inventor (1,000)** | **99.6%** | **97%** |
| | GRU neural net (2,000) | 69% | 6% |
| | GRU neural net (50,000) | 96.6% | 74% |
| 15×15 worlds, 300-step episodes | **Concept inventor (1,000)** | **99.5%** | 83% (5/6) |
| | GRU neural net (50,000) | 96.4% | 28% |

\*More than 10 steps (small worlds) or 50 steps (big worlds) since the key was picked up.

- The inventor needs ~50× less data than the GRU and still beats it, most clearly on long memory.
- In big worlds the invented variable matched the true hidden state on 100% of steps. The one failure
  was an unseen combination (door, gem behind, key carried), not a concept error.
- **Superstition finding:** without the concept, the learner explained the doors with an unrelated
  nearby cell, a "superstitious" law. Inventing the concept only works if old laws can be thrown away
  and re-derived; bolting the concept onto them makes it look too expensive.

Run: `python concept.py` (~1 min) and `python concept_checks.py` (~2.5 min).

## Counting (`counting.py`)
**World:** keys stack (you can carry several), and each door uses one. The learner may invent a switch,
a counter capped at 3 or 4 values, or an unbounded counter. Its laws may use the count h or the
abstraction "h > 0".

Two principled fixes were needed, both forms of Occam's razor:
1. **Among equally small exact laws, prefer the most general one** (the shortest table). Without this,
   the learner memorized "door opens when h = 1, 2, 3…" instead of "door opens when h > 0".
2. **A cap costs information.** "Count, but stop at 3" says more than "count". Charging the cap's bits
   lets the data choose an unbounded counter when nothing argues for a cap.

| Key-rich 11×11 worlds, 150-step episodes (2,000 training moves) | Switch only | **Inventor** |
|---|---:|---:|
| All doors | 92% | **99.1%** |
| Holding ≥2 keys | 89% | **98.6%** |
| Holding more keys than ever seen in training | 90% | **100%** |

Concepts invented, 3 of 3 runs per world, by the same learner:
- **Keys don't stack:** h ∈ {0,1} (a switch). The evidence rules out counting.
- **Keys stack:** an unbounded counter, +1 per key and −1 per door, with doors using **[h > 0]**.

The data decides the concept: a yes/no memory where that is the truth, counting where counting is
the truth. Because laws use the abstraction "holding any key", the learner handles counts it has never seen.
