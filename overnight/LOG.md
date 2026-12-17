# Overnight research log

## 21:30 Starting point
Latest result: the hypothesis-driven scientist ≈ random (2/3 concept right for both). It rarely experimented,
because one odd door event made "no concept" 98% likely and it treated the question as settled. Its rivals
also lacked diversity. Planned fix: choose experiments by expected learning, keep rivals diverse, and stop
only when tests stop teaching anything.

## 21:45 Round 1: does the scientist help if it keeps experimenting?
Director's question: is the scientist tying with random because it quits experimenting too early, or because its tests don't help?
Changes (scientist.py, arm `scientist2`): it no longer quits when one explanation passes 95%; it stops only after 3 refits in a row where
the leader is unchanged and no weight moves by more than 0.05. It keeps one rival per triggering event (diverse rivals), and
planning depth goes from 600 to 3000. Fairness fix: worlds now come from their own random generator, so every arm sees the same worlds.
Success: at 1000 moves, at least 3 more of 8 seeds get the concept right than random, with at least twice the evidence.
Status: sent to the M1 Max (commit 016eb41) at about 21:33. No reply by 21:42, so the laptop is marked UNRESPONSIVE (it is probably waiting for an approval). Running on this Mac from 21:43.

### Round 1 result (the M1 Max did reply: 8 seeds, 21 min; my local duplicate was stopped)
| moves | agent | concept right | door acc | evidence | tests | failed plans |
|---|---|---|---|---|---|---|
| 1000 | random | 2/8 | 0.866 | 2.4 | 0 | 0 |
| 1000 | scientist | 2/8 | 0.866 | 2.4 | 0 | 0 |
| 1000 | scientist2 | 1/8 | 0.821 | 2.4 | 0 | 91.6 |
| 2000 | random | 3/8 | 0.901 | 4.8 | 0 | 0 |
| 2000 | scientist | 5/8 | 0.930 | 5.0 | 10.6 | 34.1 |
| 2000 | scientist2 | 4/8 | 0.905 | 4.4 | 0 | 380 |

**This is the "plain failure" the Director predicted:** scientist2 never found a test. Old scientist 5/8 vs random 3/8 is suggestive but within noise.

**Diagnosis (on this Mac):** the rivals do disagree. At a door, with h = 1, "key" predicts *opens* and every other rival predicts *blocked*.
But the test criterion required the minority to hold more than 10% of the weight, and the weights are extreme
(for example "no concept" 0.997 vs "key" 0.003). So no state ever passed. The stop rule measured weight changes in
absolute terms (≤ 0.05), so it also could never notice a 0.003 → 0.3 shift starting.
**Lesson:** judging a test by how probable the rival is mirrors belief, not curiosity. A cheap test is worth running
while the question is not *decisively* settled.
Laptop status: replied, but on battery at 26%. No long jobs there until it is plugged in, so heavy jobs run on this Mac.
