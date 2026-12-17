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
