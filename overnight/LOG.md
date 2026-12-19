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

## 22:00 Round 1b: fixing the scientist (scientist3)
Two more bugs, found by looking inside it:
1. **The "key" rival didn't use the key.** When a rival's laws were re-derived, Occam picked a superstitious visible cell
   instead of the hidden variable, so the rival predicted exactly what "no concept" predicted. Fix: a rival hypothesis
   "the hidden variable matters" must use the hidden variable in its laws (`occam_forced`).
2. **Curiosity was weighing rivals by the simplicity prior.** "No concept + 1 exception" beat "key concept, 0 exceptions"
   by 88 bits purely because of table size, so the question looked settled. Fix: for choosing experiments, weigh rivals
   by evidence only (exceptions × log2 n bits). The question counts as settled when the belief leader is also the evidence
   leader and leads by ≥ 20 bits. Plans that find nothing trigger a 20-move cooldown, for speed.
Smoke test, seed 4 (random never got it): 46 tests, concept right by 1000 moves.
Running 8 seeds on this Mac (the laptop is on battery).

### Round 1b result (8 seeds, this Mac, about 12 min)
| moves | agent | concept right | door acc | evidence | tests |
|---|---|---|---|---|---|
| 1000 | random | 2/8 | 0.866 | 2.4 | 0 |
| 1000 | scientist3 | 3/8 | 0.872 | 2.6 | 11.6 |
| 2000 | random | 3/8 | 0.901 | 4.8 | 0 |
| 2000 | scientist3 | 5/8 | 0.918 | 5.0 | 18.8 |

The scientist is never worse on any seed and wins 2 (seeds 2 and 4), but this is far below the success bar (+3 at 1000 and 2× evidence).
It runs about 19 tests, yet decisive evidence barely rises (5.0 vs 4.8). So most "tests" are not door-while-carrying-a-key, or they are cut short.
Seeds 0, 1 and 7: no tests worth noting, probably because they never saw an anomaly to wonder about.
Meaning: curiosity now helps a little and never hurts, but the bottleneck appears to be (a) never seeing the first anomaly, and (b) tests not hitting the decisive situation.

## 22:15 Round 2: where do the scientist's tests go? (Director: diagnose, then fix)
- Test-ending log (seeds 2–4): almost all tests end at a door while NOT carrying a key ("undecisive" by my label). None were cut short by refits or episode ends.
- The Director's suspected bug (rival memories not replayed after a refit in scientist3) was real but changed nothing measurable. Fixed anyway.
- **Real cause:** those tests were *informative*. Each one refuted a wrong variant (for example "key, never used up" or "hole matters").
  But the rival list only refreshed at refits (every 200 moves), so the agent repeated the same already-answered test
  dozens of times: seed 2 ran 57 tests, about 56 of them repeats.
- Fix: a rival whose prediction fails a test is refuted at once: removed now and banned from future lists.
- Result (seeds 2–4): seed 2 went from 57 tests to **1** (decisive); seed 4 from 46 to **5** (2 decisive). Correctness is unchanged (all right).
**Lesson:** a scientist must update on each experiment's result before choosing the next one. Batch updating wastes experiments.
Running all 8 seeds now.

### Round 2 result (8 seeds, about 13 min)
scientist3 with immediate refutation: concept right 2/8 at 1000 and **5/8 at 2000** (random 2/8, 3/8). Evidence 5.0 (random 4.8). Tests: 8.5 per run (it was 18.8).
Per seed: seed 2 needed 1 test, seed 4 needed 5 tests (6 rivals refuted). Seed 5 still ran 62 undecisive tests (one rival is never refuted; probably the
"no concept" rival, which I exempt from refutation). Seeds 0, 1 and 7: no tests and concept wrong. Seeds 1 and 7 *did* see 5 decisive events, yet the
learner still did not adopt the exact concept. That points to the learner (superstitious variants like "+key, −wall"), not to curiosity.
**Director's pre-set criterion: evidence < 7, so pivot.** Curiosity is now efficient but not the bottleneck in these worlds; the learner's handling of thin evidence is.

## 22:28 Round 3: why does the learner pick the wrong concept? (diagnostic only, `concepts/why_wrong.py`, 13 s)
On the random-play data of the 5 seeds that ended "wrong" at 2000 moves. Scientist seeds 0, 1 and 7 ran 0 tests, so their data is identical.
| seed | chosen | bits: none / chosen / TRUE | discriminating steps | "door after a key was used up" episodes | label |
|---|---|---|---|---|---|
| 0 | no concept | 538 / 538 / **403** | – | 0 | **B: search miss.** The true concept is 135 bits shorter, but invention only runs when laws have exceptions, and here they had 0 |
| 1 | +key, never used up | 472 / 472 / 472 | 0 | 0 | **A: data can't tell** (exact tie) |
| 2 | +key, −box (counter) | 688 / 445 / 451 | 1 | 1 | A/C borderline: both 0 exceptions, 5 bits apart, 1 ambiguous step |
| 4 | +key, −box | 614 / 421 / 421 | 0 | 0 | **A: tie** |
| 7 | +key, never used up | 616 / 403 / 421 | 0 | 0 | **A: data can't tell** (no counter-evidence; the simpler variant wins) |

**Meaning:**
1. Most "failures" are not errors. The data never showed a key being used up and then another door, so "key, never used up" fits the
   evidence exactly as well as the truth. Those learners are *right given what they saw*. My exact-text "concept right" metric overstated failure.
2. A real gap (seed 0): invention is triggered only by *exceptions*. Here a concept would have made the laws 135 bits shorter with no exceptions at all,
   but it was never considered. Invention should also be triggered by *compression*, not just by failure.
3. The informative experiment for the remaining ambiguity is long: pick up a key, open a door, then face *another* door. That is exactly the
   "used up?" test curiosity should plan for, but only once it treats tied rivals as unsettled.

## 22:33 Round 4: invention triggered by compression, not only by exceptions (`concept.py` COMPRESS_TRIGGER, `round4.py`, 36 s)
Same random-play data for 8 seeds (2000 moves). Held-out dense test: 1199 door steps, of which 169 are *decisive* (facing a door after a key was already used up this episode).
| learner | exact concept | door accuracy | decisive accuracy |
|---|---|---|---|
| visible laws only | 0/8 | 0.728 | 0.690 |
| old inventor (exceptions trigger) | 3/8 | 0.898 | 0.733 |
| **new inventor** (exceptions OR compression) | 3/8 | **0.918** | 0.712 |
- Seed 0 now invents a key concept (it was "no concept"), so the success criterion is met. It picked the tied "key, never used up" variant,
  so its door accuracy rises but its decisive accuracy falls (0.78 → 0.61).
- Control world (no keys or doors), 3 seeds: **no spurious concept**. No regressions: concept.py is still 5/5 exact; counting.py is still an unbounded counter, 3/3.
**Key insight from the new metric:** the "honest ties" of Round 3 are *not harmless*. The "key never used up" variants score 0.31–0.61 on
decisive cases, against 0.99 for the exact concept. The data couldn't tell them apart, but the world can. That is exactly what curiosity should resolve:
the open question for the scientist is now "is the key used up?", and testing it takes a long plan (key → door → another door).

## 22:45 Round 5: can curiosity resolve "is the key used up?" (scientist4)
Director's diagnosis from the code: scientist3 couldn't even ask this, because (a) exact ties have no exceptions, so no rivals, and (b) only one rival per trigger event.
**scientist4:** the rivals are the learner's own concept plus every variant with the same trigger and a different (or no) reset event,
kept within 20 bits and with equal evidence. Imagination uses the leading rival's hidden value, so it *can* imagine walking through a door.
Immediate refutation is kept. The main score is now decisive accuracy (doors after a key was used up).
Smoke test on the tie seeds (2000 moves):
| seed | random: decisive / concept | scientist4: decisive / concept | tests (refuted) |
|---|---|---|---|
| 1 | 0.31 / key never used up | **0.99 / exact** | 5 (2) |
| 7 | 0.61 / key never used up | **0.94 / exact** | 11 (11) |
Running 8 seeds × {random, scientist4}.

### Round 5 result (8 seeds, about 5 min): curiosity clearly helps
| moves | agent | exact concept | door acc | **decisive acc** | tests per run |
|---|---|---|---|---|---|
| 500 | random | 0/8 | 0.747 | 0.723 | 0 |
| 500 | scientist4 | 3/8 | 0.808 | 0.811 | 3.1 |
| 1000 | random | 2/8 | 0.854 | 0.826 | 0 |
| 1000 | scientist4 | 5/8 | 0.895 | 0.917 | 5.8 |
| 2000 | random | 3/8 | 0.918 | 0.712 | 0 |
| 2000 | **scientist4** | **8/8** | **0.963** | **0.981** | 7.6 |
Per seed at 2000, decisive accuracy random → scientist4: 0.61→0.94, 0.31→0.99, 0.72→0.99, 0.99→0.99, 0.47→0.99, 0.99→0.99, 0.99→0.99, 0.61→0.94.
- The Director's success bar is met: decisive ≥ 0.90 (0.981), all tie seeds exact. One small blemish against "no seed's door accuracy below random":
  seeds 3 and 6 lose 0.005–0.006 door accuracy (0.977→0.972, 0.981→0.975). That is within noise, but noted.
- Only about 8 experiments per run, and about 1 per run actually reached "door after a key was used up". A handful of well-chosen experiments is enough.
- Both arms use the same learner (with the compression trigger), the same worlds and the same seeds.
**Caveat (important):** the whole curiosity design was debugged on seeds 0–7. It needs an out-of-sample check on fresh seeds before it counts.

## 22:50 Round 6: out-of-sample check plus a door-seeking control
Fresh seeds 100–107, never used during debugging, so the worlds are new too. scientist4 and the learner are unchanged.
New control `doorseek`: the same learner and the same 70% gate, but it just walks to the nearest door (no hypotheses), with a 20-move cooldown per trip.
Success: scientist4 decisive ≥ 0.90 and ≥ random + 0.15, ≥ random on 7 of 8 seeds, ≥ doorseek + 0.10. Failure: < 0.85 means it overfit seeds 0–7; doorseek within 0.05 means it is just door-seeking.
Running 24 jobs on this Mac.

### Round 6 result (fresh seeds 100–107, about 8 min): it generalises, but a door-seeking control nearly matches it
| at 2000 moves | exact | door acc | **decisive acc** | directed trips/tests |
|---|---|---|---|---|
| random | 5/8 | 0.902 | 0.786 | 0 |
| **scientist4** | 7/8 | 0.940 | **0.954** | 6.6 |
| doorseek (control) | 7/8 | 0.944 | 0.913 | 68 |
Per seed, decisive (random / scientist4 / doorseek): 100: .99/.99/.54 · 101: .95/.94/.95 · 102: .94/**.83**/.95 · 103: .47/.99/.94 · 104: .94/.94/.99 · 105: .94/.94/.95 · 106: .31/.99/.99 · 107: .75/.99/.99
Against the pre-set criteria:
- ✅ Not overfit: 0.954 on fresh seeds (≥ 0.90; +0.168 over random). It rescues all three seeds where random fails (103, 106, 107).
- ⚠️ ≥ random on 7/8 seeds: 6/8 strictly; seed 101 is −0.01 (noise) and seed 102 is a real loss (0.94 → 0.83; concept not exact).
- ❌ **Beat doorseek by ≥ 0.10: no, only +0.04.** By the pre-set rule, most of the gain in this world can be had by just going to doors often.
**Honest reading:** curiosity is ~10× more economical (6.6 targeted tests vs 68 door trips) and never had to be told that doors matter.
The control *was* told: "doors are interesting" is human knowledge built into it. In this world the decisive place is obvious, so a hand-written
heuristic is a strong competitor. The fair next question is a world where the decisive experiment is NOT at an obvious, pre-known object.

## 22:56 Round 7: a control with no built-in knowledge (typeseek)
`typeseek` works like doorseek, but each trip goes to an object type chosen at random from those present (box, gem, hole, key, door). Nobody tells it that doors matter.
Four arms on fresh seeds 200–207: random, scientist4, doorseek, typeseek. Success: scientist4 ≥ typeseek + 0.10 decisive and ≥ it on 6 of 8 seeds.
Failure: within 0.05, which would mean general object-visiting explains the gain, so next we need a world where the decisive experiment is a rare *situation*, not an object visit.

### Round 7 result (fresh seeds 200–207, about 12 min): a simple object-visiting explorer beats curiosity
| at 2000 moves | exact | door acc | **decisive** | trips/tests |
|---|---|---|---|---|
| random | 6/8 | 0.940 | 0.893 | 0 |
| scientist4 | 7/8 | 0.956 | 0.873 | 3.5 |
| doorseek (told doors matter) | 7/8 | 0.937 | 0.947 | 73 |
| **typeseek (no built-in knowledge)** | **8/8** | **0.979** | **0.997** | 80 |
**Pre-set verdict: FAILURE for curiosity in this world.** typeseek beats scientist4 by 0.12. Even random is level with scientist4 on these seeds (the random baseline was luckier here than on 100–107).
Seed 200 is a serious flaw. scientist4 had the **exact** concept at 500 moves (decisive 0.99), then **lost it**, ending with "key never used up" (0.31, then 0.21).
Refutations live only inside curiosity, and the learner re-chooses purely by bit count on all data, so experiments can change what is cheapest to describe without the learner "remembering" what tests showed.
(Possible second cause: a wrong refutation, from a replay mismatch of h. Not yet checked.)
**Honest reading:** what mattered most here is *broad, systematic exposure to every kind of object*, not hypothesis-driven test selection.
Curiosity was economical (3.5 tests), but economy didn't buy accuracy. Two lessons:
(1) beliefs must incorporate the results of experiments (the learner/curiosity split is a design flaw);
(2) before claiming curiosity helps, beat simple "visit everything" baselines. Round 5's win over random alone overstated it.

## 23:20 Round 8: was the correct concept ever wrongly refuted? (refutation audit, 3 min)
Audit on seeds 200–207 (scientist4): **yes, it was a bug.** The true concept (+key, −door) was banned on seeds 200 and 202, both times very early (moves 156 and 306).
Replay of h matched in every case (0 mismatches), so the hidden-variable bookkeeping is right. The cause: at that test, the rival's prediction was wrong for
a reason unrelated to the hidden variable (h = 0, no key held). Its visible-physics table, learned from only ~150 moves, mispredicted the scene.
Refutation blamed the *concept* for ignorance of *ordinary physics*.
**Fix:** a rival is refuted only if it mispredicts while another rival predicts correctly. Then the difference must come from the hidden-variable story.
If all rivals miss, nobody is refuted.
Rerunning scientist4 on 200–207 (the same seeds as the bug) and then on fresh 300–307 against random and typeseek, as the Director required.

### Round 8 result (finished overnight; reported at 05:09)
**Fresh seeds 300–307, after the refutation fix:**
| at 2000 moves | exact | door acc | **decisive** | tests/trips |
|---|---|---|---|---|
| random | 7/8 | 0.956 | 0.928 | 0 |
| **scientist4 (fixed)** | 8/8 | 0.970 | **0.989** | 5.9 |
| typeseek | 8/8 | 0.969 | **0.988** | 79 |
**Rerun on seeds 200–207** (where the bug showed): decisive 0.60, 1.00, 0.99, 0.84, 0.99, 1.00, 0.94, 0.99 (mean 0.92; Round 7 was 0.87).
Seed 200 improved (0.21 → 0.60) but is still not right, so a second, smaller problem remains there.
**Reading:** with the bug fixed, curiosity **ties** the best no-knowledge explorer on fresh worlds (0.989 vs 0.988), using **~13× fewer directed trips**
(6 vs 79), and beats random (+0.06). It does not beat typeseek, so it doesn't pass the "≥ +0.10" bar. In this world, broad object-visiting
and targeted experiments end up at the same place. Curiosity just gets there far more cheaply.
**Process note:** the loop stalled between about 23:40 and 05:09. No rounds ran in that window (cause not confirmed; probably the session or Mac was suspended).

## 05:15 Mission widened by the user: find a working breakthrough. The Director's roadmap:
1. laws that generalise to unseen combinations; 2. a rare-situation world where object-visiting can't win; 3. one learner where experiments bind beliefs;
4. the AI invents the concept *form* itself (switch, counter, timer, parity, last-seen); 5. MORNING.md.

## 05:17 Round 9: do laws generalise to combinations never seen? (`compose.py`, under 1 min)
Training never contains door+box, door+gem, or box+key in front of the agent; the dense test is full of them. h is given. All learners use the same 4 inputs.
Fresh seeds 400–407; accuracy on **unseen** combinations (seen combinations in brackets):
| moves | Occam rules (new) | lookup table (old) | ID3 tree | MLP | 1-NN |
|---|---|---|---|---|---|
| 200 | **0.938** (0.973) | 0.910 | 0.868 | 0.473 | 0.045 |
| 500 | 0.964 (0.990) | 0.910 | **0.974** | 0.411 | 0.081 |
| 1000 | 0.972 (0.996) | 0.910 | **1.000** | 0.560 | 0.090 |
| 2000 | **1.000** (1.000) | 0.910 | **1.000** | 0.632 | 0.090 |
Learned rules (2000 moves) read as physics: *default: nothing changes. If ahead is empty, key or gem, I move in. If ahead is a box and behind it is empty, a hole or a gem, I push.
If ahead is a door and h = 1, I walk through.* That is 17 rules in total for 3 cells. The unseen cases follow from "default unchanged" plus general conditions.
**Pre-set verdict:** rules ≥ 0.95 on unseen ✅ (at ≥ 500 moves), but they do not beat the best baseline by 0.10 ❌. A decision tree generalises equally well from 500 moves on;
the rules lead only at 200 moves (0.938 vs 0.868). **Neural nets and nearest neighbour fail badly on unseen combinations (0.05–0.63)** even when they fit seen data at 0.99.
Reading: generalisation comes from *structured, symbolic hypotheses* (rules and trees), not from Occam's razor specifically. The old lookup-table law form was the
weak point (0.91), and the rule form fixes it while staying readable. Adopt rule-lists as the law form going forward.

## 05:40 Round 10: a rare-situation world (keys stack, a door needs ≥ 2 keys)
- **Gate 0** (old concept form, dense data): it finds "+key, −door" counters, but capped (0..2 or 0..3) and with raw-h lookup tables. The form lacks a
  "need at least k" abstraction.
- **Extension:** the abstractions a law may use are now [h ≥ k] for k = 1, 2, 3 (it was only "h > 0"), chosen by MDL like everything else.
- **Gate 0b** (dense, 4 seeds): **3/4 find "unbounded counter, +key −door, doors use [h ≥ 2]"**, and the 4th finds the same rule with a 0..3 cap. *The AI picks the threshold itself.*
- **Gate 0c (no regression with the new options):** the single-key world gives a switch in 3/4 (seed 3: an unbounded counter with [h > 0], which is a data tie). The stacking world with need = 1
  gives an unbounded counter with [h > 0] in 4/4. No false thresholds.
- (Process: 10 minutes lost to an inline multiprocessing hang. Pools now always run from script files.)
- Curiosity screen running: `rare.py`, seeds 500–503, random vs scientist4 vs typeseek, worlds with 3 keys + 2 doors scattered.

### Round 10 result: the rare-situation screen (seeds 500–503, 2000 moves). The key/door chapter closes here.
| arm | exact | decisive | door | evidence (door with ≥ 2 keys) | tests or trips |
|---|---|---|---|---|---|
| random | 1/4 | 0.631 | 0.712 | 0.8 | 0 |
| scientist4 | 2/4 | 0.691 | 0.759 | 1.8 | 4.2 |
| typeseek | **3/4** | **0.753** | **0.807** | 2.5 | 79 |
Even when the decisive experiment is a sequence (two keys, then a door), broad object-visiting still beats hypothesis-driven curiosity.
Curiosity rarely set up the sequence: 1.8 decisive events vs 2.5 for typeseek. Its tests mostly targeted single-key cases.
**Verdict on curiosity (10 rounds):** in these worlds, cheap broad exploration ≥ targeted experiments. Curiosity is economical but not more accurate.

## 05:38 PIVOT: away from the hand-made key/door world
The user caught the loop narrowing onto one toy world, with me designing each variant and each new concept form, i.e. *me* doing the discovering.
New rules (PROTOCOL "Outside view"): recognised external benchmarks first, plus step-back reviews. Downloaded the ARC-AGI-1 and ARC-AGI-2 public data (Apache-2.0).
Installed the official ARC-AGI-3 toolkit (local mode, no account). A Director with an outside view is planning the ARC roadmap.
**Lessons that carry over from key/door:** MDL/Occam as the judge; rule-lists generalise where neural nets don't (Round 9); invent hidden variables
when compression demands it; update beliefs after every experiment; blame the right cause when a prediction fails.

## 05:43 Round 11: ARC-AGI-1, first solver (`arc/solver.py`): DSL search + learned local rules, ranked by MDL
- 29 hand-written primitives (rotations, flips, crop, largest/smallest object, scale, tile, mirror, gravity, symmetry completion, halves), programs of depth ≤ 2,
  a learned colour map, and rule-lists over each cell's 3×3 neighbourhood plus position features (Round 9's learner, extended to 10 colours). Every candidate
  must reproduce all training pairs. The top 2 by description length are submitted (pass@2). The whole 400-task split runs in about 20 s on 8 cores.
- Occam acceptance for rules: drop rule-lists costing > 4 bits per changed cell. On training this removed 17 overfit answers and lost 1 correct one.
| split | solved (pass@2) | consistent candidates | overfit (fit train, wrong test) |
|---|---|---|---|
| ARC-1 training (dev) | **55/400 = 13.8%** (search alone 9.5%, rules alone 5.0%) | 83 | 28 |
| **ARC-1 public eval (milestone, run once)** | **8/400 = 2.0%** | 37 | 29 |
- **MDL selection vs first-found: identical** (55 = 55, 8 = 8). The enumeration is already shortest-first, so Occam adds nothing at this level.
- **Honest reading:** a large train→eval drop. On eval the bottleneck is *expressiveness*: only 7/400 eval tasks have any consistent search program.
  Hand-written primitives are again *me* doing the discovering. For calibration (from memory): strong hand-built DSL searches reach ~20%. We are far below.
- The path consistent with our thesis: the AI should **discover its own primitives**. Compress the solutions it finds into reusable abstractions
  (library learning by MDL, in the spirit of DreamCoder), and form object-level concepts instead of only cell-level ones.

## 05:50 Round 12: switch to ARC-AGI-3 (Director, web-calibrated). Harness and baselines.
Director's calibration (web): on ARC-1 public eval, icecuber's DSL gets 39% and the MADIL MDL solver 14.8%. Ferré's 2021 MDL solver got 1.5%, close to our 2.0%.
ARC-AGI-3 preview winners: 12.6% (CNN + RL), 6.7% (state graph + ResNet), 3.6% (training-free frame-graph exploration). Frontier LLMs at launch: 0.26%.
Decision: about 85% of the effort goes to ARC-AGI-3, because it tests the thesis directly (explore, infer laws and goals, hidden state). ARC-1 drops to a background track.
Fixed split (seeded): **DEV** = ar25, cn04, lp85, r11l, sb26, sc25, tn36, tr87; **HELD-OUT** = the other 17 (used once at the end).
`arc3/agents.py`: the official toolkit in local mode runs at about 3,000–7,000 actions/s.
| budget | random: mean levels/game, games with ≥ 1 level | graph explorer (Rudakov-style) |
|---|---|---|
| 2,000 actions × 4 seeds | 0.25, 4/8 | 0.31, 2/8 |
| 10,000 actions × 2 seeds | 0.38, 3/8 | 0.31, 2/8 |
**The graph explorer is no better than random here** (the Director's success bar is not met). Diagnosis: frames are almost never repeated (unique frames 282–495 per 500 random steps
in 6/8 games), so a hash graph almost never revisits a state and can't do systematic search. Some games have a step counter (tn36 row 1),
and several have large state spaces. These 2026 games are harder than the preview games the published 3.6% explorer was tuned on.
Next (roadmap step 2): **discover which parts of the frame each action controls** (a learned world model over frame changes), and use it to abstract
states (ignore clocks and decoration) so that exploration becomes systematic. This is law discovery applied to ARC-AGI-3.

## 05:58 Round 13: state abstraction for exploration (`arc3/abstraction.py`, `KEY_MODE` in agents.py)
Random play, 3000 steps per dev game: no single abstraction is best. Coarse 4×4 blocks make cn04 compact *and* deterministic (2167 → 1120 states, determinism 0.43 → 0.97),
but they collapse tn36 to 1 state (too coarse) and reduce determinism in tr87 and sc25. There were no clock cells on any dev game.
Graph explorer, 5000 actions × 2 seeds, levels per game (games with ≥ 1 level): raw 0.31 (2/8) · 2×2 blocks 0.38 (2/8) · **4×4 blocks 0.50 (4/8)**.
A coarser view helps exploration somewhat, but this is still far from useful play (the best is 2/6 levels on one game).
Next: choose the abstraction *per game* from the agent's own experience (an MDL criterion: compact + deterministic + not collapsed), and then a learned
model of *what the agent controls*, to direct exploration toward changes it can cause.

## 05:55 Round 14: the agent picks its own abstraction per game (`auto` agent)
400 random probe steps, then the coarsest view (raw / 2×2 / 4×4) that keeps determinism within 0.05 of raw and ≥ 10 states, then graph exploration.
Choices varied by game and seed (cn04 and sc25 → 4×4; lp85 and tr87 → 2×2; r11l and sb26 → raw). Result: **0.25 levels/game (2/8)**, worse than fixed 4×4 (0.50).
**Honest note:** with 2 seeds and level counts of 0–2, differences of ±0.25 are one level in one game, i.e. noise. All variants so far (0.25–0.50) are
statistically indistinguishable from random (0.25–0.38). Pixel-level graph search isn't getting traction on these games. A step-back review is running.

## 06:05 Step-back review (Director, web) and Round 15: the agent learns what its actions do (`effect` agent)
Review: block-size selection is tuning, not discovery, so drop it. My `clock_mask` misses moving countdown bars (it flags only cells that change on > 90% of steps).
Published agents mask status bars, prioritise salient click targets, learn P(change | action, target) (StochasticGoose), and prune no-ops (Blind Squirrel).
Scoring is per level min(1.15, human/agent actions)², so action efficiency is what counts.
**effect agent:** learns online which effect classes (an action id, or a click on an object of a given colour and size) change the frame; tries the most effective first and drops learned no-ops.
Gate (500 actions): actions that changed the frame, sb26: **0.86 vs random 0.37**. In tn36 and r11l the frame changes on every step (animation or clock), so "change" carries no information there yet.
Dev games, 5000 actions × **4 seeds**, levels/game (games with ≥ 1 level):
| view | effect | graph | (random earlier: 0.25–0.38, 3–4/8) |
|---|---|---|---|
| raw | 0.31 (2/8) | 0.34 (2/8) | |
| 4×4 blocks | **0.59 (6/8)** | 0.47 (4/8) | |
The first variant that makes progress on most dev games. Still very far from human play (most games stop at level 0–1 of 6–8).
Next: (a) count only *meaningful* change (mask cells and rows that change regardless of action), so effect learning works in tn36 and r11l;
(b) infer the goal from what changed when a level was completed, and steer the next level toward it.

## 06:10 Rounds 16–17: ignore background change; infer goals from solved levels
- **effect-mask** (the agent learns which screen rows change whatever it does, and ignores them): it finds the countdown row in tn36 (the only row with > 85% change on dev),
  but scores are **identical** (0.59, 6/8). Background change was not the bottleneck.
- **goal** agent (after solving a level, take the overall colour-count change of that level as the goal direction; on later levels, explore toward
  frontier states that move colour counts that way): **0.62 vs 0.59 (6/8 each), i.e. noise.** Level 2+ is rarely reached within the budget, so a goal
  learned on level 1 seldom gets used. The real bottleneck is **solving level 1 at all**: most dev games stay at 0–1 levels.
**Step-back:** after 6 ARC-AGI-3 rounds we are at about 0.6 levels/game against random's ~0.3. That is real but small. Generic search plus action-effect statistics is not
"understanding" these games. Re-planning with the Director.

## 06:08 Round 18: object-level state from the discovered sprite. KILL criterion met, so ARC-AGI-3 is paused.
- Gate ✅: from 300 random actions, `objects.discover` found the controlled object in **4/4 arrow-key dev games**, with per-action displacements (e.g. tr87: left/right = ∓7 px; cn04: 3 px steps).
  Click-only games have no sprite (expected).
- Process fix: games are now cached locally and the toolkit runs in OFFLINE mode (the ARC server reset connections from parallel workers). The game files include human `baseline_actions`, usable for official efficiency scoring later.
- Screen (4 seeds × 5000 actions): **object 0.31 levels/game (4/8) vs effect-4×4 0.59 (6/8)**. Worse, and far below the pre-set +0.2 bar, so **kill**.
  Naming states by sprite position plus a coarse colour inventory loses information that the 4×4 view kept (e.g. ar25 1.00 → 0.25).
**ARC-AGI-3 status:** best is the effect agent at 0.59 levels/game vs random ~0.3, on dev only (no held-out run: nothing is worth claiming yet).
Per the Director's plan: **pivot to consolidation**, i.e. port the Round 9 generalisation test (Occam rule-list vs decision tree vs MLP on unseen object combinations)
and concept invention to **MiniGrid**, a recognised benchmark.

## 06:14 Round 19: consolidation on a recognised benchmark, BabyAI (MiniGrid) `UnlockLocalDist`: do learned laws transfer to UNSEEN COLOURS?
Setup (`minigrid/generalize.py`): symbolic observations (front, front2, left and right cells, carried object, action) → next front cell and next carried object, from a biased-random policy.
**Train only on transitions with red/green/blue/purple objects; test on transitions involving yellow/grey** (never seen). 20k steps each, 5 seeds total.
| learner | seen colours | **UNSEEN colours** | unlock attempt, unseen colours (~30/seed) |
|---|---|---|---|
| Occam rule-list | 0.980 | **0.955** | 0.67–0.75 |
| ID3 decision tree | 0.995 | 0.37–0.39 | 0.00–0.06 |
| MLP (128 hidden) | 0.986 | 0.28 | 0.00–0.02 |
| 1-nearest-neighbour | 0.94 | 0.25–0.26 | 0.02 |
**The Round 9 finding reproduces on a standard benchmark and gets sharper.** All learners fit seen colours (~98–99%), but only the Occam rule-list carries its laws to new colours,
because its rules say "the carried object stays the carried object" and "the cell copies itself" rather than memorising colour values. Tree, MLP and 1-NN collapse (25–39%).
Remaining gap: **unlocking with an unseen-colour key** (0.67–0.75). Relational conditions ("key colour = door colour") were available but rarely chosen: the greedy learner covers the ~10 training unlocks with colour-specific rules first.
Next: choose rules by total description length (one relational rule beats four colour-specific ones), so "same colour opens" is discovered; then test it.

## 06:17 Round 20: the relational law "a key opens the door of its own colour" is discovered, and transfers to unseen colours
Diagnosis: only 3 successful unlocks per training run, and the true law needs 3 conditions (toggle + locked door + same colour), against a 2-condition limit.
Changes: 3-condition candidates of the form *action & condition & relation*; rule choice by description length (fixes − 2·conditions); the exploration policy tries doors more often while carrying something (still random, nothing task-specific).
4 fresh seeds, train on 4 colours, test on 2 unseen:
| learner | seen | **UNSEEN colours** | **unlock, unseen colours** (~745/seed) |
|---|---|---|---|
| rules + relations | 0.990 | **0.973** | **0.930** |
| rules, no relations | 0.974 | 0.922 | 0.619 |
| decision tree | 0.991 | 0.350 | 0.228 |
| MLP | 0.974 | 0.260 | 0.071 |
| 1-NN | 0.929 | 0.231 | 0.000 |
Laws found are relational and readable, e.g. "pickup & facing a key → the carried colour = that key's colour (copy)", "toggle & key colour = door colour → door opens".
**Takeaway:** given a few thousand random steps on 4 colours, the Occam learner finds the *abstract* laws (copy and relation) that hold for colours it has never seen, while standard learners fit the data just as well but don't transfer at all.
Next: turn the laws into an **agent**: plan with the learned model to solve BabyAI Unlock levels whose key and door colours were never seen, against a model-free baseline.

## 06:25 Round 21: DECIDING with the learned laws: pick the right key for a door of a never-seen colour (BabyAI UnlockLocalDist)
`minigrid/choose_key.py`: 200 levels per seed whose locked door is yellow or grey (never in training), with ~2.3 visible keys (distractors). Each learner is asked
"carrying key colour k, toggling this locked door: does it open?", and the agent picks a key predicted to open it. Navigation is excluded (identical for all).
- 20k steps of experience (4 seeds): rules+relations 0.70 (seeds 1.00, 0.39, 1.00, 0.42), others ≈ chance (0.32–0.46).
  Failing seeds: only ~7 successful unlocks in training, and a coincidental rule ("carrying green → opens") was cheaper to state than the relational one. **Genuine ambiguity from scarce evidence.**
- **40k steps of experience (8 fresh seeds): rules+relations 1.000 on every seed**; rules without relations 0.45; tree 0.41; MLP 0.46; random 0.46.
**Result:** after a few minutes of random play with 4 colours, the agent knows *why* a key opens a door ("same colour") and uses it correctly for colours it has never seen.
Standard learners trained on the same data choose no better than chance. This is the clearest, most reproducible "discovered law → correct new decision" result so far.
Open question (links to earlier curiosity work): with scarce evidence (20k), a curious agent could run the discriminating experiment itself (try a non-green key on its own-colour door) instead of needing 2× more data.

## 06:37 Round 22: curiosity (query-by-committee) to resolve the scarce-evidence ambiguity: NEGATIVE
`minigrid/curious.py`: a committee of 3 law-sets (2 bootstrap rule lists with relations + 1 without), refitted every 4000 steps; the agent takes the action the committee disagrees about (80%), otherwise the passive policy. Same 20k budget, 8 seeds.
Right-key rate: **passive 0.781, curious 0.746.** Curiosity fixed seeds 2 and 4 (0.39→1.00, 0.43→0.91) but broke 3 and 7 (1.00→0.20, 1.00→0.42); seed 8 neither.
Why: the committee disagrees about many outcomes (~6000 curious steps), most of them irrelevant to the door law, so the experiments are spread thin and change which coincidences appear.
Consistent with the overnight verdict: **curiosity as generic disagreement-seeking is not more accurate than broad exploration**; what reliably works is more evidence (40k → 8/8).
Roadmap for this track is exhausted, so calling the Director.

## 06:45 Director plan, and Round 23: EQUAL-INPUT baselines. The claim narrows.
Director: a reviewer will say the rule-list was *given* "same colour" relations while the tree and MLP saw raw one-hot inputs. Related work: DOORMAX/OO-MDPs (Diuk 2008), Schema Networks, WorldCoder (Tang & Ellis 2024, MiniGrid), AutumnSynth, EMPA.
Plan: equal inputs → data-size curves + statistics (MORNING at 08:00) → breadth across BabyAI levels (learner frozen) → a full planning agent vs PPO → FINAL.
Test (`minigrid/equal_input.py`): tree and MLP also get a "same colour" bit for every pair of colour columns. Key choice, 40k steps, 8 fresh seeds (11–18):
| learner | right key | seeds at 1.0 |
|---|---|---|
| rules + relations | **1.000** | 8/8 |
| tree + relation bits | 0.839 | 6/8 (0.18, 0.54 on the others) |
| MLP + relation bits | 0.686 | 2/8 |
**Honest verdict:** most of the earlier "1.000 vs chance" gap came from *offering the relation*, not from the Occam method alone.
The rule-list is still never worse on any seed and more reliable (8/8 vs 6/8), but the gap to the tree (0.16) misses the pre-registered bar (≥ 0.2, p < 0.01; sign test 2–0, p = 0.25).
Narrowed claim so far: **relational representations transfer to unseen colours; Occam rule selection uses them more reliably than a tree or MLP.**
Next (Director step 2): data-size curves (5k → 80k) with relations offered between *all* column pairs (not only colours), so we're not hand-picking the relation, plus Wilson intervals and paired tests.

## 07:00 Round 24: data-size curve with relations offered between ALL same-kind attributes (types, colours, states), 8 fresh seeds (21–28)
| steps | rules+relations | tree + relation bits | MLP + relation bits |
|---|---|---|---|
| 5k | 0.41 | 0.57 | 0.47 |
| 10k | 0.48 | 0.63 | 0.46 |
| 20k | **0.91** | 0.60 | 0.48 |
| 40k | **1.00 (8/8)** | 0.91 (7/8) | 0.49 |
With the relation no longer hand-picked: below about 10k everyone is near chance (2.3 keys gives about 0.45) and the tree is slightly ahead. **From 20k on, the Occam rule-list finds the law with about half the data the tree needs**; the MLP never finds it.
The 80k point was stopped at the user's question: it couldn't change the conclusion (rules are already at ceiling at 40k).
**Claim now:** with equal inputs, Occam rule selection discovers the transferable relational law sooner and more reliably than a tree, and an MLP doesn't discover it at all.
Feedback (user): don't run points that can't change the conclusion.

## 07:18 Round 25: breadth: learner trained ONCE (UnlockLocalDist, 4 colours, 40k steps), frozen, tested on 5 other standard levels
`minigrid/breadth.py`, equal inputs (all same-kind relation bits for tree and MLP), 4 fresh seeds (31–34), exact next-step prediction [all transitions / interactions (pickup, drop, toggle)]:
| level | rules | tree + rel | MLP + rel |
|---|---|---|---|
| UnlockLocalDist (training level, all colours) | **1.000 / 1.000** | 0.849 / 0.759 | 0.832 / 0.722 |
| MiniGrid DoorKey-8x8 | **0.958 / 0.865** | 0.522 / 0.331 | 0.530 / 0.327 |
| UnlockPickupDist (boxes) | **0.989 / 0.961** | 0.838 / 0.754 | 0.811 / 0.687 |
| BlockedUnlockPickup (balls blocking doors) | **1.000 / 1.000** | 0.853 / 0.835 | 0.841 / 0.806 |
| KeyCorridorS3R3 | 0.740 / 0.453 | 0.566 / 0.320 | 0.541 / 0.282 |
| UnlockToUnlock (two doors) | **0.941 / 0.836** | 0.774 / 0.605 | 0.748 / 0.545 |
**The rule-list beats both equal-input baselines on every level, usually by a wide margin, and is near-perfect on 4 of 6 unseen levels with no retraining.**
Weak spot: KeyCorridor (0.74). Not yet diagnosed; likely situations never seen in training (e.g. picking up while already carrying, which the training level rarely produces).

## 07:40 Round 26: why KeyCorridor is weaker: a coverage gap, not a learning failure
All errors involve doors. In the training level every toggled door is *locked* (485/485). In KeyCorridor, 95% of door toggles are on ordinary closed (2270) or open (2062) doors,
which were **never seen in training**. No learner can know those laws without evidence. Door-toggle accuracy with zero KeyCorridor data: rules 0.11, tree 0.09.
Adaptation test (add K KeyCorridor steps): first attempt timed out (rule fitting slows with mixed data); rerunning a light version (rules, 2 seeds, K = 500 and 2000).
Process note: ~10 min lost to an unguarded long run. The next runs get a 1-seed timing gate.

## 07:33 (actual clock; some earlier headings ran ~10 min ahead) Round 27: quick adaptation to the new law
Rules learner (20k Unlock steps + K KeyCorridor steps), 2 seeds, tested on fresh KeyCorridor transitions:
| K new-level steps | all transitions | door toggles |
|---|---|---|
| 0 (from Round 26) | 0.740 | 0.11 |
| 500 | 0.953 | 0.820 |
| 2000 | **0.995** | **0.998** |
Never-seen door laws (ordinary doors open and close) are absorbed from **~2000 steps** of the new level; everything already known carries over unchanged.
Next: a full planning agent on BabyAI with unseen colours vs PPO.

## 07:58 Round 28: a FULL agent that plans with its learned laws (`minigrid/agent.py`)
Task: BabyAI UnlockLocalDist levels whose locked door has a **never-seen colour** (distractor keys and balls present); success = the env's reward (door opened).
Given: the target door (from the mission), a fully observed symbolic grid, and egocentric kinematics (turning; forward moves one cell *if* it moves).
Learned (from random play on 4 colours): everything about objects. Breadth-first search in the learned model; replan on surprise (≤ 4 times).
Bugs found and fixed along the way:
(1) the planner showed the model cells *behind walls and shut doors*, which the agent can never see (they're "unseen" in real observations); now it uses exactly what the agent would observe;
(2) the biased exploration never tried pickup or toggle on nothing, so the model believed walls could be picked up. Fixed generically: 30% uniform-random actions (`POLICY=mixed`).
Result (4 seeds × 6 levels, 40k random steps): **solves 0.67 of unseen-colour levels** (seeds 0.83, 1.00, 0.33, 0.50), **~13 steps** per solved level.
At 20k steps: 0/6, because the relational door law wasn't found and coincidences ("carrying anything green opens doors") were. The planner then *exploits* those model errors.
Next: (a) learn from surprises: when reality contradicts the model, add the transition and refit; (b) baselines: tree in the same planner; PPO sample counts.

## 08:06 Round 29: learning from surprises: NEGATIVE (and slow)
On a surprise the agent adds the real transition (×3) and refits only the wrong targets, keeping its experience across levels. Weakest two seeds (43, 44), 6 levels each:
**0.42 with surprise learning vs 0.42 without** (0.50/0.33 vs 0.33/0.50), at 13 min of compute. A few surprising transitions can't outweigh the thousands of points behind a coincidental rule.
BabyAI status: frozen learner transfers across 5 levels; a full agent solves 0.67 of unseen-colour levels. Not done: a PPO baseline (a CPU cost of 30–60+ min). Recorded as a limitation.
Step-back review due → Director, with the question of returning to ARC-AGI-3 (the open challenge) this afternoon.

## 08:20 Director step-back, and Round 30: learned cell laws on ARC-AGI-3: gate FAILED → ARC-AGI-3 development ends (pre-registered kill)
Director: one time-boxed return to ARC-AGI-3. The rule learner becomes a state-dependent effect model over the 4×4-block cells: own colour, 4 neighbours, action, click relation, sprite offset.
Gate (1000 random transitions; fit on 700, test on 300). "Will this action change the frame?":
| game | rules | per-class statistics (effect agent) | changed cells predicted right |
|---|---|---|---|
| tr87 (arrows) | 0.49 | 0.53 | 0.01 |
| cn04 (arrows) | 0.56 | 0.81 | 0.03 |
| sb26 (clicks) | 0.86 | 0.88 | 0.49 |
Worse on all 3 (the bar was +0.10 on 2 of 3), so **kill**. Why: the rule-list needs *exact, repeatable* laws. Majority-coloured 4×4 blocks of raw frames don't behave deterministically in these local features (tr87: not a single exact rule found).
The approach that works on symbolic worlds (BabyAI) does not survive contact with raw pixels without a good object/percept layer. **This is the central limitation of the whole project.**
Added `arc3/score.py`: an official-style efficiency score (per level min(1.15, human/agent actions)², from the games' `baseline_actions`). Dev: effect agent 1.02%, graph 0.35%.
Code frozen; the **one-time held-out run** (17 HELD games × 8 seeds × 5000 actions: random, graph, effect) is running now instead of at 16:00, since no further ARC-AGI-3 development is planned.

## 08:15 HELD-OUT ARC-AGI-3 result (run once; frozen code 3c4d8bd; 17 never-used public preview games × 8 seeds × 5000 actions)
| agent | levels/game (95% CI over seeds) | games with ≥ 1 level | efficiency score (RHAE-style) |
|---|---|---|---|
| random | 0.21 (±0.06) | 6/17 | 0.13% |
| graph explorer (published style) | 0.34 (±0.06) | 9/17 | 0.04% |
| **effect agent (ours: learns what its actions do + 4×4 view)** | **0.41 (±0.03)** | 9/17 | 0.14% |
**Honest reading:** the effect agent's gain over random *holds on unseen games* (about 2× the levels; the CIs don't overlap) and it beats the published-style explorer.
But on the official efficiency score all three are effectively zero (0.04–0.14%; humans = 100%). The agents clear early levels only after thousands of actions, where humans need tens.
This is not a competitive ARC-AGI-3 result (preview leaders 3.6–12.6%), and these are the public games, not the hidden test set.

## 08:45 Round 31: PPO baseline (standard model-free RL) on the same colour split (`minigrid/ppo.py`)
PPO (small conv net over the standard 7×7×3 symbolic egocentric view, 16 envs, CPU), trained only on levels whose objects all have training colours, 4 seeds × 1M frames (~11 min each).
Evaluation: sampled actions (the MiniGrid standard; an argmax evaluation loops and gave 0.17–0.36, kept in `ppo_argmax_logs/` for transparency).
| agent | experience | train-colour levels | **unseen-colour door levels** |
|---|---|---|---|
| PPO | 1,000,000 frames | 0.90 | **0.83** (0.79, 0.91, 0.83, 0.80) |
| PPO (training-curve success) | 100k / 200k frames | 0.02–0.26 / 0.14–0.52 | n/a |
| our planner with learned laws | 40,000 random steps | n/a | 0.67 |
**Honest verdict:**
(1) With enough experience, **PPO beats our agent** (0.83 vs 0.67) and **does transfer to unseen colours**. This corrects the impression from Rounds 19–25: those showed standard learners failing at *one-step model prediction* for unseen colours, not that policies fail to transfer.
(2) Our agent's advantage is **sample efficiency: ~25× less experience**. At that budget PPO solves almost nothing.
(3) The caveat cuts against us: our agent was *given* full observability, the target door's position and egocentric kinematics; PPO had none of these. The comparison is not apples to apples.
Overall BabyAI claim: **Occam laws give strong one-step transfer and far better sample efficiency, but no win in final performance over standard RL.**

## 09:35 Rounds 32–33: FROM PIXELS: perceive objects without labels, then learn transferable laws (Director plan (a))
**Perception (`minigrid/perceive.py`, `minigrid/pcollect.py`), no labels:**
- the cell size is inferred from the image's repeating structure (8 and 9 px both found correctly; the agent calibrates once over its first 20 frames);
- each tile's shape class = hash of its binarised mask (colour-free); colour = most common pixel colour, matched by **hue** (locked doors are drawn dimmed);
- input = the agent's **egocentric partial view** rendered as RGB.
Gate: shape classes 99.8% pure for type/state, colour 100%, **no object kind split by colour** (a yellow key has the same discovered shape as a red key).
Bugs found and fixed: the POV render highlights every visible tile (so all tiles looked identical, and the first "perfect" result was degenerate and discarded); the cell-size estimate was ambiguous on small frames; dimmed locked doors were read as grey.
Stated prior: the carried object is **not visible in MiniGrid pixels**. The agent infers it from "pickup made the object in front vanish". Its accuracy is 100%.
**Transfer test from pixels** (`minigrid/ptransfer.py`; train on 4 colours, 20k steps, 4 seeds; equal relation inputs for all):
| learner (from pixels) | seen | **unseen colours** | **unlock, unseen colours** (~431/seed) |
|---|---|---|---|
| rules | 0.995 | **0.953** | **0.998** |
| tree + relation bits | 0.986 | 0.367 | 0.430 |
| MLP + relation bits | 0.986 | 0.293 | 0.198 |
Passes the Director's bar (≥ 0.85 and within 0.05 of symbolic: symbolic Round 20 gave 0.973 / 0.930). **The central limitation is lifted for this domain: starting from pixels, discovered objects + Occam laws transfer to unseen colours.**
Caveats: MiniGrid's clean tile-structured rendering makes perception easy (ARC-AGI-3 frames are not tile-aligned this way); not yet tested: a CNN on raw pixels, or noise and tile-size robustness.
Next (Director step 3): the agent from egocentric RGB with partial view and learned kinematics, vs PPO on the same view at matched budgets.

## 10:12 Round 34: full agent FROM PIXELS with PARTIAL view (`minigrid/pagent.py`), first results
Sees only its egocentric RGB view; builds its own map by dead reckoning ("did I move?" read off the view shift); goal = "toggle something the model says will change" (the mission is just "open the door");
learned laws over perceived objects; occluding shapes are estimated from data. Stated priors: turning rotates the agent; carry is inferred from "pickup made it vanish".
Fixes: (1) **episodic memory**: the exact (features, action) → observed outcome overrides the general laws in planning, which stops infinite replanning on a wrong law (e.g. "walls can be picked up"); (2) planner search capped at 8000 states.
Mixed exploration (30% uniform), 40k steps, 4 seeds × 6 unseen-colour levels: **0.17** (seeds 0.67, 0, 0, 0). Failing seeds learned tangles of coincidental relational rules, so no believable plan for opening the door was found.
Tried a stronger MDL cost per condition (symbolic key choice, 20k): cost 2 → 0.70, 4 → 0.73, 8 → 0.48. **Not the fix**: the problem is scarce door evidence, not the penalty.
Since episodic memory now catches wrong laws, I'm trying the original door-focused exploration again: seed 42 went 0 → 2/5. The full 4-seed run is in progress.
Decided not to run PPO from pixels: symbolic-view PPO (which even sees the carried object) already solves ~0–26% at 100k frames, so a pixel PPO at matched budget can't change the conclusion.

## 10:16 Round 35: pixel agent with door-focused exploration: **0.42** of unseen-colour levels (seeds 0.50, 0.33, 0.50, 0.33), ~115 steps per solved level
Consistent across seeds (mixed exploration gave 0.17, mostly one seed). Just above the Director's kill bar (0.40), so the track stays alive.
For comparison: full-observation symbolic planner 0.67 (given map, door position, carried object); PPO 0.83 at 1M frames; PPO at ≤ 100k frames ~0–0.26 (train colours).
Diagnosing the remaining failures next.

## 10:50 Rounds 36–37: object-level memory; perception robustness
- **Object-level memory** (pickup/toggle outcomes remembered by *front object + carried object*, ignoring surroundings), to stop retrying a wrong key: 4 seeds × 6 levels → **0.42 again** (0.67, 0.50, 0.33, 0.17), but fewer steps (78 vs 115). Differences of ±0.1 at 24 levels are noise.
  A larger final evaluation (8 fresh seeds × 10 levels) is running.
- **Perception robustness** (full frames, 150 per condition): the cell size was inferred correctly at tile sizes 6, 8, 12 and 16.
  **Found and fixed:** at tile sizes 6, 12 and 16, purple and red keys got *different* shape classes (anti-aliased edges are dimmer for darker colours under a fixed brightness cutoff), which would have broken colour transfer.
  Masks are now relative to the tile's brightest pixel. After the fix: **no kind split by colour at any tile size**, purity 0.998–1.000; noise ±5 is fine.
  **Limitation:** heavy noise (±20) fragments exact-mask shape hashing into hundreds of classes. A tolerant shape matcher (nearest prototype) would be needed.

## 11:08 Round 38: FINAL pixel-agent evaluation (8 fresh seeds 51–58 × 10 unseen-colour levels; egocentric RGB, partial view, door-focused exploration, episodic + object memory)
**Solved 0.375** (per seed 0.3, 0.4, 0.5, 0.3, 0.4, 0.3, 0.4, 0.4; ±0.05 over seeds), **~56 steps** per solved level.
Context: full-observation symbolic planner 0.67 (given map, door, carry); PPO 0.83 at 1M frames, ~0–0.26 at ≤ 100k (train colours); our agent uses 40k random steps.
Main failure mode: coincidental laws learned from scarce door evidence (e.g. a training-colour key believed to open an unseen-colour door).
(User side-discussion at ~10:55: a physical embodiment, "a body that doesn't know its own shape", on a ₹10k budget; the user hasn't yet chosen whether to switch the loop to a simulated version.)

## 11:20 Round 39: targeted experiments against coincidences: NEGATIVE, with a clear reason
`minigrid/scientist.py`: after passive play (20k), the agent finds the situations (action, object in front, object carried) whose predictions rest on the *least-supported* rule, plans to set them up in seen-colour levels (10/10 reached), tries the action, refits.
Seed 2 (the coincidence seed): key choice **0.39 → 0.39** (control with the same extra steps: 0.39).
**Why:** the coincidental law "carry_colour = green → door state 0" has a support of **410**. It also "explains" hundreds of trivial moments (carrying something green while nothing happens), so by support it looks solid, and the agent tested unimportant pickups instead.
**Lesson:** evidence counts can't separate a real law from a coincidence riding on trivial cases. What matters is support *on the cases where the rule makes a difference* (where it overrides "unchanged"); the next fix if this track continues.
(User side-discussion: a slime-like "soft colony" body, i.e. many small vibration units with markers inside a soft skin. The AI must keep rediscovering its own changing body. Recommendation: simulate in 2D first. The user hasn't decided yet.)

## 11:35 Round 40: targeted experiments with DIFFERENCE-SUPPORT: first positive result against coincidences
Fix to Round 39: a rule's evidence counts only cases where it **makes a difference** (it predicts a change, and the change happened).
The coincidence "carrying green → door opens" now has support **3** (it was 410), so it gets tested.
20k passive steps + 30 planned experiments (~163 extra steps), 8 seeds, key choice on unseen-colour doors:
| | right key | per seed |
|---|---|---|
| passive | 0.712 | 1.0, 0.39, 1.0, 0.42, 1.0, 0.45, 1.0, 0.43 |
| **scientist** | **0.828** | 1.0, **1.0**, 1.0, 0.42, 1.0, 0.45, *0.76*, **1.0** |
| control: the same extra steps, passive | 0.712 | unchanged |
**2 of 4 coincidence seeds fixed** (0.39 → 1.0, 0.43 → 1.0) with ~160 steps of *chosen* experience, where the same amount of random experience changes nothing.
One regression (seed 7: 1.0 → 0.76) and 2 failing seeds unchanged, so it's not yet reliable. Mechanism confirmed: **curiosity helps when aimed at laws with little difference-making evidence** (contrast Round 22's undirected disagreement-seeking: negative).
This is the first time "the scientist" beat passive learning on a recognised benchmark task.

## 12:15 Round 41: scientist diagnosis and the "never tried" fix
Diagnosis (seeds 4, 6, 7): seeds 4 and 6 had **no door rule at all** (too few unlocks), and the scientist only probed *existing* weak rules, so it never tried "carry a key to its own-colour door and toggle".
Seed 7's regression: experiments produced an over-specific variant of the true law (an extra irrelevant condition, "front colour ≠ front2 colour"), which the test query happened to violate.
Fix: never-tried situations (front object, carried object, action) count as zero evidence, so they're tested first.
| run | passive | scientist | same-steps control |
|---|---|---|---|
| 8 seeds, 30 experiments (~206 steps) | 0.712 | **0.788** (seed 2 fixed, no regressions) | 0.712 |
| seeds 4, 6, 8, 80 experiments (~637 steps) | 0.435 | 0.623 (seed 8 fixed; 4 and 6 still stuck) | 0.435 |
Overall: targeted experiments fix 2–3 of 4 coincidence seeds where equal passive experience fixes none. Seeds 4 and 6 remain unexplained (next diagnosis if time permits).

## 12:05 Round 42: replicating surprising experiments: NEGATIVE
Idea: a 3-condition law needs ≥ 7 difference-making cases to pay for itself (MDL), so a few lucky unlocks can't form it. When an experiment's outcome contradicts the prediction, repeat that set-up (≤ 6 times).
Seeds 4, 6, 8, 2 (40 experiments): passive 0.424 → scientist 0.565 (only seed 8 fixed; seed 2 lost its earlier fix; 4 and 6 still stuck). The same-steps control: 0.424.
**Scientist track summary:** directed experiments reliably beat equal passive experience (Rounds 40–42: +0.08 to +0.14), fixing about half the coincidence seeds. But it's not robust, and the remaining failures aren't understood.
Stopping this track (diminishing returns).

## 12:30 Rounds 43–45: a simulated WORM that discovers its own body (user's embodiment interest; a time-boxed, hardware-free first step)
`worm/worm.py`: 2D chain of 5 coloured markers, 3 bendable joints (±2 × 25°), snake-like anisotropic friction (sideways 10× harder), translation **and rotation** solved from the friction balance.
**Motors are wired in a hidden scrambled order and marker colours are shuffled**: the agent doesn't know which motor bends which joint, which end is the head, or that it's a chain. It observes marker positions with noise.
- **Body plan** (`discover_body.py`; laws: invariant distances = links; markers with one link = ends; the motor → the joint whose angle changes), 20 scrambled worms:
  20 actions: links 11/20, wiring 11/20 · 50: 19/20, 19/20 · **100 actions: 20/20 on links, ends and wiring**.
  (A first run gave wiring 0/20 due to my bug: 4 motors for 3 joints.)
- **Gait** (`gait.py`; learns posture × action → next posture and displacement along its own axis, then plans the best repeating cycle), 10 worms, 200 actions. The first version ignored rotation and gave 43 body lengths, discarded as a physics artefact. With rotation:
  | | distance (body lengths) |
  |---|---|
  | **learned gait (2000 babbling actions)** | **13.0** |
  | the same planner with 20× more babbling | 14.7 |
  | hand-designed travelling wave (engineer, true wiring) | 9.6 |
  | random wriggling | 1.4 |
- **Rebuild** (`rebuild.py`: motors rewired after learning; 10 worms): old gait 2.4 (collapses); **rediscover the wiring (100 actions) + reuse the gait stored in body terms: 15.3**; relearn from scratch (2000 actions) 15.1. **Full recovery with 20× less experience**, because knowledge is stored about the *body*, not the motors.
Caveats: idealised quasi-static friction physics, no inertia or servo error; positions observed directly (markers). Next if continued: two worms (discovering "the other" as an agent), and noise/servo-error robustness.

## 12:12 Round 46: two worms: self, another agent, or an object? (`worm/others.py`)
Scene: 11 unlabelled, colour-shuffled markers: worm A (the learner), worm B, one passive block. A babbles 400 actions. B is either independent (its own babbling) or **responsive** (repeats A's previous command a step later).
Laws, per marker: moves at all (no → object); is its motion contingent on *my action now* (mutual information above a shuffled-null 99th percentile → me);
on *my action one step ago* (→ an agent that responds to me); otherwise an independent agent. The others' markers are grouped into bodies by invariant distances.
| other worm | markers labelled right | scenes fully right | other's body found as a 4-link chain (like mine) |
|---|---|---|---|
| independent | 0.982 | 18/20 | 19/20 |
| responsive | 0.986 | 17/20 | 17/20 |
**Without labels, a worm discovers the categories "me", "another agent with a body like mine", "an agent that responds to me" and "an inanimate object"** from contingency and invariance laws alone.
Caveats: simple contingency (lag 0/1), idealised physics; no physical interaction or cooperation yet (needs contact physics).

## 12:45 Round 47: worm robustness to camera noise and servo failure
Added: camera noise (std, in segment lengths), servo failure (the command silently does nothing), averaging AVG camera frames per observation (physically fair: camera ~30 fps vs ~2 servo moves/s).
Links are now found by the largest gap in sorted distance-spreads (no fixed threshold).
| noise / failure / frames averaged | body plan right (300 actions) | learned gait vs hand-designed wave (body lengths / 200 actions) |
|---|---|---|
| 0.02 / 0 / 1 | 20/20 (at 100) | 17.0 vs 9.6 |
| 0.02 / 0.2 / 1 | 20/20 | 7.6 vs 5.4 (before the gait fix) |
| **0.05 / 0 / 1** | **0–2/20: FAILS** | n/a |
| 0.05 / 0.2 / 10 | 20/20 (at 100) | **14.6 vs 4.7** |
| 0.1 / 0.2 / 15 | 17/20 | n/a |
Why noise breaks it: the distance between markers two apart changes ≤ 10% with bending, so noise makes it look rigid. Looking several times before deciding fixes it.
Gait fix: the transition model stores the **most common** outcome of a move, not the last one (failures had corrupted it).
Hardware implication: the camera must track markers to about ≤ 5% of a segment after averaging (about 2–3 mm on 5 cm segments). A phone at 30 fps with bright stickers should manage this; it's the first thing to verify on the real build.

## 12:35 Round 48: the worm in a real physics engine (MuJoCo 4.2, open source; `worm/mjworm.py`, `worm/mj_test.py`)
The user approved continuing the worm simulation for the rest of the day and asked about reusable open work. Pointers: MuJoCo/PyBullet (physics), Evolution Gym / Voxcraft (soft robots), Bongard–Zykov–Lipson 2006 (self-modelling robot: prior art for body discovery), Swarm-bots (cooperative pulling).
Model: 4 capsule segments, 3 position servos (kp 2), planar base, snake-scale anisotropic viscous drag (sideways 10×), implicitfast integrator. Inertia, servo dynamics and contacts are simulated. Two fixes: a free 3D base tipped over and went unstable → planar base; explicit integration was unstable → implicitfast.
Same learner, unchanged, 6 scrambled worms: **body plan right 6/6 from 150 actions**. Distance in 200 actions: **learned gait 10.9**, hand-designed wave 6.5, random 0.6 (body lengths).
→ the toy-physics results hold in a real physics engine.
Next: a cooperation task with contact (a block with Coulomb friction too heavy for one worm).

## 12:50 Round 49: learned steering (MuJoCo; `worm/steer.py`) + first cooperation attempt
Cooperation attempt (`worm/coop.py`, a block with dry friction via frictionloss): no clean "one can't, two can" threshold. Worms interfered, and **each learned gait curves**: on hitting a wall the worm slides off sideways. The missing skill is steering.
Steering: from the same 1500 babbling actions, also learn heading change per (posture, action); plan 3 cyclic gaits maximising forward + k·turn (k = −1, 0, +1); switch by the target's bearing.
6 worms × 4 random targets 8 body lengths away (success = within 1.5, 400 actions): **steering 21/24** vs straight gait only 2/24.

## 13:00 Round 50: cooperative block pushing: NEGATIVE (inconclusive physics)
`worm/coop2.py`, `worm/coop_cal.py`: each worm uses its own learned steering; the pushing controller (get behind the block, aim at it) is *hand-written*.
- Steering to the goal: worms glance off the block's corner. Aiming at the block (it's seen) fixes that for some worms.
- **Two worms together did worse than the stronger one alone** in every setting (e.g. worms 1+3 at friction 0.1: A 0.06, B 4.58, both 2.22). They interfere (collisions, the block rotates).
- Solo push strength is non-monotonic in friction and varies 0.08 → 8.2 body lengths between near-identical set-ups: **contact pushing in this model is chaotic**, so a "one can't, two can" threshold isn't measurable.
Not pursued further today. What a real attempt needs: Coulomb (anchoring) ground friction instead of viscous drag, many repeats per condition, and coordination *learned* rather than a hand-written push controller. Literature (Swarm-bots) also needed physical linking between robots for reliable collective transport.

## 13:20 Rounds 51–52: Director step-back + hardware stress / motor-death test (`worm/damage.py`): MIXED, the repair gate FAILS
Director (12:40): the worm results individually reproduce prior art (Bongard–Zykov–Lipson 2006; Kwiatkowski & Lipson 2019; Cully et al. 2015; contingency-based self-recognition, e.g. Gold & Scassellati 2009; CPG snake gaits).
What's ours is **one small law learner covering body, gait, steering, wiring recovery and self/other/object, with knowledge stored in body terms** (hence 20× cheaper rewiring recovery), cheap enough for a laptop. Stop: cooperative pushing, toy-physics variants, ARC, the scientist track.
Test, MuJoCo, 6 worms: camera noise 0.05 segment (10 frames averaged), 20% silent servo failures, 1-step command latency; after 50 actions, one motor dies (frozen or limp). Distance in 200 actions:
| | frozen | limp |
|---|---|---|
| before damage (all faults) | **7.14** | 7.14 |
| old gait | 0.24 | 0.21 |
| self-repair (detect by surprise + replan, no new data) | 1.55 | 0.67 |
| self-repair + 300 practice moves | 0.47 | 0.33 |
| relearn from scratch (1500) | **0.00: body discovery fails 6/6** | 0.00 (6/6 fail) |
| hand-designed wave, damaged body (true wiring) | 1.66 | 1.42 |
| dead motor correctly identified | **6/6** (after 8–59 moves) | 6/6 |
- ✅ The learner runs fine under realistic faults (7.1 body lengths); dead-motor detection is reliable.
- ❌ Recovery reaches about 20% of pre-damage (gate: 70%); only about equal to a hand-designed wave on the damaged body, which suggests a 3-joint worm with one dead joint has little locomotion left. A 5–6 joint worm would be a fairer damage test (untested).
- ❌ **Relearning from scratch with a frozen joint fails**: the two segments across it look like one rigid piece, so "invariant distance = link" gives a non-chain graph and the chain assumption breaks. The body-plan law should accept a "rigid cluster", not assume a path. A real limitation.

## 13:00 Round 53: friction requirement + hardware readiness checklist (`worm/ratio.py`, `worm/HARDWARE.md`)
Learned gait vs sideways/forward friction ratio (MuJoCo, 4 worms): 1.5× → 0.10 · 3× → 3.81 · 5× → 6.18 · 10× → 13.44 body lengths / 200 moves.
→ **the real worm needs ≥ 5× anisotropy** → passive wheels per segment, not tape scales.
HARDWARE.md: requirements table (friction, tracking ≤ 2.5 mm per frame with 10-frame averaging, servo time ~15 min total), parts list ≈ ₹3,000 per worm, software path, the first 3 bench tests, known limitations.

## (actual clock 13:10; the earlier headers' times were estimates, slightly ahead) Round 54: fixing the frozen-joint limitation
Body law changed: neighbours = **the shortest rigid connections that join all markers** (minimum spanning tree over rigid pairs, by mean distance), instead of "all rigid pairs".
A frozen joint makes markers across it rigid, but they're farther apart than true neighbours.
- Toy regression: body plan 20/20 already at 50 actions (it was 13–19/20).
- Frozen motor (MuJoCo, all faults on, 6 worms), distance in 200 actions:
  | | distance |
  |---|---|
  | before damage | 7.14 |
  | **relearn from scratch (1500 moves)** | **7.06**: body discovery 6/6 (was 0/6) |
  | self-repair, replan only | 1.55 |
  | self-repair + 300 practice | 2.28 |
  | self-repair + 1000 practice | 3.60 |
  | hand-designed wave on the damaged body | 1.66 |
  Bug found and fixed: practice was evaluated on a fresh body frozen at a different angle.
- **A worm with one of its 3 joints dead can still crawl about as well as before, if it discovers a new gait.** Relearning from scratch gives 99% of pre-damage, 4× the engineer's wave on the damaged body.
  Cheaper repairs recover 22–50%. Confound: relearning froze the joint straight; repairs froze it wherever it was (often bent).
- Director gate (≥ 70% of pre-damage and above the hand wave): **passed by relearning** (~13 min of servo time), not by cheap repair.

## 13:10 Round 55: self / other / object in MuJoCo with camera noise (`worm/mj_others.py`)
Two MuJoCo worms 6 body lengths apart + a dry-friction block; 11 shuffled markers; noise 0.05 segment per frame, 10 frames averaged; 400 actions; 10 scenes per condition.
| other worm | markers right | scenes fully right | other's body found as a 4-link chain |
|---|---|---|---|
| independent | 0.982 | 8/10 | 10/10 |
| responsive (copies my previous command) | 0.991 | 9/10 | 9/10 |
Same as the toy-physics result (0.98/0.99). Prior art to cite: contingency-based self/other detection (e.g. Watson; Gold & Scassellati 2009). What's ours is that the same law learner does it alongside body, gait and repair.
(The example-label printout is in shuffled order, a display bug; the scores are unaffected.)

## 13:12 Round 56: leading another agent (`worm/lead.py`, toy physics)
B repeats A's previous command (a responsive agent). A babbles 1500 moves, finds B's markers by lag-1 contingency (9/10 scenes), then learns **B's body and gait in terms of its own commands** with the unchanged learner (`gait.plan_from`), and drives B.
B's distance in 200 moves: **lead 14.8** (min 7.9) · A's own gait copied by B 12.2 (min 3.7, high variance) · random 1.95.
→ An agent can learn to *use* another agent's responsiveness. The advantage over the naive "just do your own gait" is modest (+21%) but more consistent.
Caveat: "copies my command" is the simplest possible responsiveness; real coordination would need the other to have its own goals.

## 13:25 Rounds 57–58: Director plan + CURIOSITY-driven babbling (`worm/curious_babble.py`): POSITIVE (modest)
Director (13:10): (1) curiosity, the user's core requirement (all worm babbling had been random); (2) two worms linked tail-to-head (cooperation without contact chaos); (3) if time: curiosity on the linked body.
Set-up: toy physics, all faults (noise 0.05, 20% failures, 10-frame averaging). 30 random moves → body plan, then:
**curious** = in the current posture, the least-tried command; **random**; **sweep** = fixed odometer walk over postures, trying untried commands (coverage heuristic). Gait from the whole record; distance over 200 moves averaged over 3 test runs; **48 worms**.
| budget | random | curious | sweep | curious − random (se) | curious wins |
|---|---|---|---|---|---|
| 200 | 4.49 | 5.76 | 4.49 | +1.27 (0.55) | 30/48 |
| 500 | 6.92 | **9.45** | 4.04 | +2.52 (1.08) | 30/48 |
| 1000 | 9.86 | **13.67** | 5.36 | +3.81 (1.19) | 32/48 |
| 2000 | 14.19 | 14.39 | 6.35 | +0.20 (0.91) | 27/48 |
- **Curiosity reaches random-2000 quality with about 1000 moves (~2× less experience)**, and +37–39% at 500–1000. The advantage vanishes once data is plentiful (expected).
- It isn't "just coverage": my coverage sweep was the worst (caveat: it walks to postures open-loop, wasting moves when servos fail; a better sweep could do better).
- Earlier runs with 8 and 24 worms gave noisier estimates (+75% and +48% at 500): per-worm variance is large, so the 48-worm figure is the one to trust.

## 13:40 Rounds 59–60: two worms LINKED tail-to-head (`worm/linked.py`, toy physics, 20% failures, posture read directly)
Each worm controls only its own 3 joints; turns alternate; joint 3 is a rigid connector. Distance in segments per 200 turns.
| condition | 2k random | 20k random (8 seeds) | 2k curious | **20k curious (8 seeds)** |
|---|---|---|---|---|
| (a) solo gaits, unchanged | 7.11 | 6.91 | n/a | 7.04 |
| (b) independent learners, own posture only | 3.05 | 7.93 | 1.87 | **11.02** (beats its (a) in 7/8) |
| (b2) independent, also see the partner's posture | 2.69 | 2.71 | 2.44 | 2.46 |
| (c) one central brain, 6 joints | 2.60 | 2.44 | 3.10 | 3.75 |
| random actions | 1.96 | 2.61 | n/a | 3.10 |
| (d) one worm alone | 15.3 | 12.6 | n/a | 12.3 |
- With **curious shared babbling, two independent learners with no coordination rule learn a joint gait +57% over running their solo gaits** (+39% over random babbling). Director gate ((b) ≥ 1.2 × (a)): **pass at 20k curious; fail at 2k and with random babbling**.
- Learners with the full 6-joint state (b2, c) fail: about 15,600 postures is too sparse for the tabular model even at 20k. "Central = upper bound" doesn't hold with this learner; it needs generalisation across postures (e.g. a factored/rule model), an open problem for the law learner.
- Linking doesn't make the pair faster per body length than a single worm.
- Not repeated in MuJoCo: 20k babbling moves on a 9-marker MuJoCo body would take about 40 min per seed.

## 13:35 Round 61: a generalising (factored) central learner for the linked 6-joint body (`worm/linked_factored.py`)
Reward model = additive (own-half posture × action) + (partner-half posture × action), least squares; transition law = the commanded joint moves one step (clipped). Vectorised value iteration over all 2 × 15,625 states. 8 seeds, segments per 200 turns:
| | 2k curious | 20k random | **20k curious** |
|---|---|---|---|
| factored central | 1.24 | 13.56 (2 seeds fail: 0.5, 0.1) | **16.02** (2 seeds weak: 5.3, 4.0) |
| (b) independent learners | 2.30 | 7.93 | 11.02 |
| (a) solo gaits | 7.94 | 6.91 | 7.04 |
- With enough data, **generalising across postures (a factored law) beats memorising them**: 16.0 vs the tabular central 3.75, and it beats the independent learners (11.0). Curiosity helps again (+18% over random; fewer collapsed seeds).
- At 2k the factored model is under-determined (1,500 coefficients vs about 1,000 samples per worm) → fails. Data efficiency for big bodies remains open.
- In body lengths the joined pair (~8 segments) still doesn't beat a single worm (~3 body lengths / 200 moves).

## (13:30) User's long-term vision for the embodiment track
"Many such organisms should hang, form into shapes and help each other in ways even we can't imagine."
Roadmap implications: attach/detach hardware (magnets at the head and tail, about ₹200); learners that scale with the number of organisms (factored "my part + your part" laws, Round 61); curiosity as the open-ended drive rather than fixed goals.
Prior art (designed, not discovered, coordination): Kilobots, M-Blocks, Swarm-bots, particle robots (Nature 2019).

## (13:45) Rounds 62–63: Director step-back + curiosity in MuJoCo (`worm/mj_curious.py`): PASS
Director corrections, adopted for FINAL:
- "curiosity" here = **closed-loop novelty-seeking (least-tried command in the current posture)**; it IS a form of coverage. My sweep baseline was a weak straw man.
- The 48-worm toy result overlapped the earlier seeds; "~2×" rests on one comparison.
- Linked worms: thin (passes in 1 of 4 conditions, 8 seeds, toy physics, posture read directly). The factored learner was *given* the motion law and the two-half split.
- Call it **"coordination without communication"**, not useful cooperation (no per-body-length payoff).
Test: MuJoCo, all faults (noise 0.05 segment, 10-frame average, 20% failures), **10 fresh worms (seeds 100–109)**:
| budget | random | curious | ratio | curious wins |
|---|---|---|---|---|
| 500 | 6.02 | 7.06 | 1.17 | 6/10 |
| **1000** | 8.30 | **10.92** | **1.32** | **9/10** |
Gate (≥ 1.2× at 1000 and ≥ 7/10 wins): **PASS**. Novelty-seeking babbling transfers to real physics.
Experiments stop here; writing FINAL.md.

## (actual 13:45) Rounds 64–66: data-efficient laws for the linked body + the agent choosing its own law
Factorisations of the reward law (linked worms, toy physics, curious babbling, 8 seeds; segments per 200 turns):
| babbling | full (1,500 coefficients) | **own half + partner's boundary joint (780)** | per joint (180) | solo gaits (a) | independent (b) |
|---|---|---|---|---|---|
| 2k | 1.24 | **5.92** | 1.13 | ~7.9 | 2.30 |
| 5k | 2.72 | **9.99** (beats (a) on 6/8) | 1.15 | 8.15 | 3.39 |
| 20k | 16.02 | n/a | n/a | 7.04 | 11.02 |
- The right *level* of simplicity matters: per-joint is too simple (it can't represent how own joints interact), full is too big for little data.
- **Choosing the law by held-out prediction error FAILS**: it picks per-joint at 2k/5k (8/8), the law that crawls worst; at 20k it picks full. Predicting the average outcome ≠ capturing what the gait needs.
- **Choosing by a short test drive** (60 turns of each candidate's policy on the body, +180 moves) **picks well**: boundary 8/8 at 2k, 7/8 at 5k; the chosen law crawls 5.92 / 10.19 vs best-in-hindsight 5.92 / 10.30.
→ A useful scientist habit: judge candidate laws by what they let you *do*, not only by how well they predict.
Caveats: the candidate factorisations were written by me (not discovered); the linked pair still isn't better per body length than one worm; toy physics.

## (actual ~13:55) Rounds 67–68: Director step-back 3 + the worm DISCOVERS its law structure (`worm/discover_law.py`): FAIL, plus a correction
Director: the winning law in 64–66 was hand-written (picking 1 of 3 is weak evidence); "prediction fails" was only tested with one measure; test-drive selection ≈ judging models by the reward they earn (objective mismatch, Lambert et al. 2020); seeds were reused; the 180 test-drive moves weren't given to the baselines.
Search: law = sum of terms (subset of relative joints o0..o2, p0..p2, interacting) × own action; greedy growth (add a joint term, or merge a joint into a term, max 3). Total budget 5000 moves including all test drives; **fresh seeds 200–207**.
| method | mean distance | uses partner boundary p0 | beats solo |
|---|---|---|---|
| greedy + 60-turn test drives (2500 babble + ≤ 2500 drive moves) | 7.58 | 5/8 | 4/8 |
| greedy + held-out command-ranking accuracy (control, 5000 babble) | 0.99 | **8/8** | 0/8 |
| hand-written law (own3 + p0), 5000 babble | 8.87 | n/a | 4/8 |
| solo gaits (a) | **9.10** | n/a | n/a |
- Gate (≥ 90% of hand, p0 found, beats solo on ≥ 6/8): **FAIL**. Two seeds stuck at the trivial law (o1); noisy 60-turn drives + greedy search stop early.
- The ranking measure finds the right *ingredient* (p0, 8/8) but not own-joint interactions → useless policies. Partial evidence that prediction-style scores find relevant variables but miss what control needs.
- **CORRECTION to Rounds 64–66:** on fresh seeds the hand-written boundary law at 5k (8.87) does **not** beat solo gaits (9.10); the earlier 9.99 vs 8.15 was seed-specific. At 5k the linked pair has no learned-coordination benefit; only the 20k results (Rounds 60–61) show one.
Exp 2 (3 linked worms) skipped: it depended on Exp 1 passing.

## (actual ~13:50) Round 69: magnet / gap-crossing gate (`worm/gap.py`, toy physics; `Worm.grip` added): DROPPED (confounded)
A gap with no grip, 4.5 segments (> one worm's length 4). Single worm vs two joined worms, each running its solo gait, 600 turns, 8 seeds: **neither crosses (0/8 each)**; both stall near the gap edge.
Control on flat ground: the centroid ends anywhere from −13 to +44. **The gaits don't head straight for the gap** (no steering; half go backwards), so this set-up can't tell whether joining helps.
A proper test needs learned steering on the joined body plus a learned attach decision; it didn't fit the 30-min box. Dropped per the Director's rule.

## (actual ~14:00) Rounds 70–71: gap crossing WITH steering (`worm/gap2.py`) + learning when to join (`worm/when_join.py`)
Each worm learns alone (2000 random moves) three gaits, forward + k·turn; a body steers by the bearing of its whole axis to a target beyond the gap. Joined = two worms taking turns. 8 seeds, 800 turns:
| gap width (worm length = 4) | single crosses | two joined cross |
|---|---|---|
| 0 (flat control) | 8/8 | 8/8 |
| 1 | 7/8 | 8/8 |
| 2 | 6/8 | 8/8 |
| **3** | **0/8** | **8/8** |
| 4.5 | 0/8 | 0/8 |
→ **Joining lets the body cross gaps a single worm can't** (3 segments); there's still an upper limit (4.5). The joining itself was given (not discovered), and the physics is toy (grip 0 over the gap, no gravity or sagging).
When to join: 30 episodes, random widths 1–3; joining costs 150 turns. A count-based learner, trying the untried option first:
crossed 27/30 (1.62 crossings per 1000 turns) and learned to join at width 3 (5/5 late episodes), vs always-alone 13/30 (0.69) and **always-join 30/30 (1.82)**.
Under this cost model always-join dominates, so "learning when to join" isn't a real test; the learner pays a small exploration price. A meaningful version needs a real cost to joining (e.g. the partner has its own task).

## (actual ~14:15) Rounds 72–73: Director step-back 4 + discovering attachment when stuck (`worm/join_discover.py`): FAIL (partial)
Director corrections, adopted: the gap result is confounded with body length ("a longer body crosses wider gaps"; joining is one way to get one). The 4.5 failure is unexplained (turn-taking/steering?). Taking turns is a schedule we wrote. Drop the "when to join" result. The 5k correction must reach FINAL.
Set-up: two separate worms in convoy (A ahead, B 5 behind), each steering with gaits learned alone toward a target beyond a 3-wide gap. `attach` works only if A's tail and B's head are < 1 segment apart and roughly aligned. Fresh seeds 300–307, 1500 turns.
| policy | crossed | attached |
|---|---|---|
| never attach | 0/8 | 0/8 |
| novelty (attach at first opportunity) | 8/8 (7/8 with collisions) | at turns 35–48, i.e. before the gap: not a choice |
| **surprise (attach only when stuck)**, no worm-worm collisions | 1/8 | 2/8 |
| **surprise**, crude collisions (a move into the other body is blocked) | **3/8** | 3/8, and **all 3 crossed** |
- Diagnosis: the toy physics had no worm-worm collisions, so the stuck pair ended up side by side/overlapping, not nose to tail. Crude collisions help, but in 5/8 runs the ends weren't close or aligned enough when stuck.
- Gate (attach and cross ≥ 6/8): **FAIL**. Partial evidence: when surprise-driven exploration does attach, joining solves the gap every time. The contact rule wasn't loosened afterwards (avoids tuning to the result).

## (actual ~14:20) Round 74: attachment at the gap in MuJoCo (real worm-worm collisions; `worm/mj_attach.py`)
Two MuJoCo worms (body, gaits and steering each learned alone, hidden wiring) in convoy; gap with grip ~0; `attach` = activate a magnet-like ball joint (MuJoCo `connect` equality, tail site ↔ head site), possible only within 0.6 segment. Fresh seeds 400–407, 600 moves.
| condition | crossed |
|---|---|
| flat ground, never attach (control) | 8/8 |
| 3-segment gap, never attach | 0/8 (also 0/8 at 4 segments) |
| 3-segment gap, **novelty** (attach at first touch) | **7/8**; attached at moves [526, 0, 49, 60, 255, 348, 24, none]: several only when they met at the gap |
| 3-segment gap, **surprise** (attach only when stuck) | 2/8 (attached 3/8) |
- In real physics, **two worms that attach when they touch cross a gap neither crosses alone** (7/8 vs 0/8). Attaching is tried because it's novel, not because it's known to help.
- The stricter "attach only when stuck" rule still fails (2/8): being stuck and touching rarely coincide. A richer curiosity (e.g. remembering that an untried option exists and seeking contact) would be needed.
- Caveats: the attach action and its condition were designed; the gap is modelled as lost grip (no gravity); the joined body steers by its whole axis (designed).

## (actual ~14:35) Rounds 75–76: Director step-back 5 + GOAL-DIRECTED curiosity for attaching (`worm/mj_attach.py`, MuJoCo): FAIL, plus a non-replication
Director: Round 74's 7/8 had 4/7 attachments before the gap ("always join" by another name); the "joined from move 0" control was missing; the body-length confound still applies; say "full physics engine"; collisions were a post-hoc change. FINAL corrected.
Goal-directed arm: remember the situation in which `attach` was first offered (untried; the logged head–tail offset); when stuck, the back worm steers to restore it, then attaches. **Fresh seeds 500–507**, 3-segment gap, 600 moves:
| arm | crossed | attach moves |
|---|---|---|
| never | 0/8 | n/a |
| **joined from move 0** | **8/8** | all 0 |
| novelty (attach at first touch) | **3/8** (did not replicate Round 74's 7/8) | [46, none, 37, none, none, 66, 0, none] |
| goal-directed (only after stuck) | **1/8** | stuck detected in 4/8; attached 2/8 |
- **Joining itself solves the gap** (8/8 vs 0/8). Every curiosity rule tried for *deciding* to join failed (surprise 2/8, goal-directed 1/8), and novelty's 7/8 was seed-specific (3/8 on fresh seeds).
- Why goal-directed failed: in 4/8 runs the stuck state wasn't detected with an offer remembered; when it was, the back worm reached the tail and attached in 2 of 4.
Stopping this line (Director rule). From 16:30 only FINAL edits.

## (actual ~14:25) User decision: no language model
The user asked why an LLM would be needed; on reflection it isn't. Decision: **stay fully self-discovered**. Fix law-structure search with better search, longer or repeated test drives, and curiosity that targets experiments distinguishing candidate laws.

## (actual ~14:30–15:00) Rounds 77–81: quick iterations on law-structure search (`worm/discover_law.py`; fresh seeds 200–207; toy physics; curious babbling)
Mean distance (segments / 200 turns) | partner boundary joint found:
| variant | 5k budget | 8k | 10k |
|---|---|---|---|
| greedy + 1 × 60-turn test drive (Round 68) | 7.58, 5/8 | n/a | n/a |
| greedy + 3 × 40/60-turn drives | n/a | **9.22, 6/8** | 7.76, 5/8 |
| + pair-term steps (wider neighbourhood) | 2.71, 3/8 | 6.78, 6/8 | n/a |
| imagined drives (cross-fitted model, no move cost) | **1.04**, 3/8 | n/a | n/a |
| successive halving (20-turn screen, 3 × 60 for top 2) | 4.50 (7.07 with pairs), 5/8 | 4.34, 5/8 | n/a |
| reference: hand law 8.87 · solo gaits 9.10 (5k) | | | |
- Failure modes: (i) **plateau**: single-joint laws all crawl ~1, so greedy stops before reaching an interaction; (ii) real test drives are expensive, so wider searches run out of budget; (iii) **imagination misleads**: simple models predict great gaits that crawl ~1 (the same trap as prediction-based selection); (iv) high seed-to-seed noise: results swing with settings, so differences of ±2 aren't meaningful at 8 seeds.
- Best variant (repeated drives, 8k) only matches solo gaits. **Law-structure discovery for the joined body remains unsolved.** No variant passes the Round 68 gate.

## (actual ~15:10) Rounds 82–84: build on solo knowledge → the worms DISCOVER a better coordination law than mine
Diagnosis of the search failures: the plateau (single-joint laws all crawl ~1). Fix: **start the search from what each worm learned alone** (its own 3 joints interact) and search only for what to add.
Also: least squares → ridge on observed features (SVD failure at 20k). Fresh seeds 200–207, toy physics, curious babbling; test-drive moves count toward the budget.
| | 5k budget | **20k budget** |
|---|---|---|
| search from the solo law (60-turn drives; 2 × at 20k) | 9.41 (p0 found 3/8; about 3,200 moves used) | **21.27** (range 14.6–24.8) |
| my hand-written law (own3 + p0), all budget as babbling | 8.87 | 15.08 |
| solo gaits (a) | 9.10 | 9.80 |
- At 20k: **the discovered law beats my hand-written law on 7/8 pairs (+41%) and solo gaits on 8/8 (+117%)**, at equal total budget.
- The laws it found mostly add **(p1 × p2)**: how the partner's two outer joints are bent together, roughly the partner's *rhythm/phase*, rather than my "boundary joint" (p0 in only 2/8). A coordination law I didn't think of.
- At 5k: no benefit from partner terms exists (consistent with the Round 68 correction); the search correctly stays near the solo law.
- Caveats: the starting structure "own 3 joints interact" is justified as solo knowledge, but here it's given rather than transferred from an actual solo learning run; toy physics; posture read directly; 8 seeds.

## (actual ~15:20) Round 85: REPLICATION of the discovered coordination law on fresh seeds 210–217 (20k budget)
discovered law (search from the solo law) **21.10** (p0 found 0/8) · hand-written law 15.20 · solo gaits 7.62.
→ Replicates Round 84 (21.27 / 15.08 / 9.80). Two independent sets of 8 fresh pairs agree. (Per-seed wins weren't printed for this set; means only.)

## (actual ~15:35) Round 86–87: data-efficiency curve for the discovered coordination law (ridge fit throughout)
Distance (segments / 200 turns); test-drive moves count toward the budget.
| budget | seeds | discovered law (from solo) | hand-written law | solo gaits |
|---|---|---|---|---|
| 5k | 200–207 | **13.73** | 8.93 | 9.10 |
| 5k | 210–217 | **12.00** (beats solo 6/8) | 10.35 | 8.62 |
| 10k | 200–207 | **18.17** | 16.29 | 9.60 |
| 20k | 200–207 | **21.27** | 15.08 | 9.80 |
| 20k | 210–217 | **21.10** | 15.20 | 7.62 |
- The discovered law is best at every budget and on both seed sets. At 5k the gain over solo gaits is +32–51%, which corrects the Round 82–84 statement "no benefit at 5k". That statement came from the old least-squares fit; the hand-law 5k numbers barely changed with ridge (8.87 → 8.93), but the search improved a lot.
- Per-pair variance at 5k is large (2.1–21.2): pairs whose search adds no partner term stay at solo level.

## (actual ~15:30) User idea: hundreds or thousands of organisms → capabilities multiply
Answered: plausible for specific tasks (bridging, carrying, spreading out to explore; cf. ant bridges and rafts) if laws stay *local* (the discovered partner-rhythm law is local). Risks: interference (Round 50), combinatorial explosion for whole-group models (Round 60), no per-body-length gain in plain locomotion. Added as next step 4 in FINAL: scaling study with N = 3, 10, 100 using local laws, measuring which abilities grow with N.

## (actual ~15:35) User: train on small combinations first and build up (curriculum)
Agreed; supported by Rounds 82–87 (the search succeeded only when it started from solo knowledge). Plan: solo → pair (done) → chain of 3 reusing the pair law per neighbour → 10 → 100. First test: a 3-chain initialised from pair laws vs from solo only, at equal budget.

## (actual ~15:50) Round 88: curriculum step 3: carry the pair law over to chains (`worm/chain.py`, toy physics): NEGATIVE for N=3
Chains of N worms; each plans locally (own posture + neighbour 'rhythm' joints as context; value iteration over own 125 postures per context). Same curious babbling for all laws; seeds 200–207; distance over 100·N turns.
| N | babble per worm | own-only | pair law, all neighbours | pair law, one neighbour |
|---|---|---|---|---|
| 2 | 2500 | 7.97 | 6.17 (3/8) | n/a |
| 2 | 5000 | 9.80 | **13.91 (7/8)** | n/a |
| 3 | 2500 | 12.96 | 10.68 (5/8) | n/a |
| 3 | 5000 | **16.58** | 12.00 (3/8) | 17.16 (3/8) |
| 3 | 10000 | **17.40** | 15.22 (2/8) | 14.86 (2/8) |
- For pairs, the local planner reproduces the coordination gain (13.9 vs 9.8, 7/8). **For 3-chains, the carried-over law doesn't help.** Own-joints-only is best at every budget.
- Likely causes (untested): the planner treats neighbours as frozen context; the middle worm has 25× more contexts to learn from; or the "rhythm" law is pair-specific. The curriculum idea isn't refuted, but this naive transfer fails.

## (actual ~15:55) Round 89: discovered coordination law in MuJoCo (`worm/mj_law.py`): PASS
Two MuJoCo worms joined rigidly (9-marker chain, joint 3 held), 20% servo failures, curious babbling, 5k budget, fresh seeds 600–607. The same experience is used for all laws (the search uses its first 4,000 moves plus 1,000 test-drive moves). Distance in segments / 200 turns.
| law | mean | per pair |
|---|---|---|
| own joints only | 3.14 | 2.6, 0.2, 2.8, 6.2, 0.9, 2.7, 3.5, 6.2 |
| hand-written (+p0) | 7.98 | 5.9, 0.6, 15.4, 11.5, 1.6, 11.8, 4.5, 12.6 |
| **discovered (search from solo)** | **12.87** | 6.1, 6.9, 18.1, 14.0, 14.7, 14.4, 16.4, 12.3 |
- Discovered beats own-only 8/8 and hand-written 7/8, in full physics. Laws found: p0 in 5/8, (p1·p2) or (p0·p1) pair terms in 4/8; every pair added some partner term.
- Own-only is much weaker in MuJoCo than in toy physics (3.1 vs about 9), so in real contact physics ignoring the partner hurts more.
- The first 10k attempt timed out (MuJoCo runs about 32 moves/s); the 5k version took 8.8 minutes on 8 processes.

## (actual ~16:00) Round 90: 3-worm chains with test-drive law selection (`worm/chain.py`, toy physics, seeds 200–207, 5k babble per worm)
| N | own only | rhythm law (p1·p2) | boundary law (p0) | selected by 3 test drives |
|---|---|---|---|---|
| 2 | 9.80 | **13.91** (7/8) | 10.09 (5/8) | 13.16 (5/8) |
| 3 | 16.58 | 12.00 (3/8) | 13.45 (3/8) | 17.41 (4/8) |
- Test-drive selection protects against bad laws: 3-chains end up at own-only level instead of worse. But **no neighbour law helps a 3-chain** with this local planner.
- Leading hypothesis: with N=3, both neighbours move between a worm's turns, so the neighbour context it planned on is stale, while a pair partner moves exactly once. Next test, not run: plan on the *predicted* neighbour posture, or let worms move simultaneously.

## (actual ~16:05) Rounds 91–92: diagnosing the 3-chain failure (toy physics, seeds 200–207)
- **Greedy (no lookahead), VI=0:** everything gets worse: N=2 own 7.23, rhythm 1.81, p0 5.47; N=3 own 6.24, rhythm 3.08, p0 2.00. Planning ahead matters, and neighbour laws are worse without it even for pairs. This doesn't support the stale-plan hypothesis.
- **3 worms, only the first 2 move (third is a passive tail; 7.5k babble each):** own 24.60, rhythm 22.45 (beats own **6/8** but lower mean), p0 24.57 (4/8), selected 28.05 (4/8). Mixed, but closer to the pair picture than the three-mover chain (3/8). Weak evidence that **three simultaneous learners** is the problem, rather than the extra body.
- Next idea (not run): learn the neighbour's *policy* (what it will do next) and plan on the predicted neighbour posture, i.e. a simple theory of mind for each neighbour.

## (actual ~16:00) Round 93: user's curriculum for 3-chains (`worm/chain_curr.py`, toy physics, seeds 200–207, equal budget 15k): NEGATIVE
Stage 1: worms 0 and 1 learn as a pair (worm 2 passive). Stage 2: worm 2 joins and babbles while 0 and 1 run their policies. Laws chosen by test drive.
- curriculum **13.70** vs all-at-once **17.41** (curriculum wins 3/8).
- With a stage 3 where everyone refits on all the experience: 14.61 vs 17.41 (3/8).
- Probable cause: stage-2 data for worms 0 and 1 is on-policy (not exploratory), and the pair stage learned with a still tail, so it doesn't transfer to a moving one. The curriculum idea isn't refuted, but this form doesn't work.

## (actual ~16:15) Round 94: plan with a learned model of how the neighbour's rhythm drifts ("predict"), `worm/chain.py` (toy physics, seeds 200–207, 5k babble per worm)
Each worm learns P(neighbour rhythm at my next turn | now) from experience, and value iteration runs over (own posture × neighbour rhythm).
| N | own | rhythm (frozen ctx) | **predict** | predict, ends only | predict, middle only | selected |
|---|---|---|---|---|---|---|
| 2 | 9.80 | 13.91 (7/8) | **15.92 (8/8)** | n/a | n/a | 15.84 (7/8) |
| 3 | 16.58 | 12.00 (3/8) | 6.43 (0/8) | 15.15 (3/8) | 9.18 (2/8) | 16.70 (2/8) |
- **Pairs: predicting the partner is the best law so far** (+62% over own, 8/8; better than the frozen-context rhythm law).
- **3-chains: it fails, and the middle worm is where it breaks.** With two neighbours, its model has 125 × 625 states; the drift model is learned from exploratory babbling, so it doesn't match the neighbours' actual policies. Next idea (not run): refit the drift models on-policy (drive, refit, repeat), or have the middle worm attend to one neighbour only.

## (actual ~16:15) Round 95: on-policy refit (80% babble, then 2 × 10% acting with the current plan, refit): NEGATIVE
| N | own | own, on-policy | predict | predict, on-policy |
|---|---|---|---|---|
| 2 | 9.80 | 9.67 | **15.92** | 12.62 |
| 3 | **16.58** | 10.78 | 6.43 | 10.02 |
- Trading exploratory data for on-policy data hurts the pair result and doesn't rescue 3-chains (predict improves 6.4 → 10.0, but stays below own-only). Own-only also drops (16.6 → 10.8): the 3-chain numbers are fragile to small data changes.

## (actual ~16:20) Round 96: replication of Round 94 on seeds 210–217 (pairs, 5k per worm): "predict" does NOT replicate
own 10.50 · rhythm 8.18 (3/8) · p0 10.09 (3/8) · predict 11.07 (4/8) · **selected by test drive 14.47 (6/8)** · own on-policy 12.32 · predict on-policy 14.90 (7/8).
- Which fixed law wins changes from one seed set to the next; at 8 pairs, noise dominates differences between fixed laws.
- **What does replicate across sets is choosing the law by test drive**, here and in Rounds 84–87 (the search from solo knowledge, which is test-drive based). Retract "predict is the best law so far" (Round 94).

## (actual ~16:20) User asked: "only testing in 2D?" Yes: toy physics is 2D, and MuJoCo was planar (slide x/y + hinge z, no gravity). Added to FINAL as a limitation; next step is 3D with gravity (first test: discover lifting the head over a step).

## (actual ~16:35) Round 97: first 3D step (`worm/mj3d.py`, `worm/mj3d_gait.py`): a MuJoCo worm with gravity, free base, floor contact with ISOTROPIC friction, 4 joints alternating pitch/yaw
Stable and fast (300 moves in 0.3 s). Tabular learner over its own joint angles (read directly), curious babbling, value iteration; 8 worms (seeds 700–707); distance in segments over 200 moves.
| joints | 3k | 10k | 20k babble | random |
|---|---|---|---|---|
| 3D: all 4 | 2.18 | 1.90 | **3.76** (5.5, 9.0, 9.4 on 3 worms; under 1 on 3) | about 2 |
| flat: yaw only | 0.53 | 0.56 | 0.56 | about 0.8 |
| up-down: pitch only | 0.52 | 0.51 | 0.52 | about 1.4 |
- As predicted, flat bending can't crawl with isotropic friction. Using the third dimension, **3 of 8 worms discovered a gait reaching 5–9 segments** at 20k; the rest failed. Preliminary: a 625-posture table learns slowly, and "random" is a random walk, not directed travel.
- Next in 3D: the anisotropic version (passive wheels, as in the hardware plan) plus gravity, and the head-over-step task.

## (actual ~16:50) Rounds 98–99: 3D worm with passive wheels + gravity: an inchworm gait DISCOVERED
- Bug found and fixed: MuJoCo uses the max friction of the two geoms, so the capsule default (1.0) cancelled the low-friction "wheels". Fixed by lowering both. (Round 97's isotropic run is unaffected: still isotropic, friction 1.0.)
- Wheels: a segment touching the floor gets drag 0.3·(v_axial + 10·v_sideways); a lifted segment gets none.
- Hand-written sideways wave (yaw joints only): 8.88 segments / 200 moves; with all joints: 4.58.
- Learned (5k curious babbling, tabular over own angles, 8 runs, seeds 700–707):
| joints | learned | random |
|---|---|---|
| yaw only (flat bending) | **13.02** | 0.40 |
| **pitch only (up-down)** | **12.41** | 0.47 |
| all 4 (625 postures) | 1.58 | 0.56 |
- **With up-down joints only, the worm discovered an inchworm-like gait that beats my hand-written wave**, using lifting: a lifted segment escapes the wheel drag. That's a genuinely 3D behaviour, found without instructions.
- All-joints learning fails at 5k: the posture table is 25× bigger (the data curse). The fix to try: the factored/law-search approach from Rounds 82–89, on top of the single-plane solo laws (the curriculum idea: learn each plane, then combine).
- Caveats: joint angles read directly (no 3D body discovery yet); deterministic physics (the 8 runs differ only in babbling order).

## (actual ~16:40) Round 100: 3D all-joints, factored "planes" law (`worm/mj3d_factored.py`; wheels; 5k babble; seeds 700–707)
full table 1.58 · **planes (up-down law + sideways law, added) 5.58** · planes + shrunk full correction 3.89 · **selected by test drive 6.77** (8 pairs: 0.8–10.6).
- Combining the two simple single-plane laws gives 3.5× the full table, and test-drive selection lifts it to 4.3×. The same recipe as for the joined worms: simple structured laws, chosen by trying them.
- Still below single-plane worms (12–13): exploring all four joints spreads 5k moves thin. Next idea, not run: a real curriculum, where it practises each plane alone first, then combines.

## (actual ~16:45) Round 101: 3D curriculum (user's idea): practise each plane alone, then plan with all joints (same 5k budget)
| babbling schedule | full | planes | selected |
|---|---|---|---|
| all joints from the start (Round 100) | 1.58 | 5.58 | 6.77 |
| **pitch-only 50% then yaw-only 50% (curriculum)** | **12.37** | **12.39** | **12.39** (all 8 runs 12.3–12.5) |
| pitch 40%, yaw 40%, then all joints 20% | 1.82 | 1.99 | 2.54 |
- **The curriculum works here: 2.2× the best all-at-once result and 7.8× the plain table.** It reaches single-skill level (inchworm about 12.4) but doesn't exceed the best single skill (yaw-only 13.0): it doesn't yet *combine* the skills into something new.
- Fragile: adding a final 20% of all-joint exploration collapses it (about 2). Likely cause: the plan steers into postures with only a few noisy samples. Untested.

## (actual ~16:55) Round 102: wariness of rarely-tried moves (R − 0.005/√(n+1)) fixes the 3D fragility
| schedule | full | planes | planes+ | selected |
|---|---|---|---|---|
| all at once | 1.58 | 8.16 (was 5.58) | 5.56 | **9.41** (was 6.77) |
| curriculum planes 50/50 | 12.34 | 12.34 | 12.34 | 12.34 |
| curriculum 40/40 + 20% all joints | 9.53 | 7.84 | 10.84 | **12.44** (all 8 ≥ 12.3; was 2.54) |
- Recipe that works in 3D: **curriculum + simple structured laws + test-drive selection + wariness of the unknown.** Each piece helps; together they're robust on 8/8.
- Still capped at the best single skill (about 12.4–13); no combined 3D gait beyond it yet.

## (actual ~16:55) Round 103: 3D curriculum + wariness at 10k babble
full 5.54 · planes 9.41 · planes+ 9.37 · selected 11.06 (7/8 at 12.3–12.5, one at 1.4). **No combined gait beyond about 12.5** even with 2× data; the ceiling is the best single-plane skill. Combining skills into something new needs a different mechanism, e.g. composing skill *sequences* or a search over cross-plane terms, as in Rounds 82–89.

## (actual ~17:05) Round 104: 3-chains, each worm picks its own neighbour law by test drive (coordinate ascent), two seed sets
| seeds | own | shared law, selected | **per-worm selected** |
|---|---|---|---|
| 200–207 | 16.58 | 16.98 | 18.11 (4/8) |
| 210–217 | 15.42 | 13.58 | 13.31 (1/8) |
- No consistent gain: a small plus on one set, a loss on the other. With 40-turn test drives, the selection noise (4 worms × 3 alternatives) eats any benefit. **3-chain coordination remains unsolved today.**

## (actual ~17:15) Round 105: 3D step test (`worm/step3d.py`): flat-trained gaits do NOT transfer to a step
Trained on flat ground (wheels, 5k, planes law + wariness), tested with a low box across the path just beyond each end:
| worm | flat | 1.2 cm step | 2.5 cm step |
|---|---|---|---|
| yaw only | 12.22 | 4.26 | 4.19 |
| pitch only (inchworm) | 12.39 | **1.18** | 1.25 |
| curriculum (planes law, no selection) | 7.84 | 1.13 | 1.13 |
- Hypothesis "the lifting gait gets over steps" is **refuted** for flat-trained policies: the inchworm gets stuck. The yaw worm probably slides along the step. Climbing has to be learned or practised on uneven ground; transfer from flat ground doesn't come for free.

## (actual ~17:15) Round 106: practising on the step terrain (1.2 cm) doesn't help either, BUT the test is flawed
Trained with the step present: yaw 2.59 / pitch 1.42 / curriculum 2.59 on the 1.2 cm step (flat: 12.7 / 12.4 / 9.2).
- **Modelling flaw found:** the wheel model gives grip only to segments at floor height (z < 0.022), so a segment on top of the step has no wheel grip, and climbing is penalised by construction. Rounds 105–106 are therefore **inconclusive**. Fix next time: detect wheel contact from MuJoCo contacts, not height.

## (actual ~17:25) Round 107: step test with contact-based wheel grip (flaw fixed), practising on the 1.2 cm step
yaw 3.08 / 3.30 · pitch 1.2 cm 3.34 / 2.5 cm 1.20 · curriculum 2.44 / 1.18 (flat: 12.3 / 12.3 / 9.2). With the flaw fixed, **the worms still don't get over the step**: climbing isn't discovered with this learner and 5k moves. Likely needs reward for height or progress across the obstacle, more practice near the step, or a body that can press down (the low-friction wheels give no traction to push up).
- Check: with the contact-based wheels, flat-ground learning gives the same numbers (yaw 12.34, pitch 12.34), so the 3D gait results of Rounds 98–103 stand.

## (actual 17:30, 18 Dec) User extended the loop: "take time till tomorrow morning". New end: 08:00 IST, 19 Dec.

## (actual ~17:35) Director (step back + overnight roadmap)
- For the mission: simple laws + test-drive selection (search from solo law: toy 2 sets, MuJoCo 8/8); curriculum + wariness in 3D (12.4 on 8/8); curiosity (9/10 MuJoCo); the inchworm discovered.
- Against: fixed-law rankings don't replicate; 3-chains failed 6×; the decision to join failed 3×; 3D ceiling; no climbing; angles read directly in 3D; all worlds are our own.
- Drop: toy 3-chain tweaks, curiosity rules for joining, block pushing, comparisons of fixed laws at 8 seeds.
- Roadmap: (1) headline ablation: search with partner terms masked vs full search, MuJoCo, fresh seeds 610–617 (pass ≥1.2×, ≥6/8); (2) Gymnasium Swimmer-v5, an external task: our learner vs random-search-tuned sine at equal steps; (3) is 12.4 a physical ceiling? (sine-controller search using both planes); (4) can this body climb at all? (controller search with the step); (5) 3D angles from markers; (6) MaMuJoCo many-segment swimmer for chains; (7) headline under harsher physics. Step-back after 3 and 6.

## (actual ~17:55) Round 108: external task, Gymnasium MuJoCo **Swimmer-v5** (`worm/swimmer.py`): our learner FAILS against a tuned sine
Learner: posture = 2 joint angles in 5 bins (optionally + joint-velocity signs), 9 discrete torque actions held K steps, curious babbling, tabular model, average-reward value iteration. Baseline: sine controller (A, ω, φ) tuned by random search with the same env-step budget (one 1000-step episode per candidate). Score: mean 1000-step return, 3 episodes, seeds 0–3.
| config | learner | tuned sine | random |
|---|---|---|---|
| 20k, K=10, angles | −4.9 | 70.8 | 5.8 |
| 20k, K=3 / 5, angles | 20.9 / 20.9 | 70.8 | 5.8 |
| 20k, K=3 / 5 / 10, + velocity signs | 15.9 / **25.2** / 17.3 | 70.8 | 5.8 |
| 100k, K=5, angles / + velocity signs | 12.1 / 20.2 | 116.4 | 5.8 |
- **Clear negative on a recognised task:** about 3–6× worse than a 3-parameter tuned oscillator, and more data doesn't help, so the state abstraction (coarse posture) is the bottleneck: momentum and phase are hidden.
- **Implication for our worm claims:** our gait baselines were hand-written waves, not waves *tuned at equal budget*. That's a fairness gap; next round tests a tuned-sine baseline on our MuJoCo worm (2D) and the 3D wheeled worm.

## (actual ~18:05) Round 109: Director step 1, headline replication in MuJoCo on fresh seeds 610–617 (5k): PASS
own joints only 2.10 · hand-written 7.51 · **discovered 10.78** (beats own 8/8, beats hand 7/8; 1.44× hand, 5.1× own). Ablation note: the search starts from the full own-joint law, so every added term is a partner term. An own-only search from scratch stalls on the single-joint plateau (1.08 in a gate), so it isn't a fair control. Combined with Round 89: **16 fresh MuJoCo pairs, discovered beats own 16/16 and hand 14/16.**

## Round 110: fair baseline for the 3D wheeled worm: a travelling wave TUNED by random search at equal budget (`worm/tuned_wave.py`)
Tuned wave (25 candidates × 200 moves = 5k): **10.62** (8.0–12.4). Learned (curriculum + wariness): 12.3–12.4. **The learner wins, but by 1.16×, not the 1.4× claimed against my hand-written wave (8.9).** Tuned waves preferred single planes (pitch 5/8, yaw 3/8), consistent with the single-skill ceiling.

## (actual ~18:05) Round 111: centralised tuned-wave baseline for the joined MuJoCo pair (`worm/mj_pair_wave.py`)
One wave over both worms' 6 joints, tuned by random search at the same 5k budget: **8.60** (seeds 600–607) and **8.93** (610–617), against discovered 12.87 / 10.78. Discovered beats the tuned central wave on 7/8 and 6/8 = **13/16** (≈1.35×). The headline survives the strongest fair baseline tried so far.
- Visual page updated with the MuJoCo pair (seed 602: own-only 2.85 vs discovered 18.05, law o0·o1·o2 + p1); rendering checked with headless Chrome.

## (actual ~18:30) Round 112: is the 3D ceiling physical? (`worm/ceiling3d.py`; the 3000-controller run timed out, so 800 random two-plane waves)
Best both-planes wave **8.93** (n=382) · best pitch-only 11.92 (n=165) · **best yaw-only 12.87** (n=175). The learner (12.3–12.4) is at about 96% of the best wave found. **The ceiling is (approximately) physical for this body and controller family, and mixing planes hurts here.** Per the Director's rule (best ≤ 13), the skill-combination direction is closed for this body.

## (actual ~18:40) Round 113: can this body climb at all? Wave search with a 1.2 cm step (400 controllers): NO
Best "distances" (5.4) came from worms turning sideways and sliding along the channel between the two steps (final x 0.04–0.23; no marker beyond a step). **Zero controllers crossed.** So the climbing failures (Rounds 105–107) are a body limit, not a learner limit. One body change allowed (Director): stronger joint servos (kp 1.5 → 5), with a crossing count; running.

## (actual ~18:45) Round 114: stronger servos (kp 5): still **0 of 400** wave controllers cross the 1.2 cm step
Climbing is dropped for this body (Director rule). Hypothesis for later hardware design: the low-friction wheels give no traction to push the body up an edge; climbing needs a body that can grip or press (e.g. a grippy front wheel or a lifting leg), not a better learner.

## (actual ~18:55) Round 115: external chain task, MaMuJoCo **ManySegmentSwimmer 4x2** (`worm/chain_swim.py`): FAIL, chains parked
4 agents × 2 joints, shared reward, decentralised tabular learners (simultaneous moves, K=5), curious babbling, 20k steps, seeds 0–3:
own −10.4 · own + neighbour joint sign −25.0 (beats own 1/4) · **tuned central sine 62.1** · random −9.5.
- Both learners are at or below random. With Round 108 (Swimmer-v5), this gives a consistent scope statement: **our posture-based learner works for quasi-static bodies (each move settles; our crawling worms) and fails on dynamic ones (swimmers, where momentum and phase carry over).** That's a real limitation for the mission and for any outside claim.
- Practical note: MaMuJoCo writes and deletes a temporary XML on creation, so creating it in parallel processes collides; one env per process, staggered.

## (actual ~19:05) Round 116: the learner discovers WHAT TO WATCH on Swimmer-v5 (`worm/swimmer_feat.py`)
Candidate features: two joint angles, two joint-velocity signs, body angular-velocity sign, forward-speed tercile, previous action. Greedy forward selection by 1000-step test drives (counted in the budget), on one 20k curious-babbling dataset, with wariness. Seeds 0–3:
**discovered features 44.0** vs fixed posture 20.9 (better 4/4; 2.1×). Chosen sets differ: {a2, a1, v2}, {w}, {a2, v1}, {pa, vx}. Total env steps 33–42k.
Fair baseline at 40k steps: **tuned sine 96.5**. So choosing what to watch doubles the learner, but it's still about 2× below a tuned oscillator on a dynamic task.
- Interpretation: the right idea (discover the state variables, not just the law) and a real gain, but tabular, coarse features can't match a smooth periodic controller. A phase/oscillator concept would have to be *invented* by the learner, which is an open problem and a good long-term target.

## (actual ~18:50) Director step back #2
For: headline robust to all fair baselines; feature discovery doubled Swimmer; 3D failures are body limits. Against: both outside tasks lost; 3D margin only 1.16× against a tuned wave; all wins are on our own quasi-static worlds; even a weak (20–40-candidate) sine beats us. Drop: climbing, 3D combination, tabular chain/MaMuJoCo (until phase works), fixed-law rankings, toy 3-chains, block pushing.
Roadmap: (1) gate: is the action set the cap? (quantised tuned sine); (2) oracle phase gate (≥70 at 20k); (3) invented phase: PCA ring angle + self-clock as candidates in greedy test-drive selection (pass ≥1.5× 44; win claim ≥ sine on 6/8 fresh seeds 20–27); (4) choose phase by predictability (curiosity, no reward); (5) a stronger sine (200 candidates); (6) phase transfer to MaMuJoCo 4×2; (7) headline under harsher physics (friction ×0.5/×2, 40% failures, noise; seeds 620–627). Credit "invention" only if the PCA phase beats the clock, or predictability alone picks it.

## (actual ~19:00) Rounds 117–118: Director gates 1–2 on Swimmer
- Gate 1 (is the action set the cap?): the tuned sine quantised to −1/0/+1 held 5 steps gives 46.5 / −57.9 / −41.8 / **121.8** (raw sine 19.1 / 72.8 / 56.3 / 134.2). The action set *can* express a good gait (122); fast waves alias with 5-step holds. Not a hard cap.
- Gate 2 (oracle phase handed to the learner): phAA 18.4 · phAA+pa 12.4 · phAV 14.8 · phAV+pa 21.2 · phAV+phAA −0.6. **FAIL (bar 70).** Per the Director: stop the phase line; no invented phase can win with this planner. Likely cause: curious babbling rarely produces rhythmic motion, so the phase → reward link is never seen.

## (actual ~20:00) Round 119: headline under harsher physics (Director step 7), MuJoCo pairs, fresh seeds 620–627, 5k
| condition | own | hand | **discovered** | tuned central wave | disc > own | disc > wave |
|---|---|---|---|---|---|---|
| drag ×0.5 | 4.12 | 8.77 | **13.22** | 7.51 | 7/8 | 6/8 |
| drag ×2 | 3.76 | 9.62 | **12.77** | 7.47 | 7/8 | 7/8 |
| 40% servo failures | 1.61 | 2.23 | 1.61 | **5.09** | 4/8 | 1/8 |
| anisotropy 5× (vs 10×) | 2.16 | 5.79 | **9.85** | 5.19 | 8/8 | 8/8 |
**PASS (3 of 4 conditions)**, with one clear failure mode: at 40% failures every learned law collapses while the open-loop wave survives. Diagnosis: the planner assumes every command succeeds (deterministic next posture); the wave just keeps retrying. Fix running: the worm learns its own command reliability from experience (fraction of commands that moved the joint) and plans with stochastic transitions (`STOCH=1`).

## (actual ~20:10) Rounds 120–121: the 40%-failure collapse
- MuJoCo, STOCH=1 (planner learns its command reliability, p ≈ 0.6): own 1.64 · hand 2.74 · discovered 2.05 (was 1.61). **No real fix.**
- Toy physics, rhythm law (own3 + p1·p2): learn 0.2 / run 0.2 → 3.65; learn 0.4 / run 0.4 → **5.07**; learn 0.2 / run 0.4 → 3.46. **No collapse in the toy physics**, so it's MuJoCo-specific. Hypothesis (untested): MuJoCo gaits exploit timing and momentum during the settle period, and a failed command breaks that timing; the open-loop wave is more forgiving. Open problem; noted as a limitation.

## (actual ~20:30) Rounds 122–124: 3D posture from markers → found a body-realism flaw: the capsule worm ROLLS
- Marker-posture gate on the capsule worm failed (corr 0.08–0.19). Single-joint tests read perfectly (±50° in the right component), so the problem is in sequences.
- Correct roll measure (sideways-axis tilt per segment): **capsule worm tilt ≈ 45° on average, a segment over 45° 51% of the time**. Real passive wheels would prevent this. (A first ZYX "roll" measure was confounded by pitch; corrected.)
- Fix: flat box segments (16 cm wide, 1.6 cm tall; `BODY=flat`): tilt ≈ 6°, over 45° only 3% of the time.
- **Gate on the flat body: PASS.** The posture read from 2 mm-noise markers agrees with the true discrete angles 99.7–100%, and the worm discovered which joints are up-down vs sideways (4/4) from variance alone.
- Implication: all 3D results so far (Rounds 97–114) are for a rolling body. Re-running the key ones on the flat body, with direct and with marker-read posture (self-calibrated: 200 random moves to link commands to bend components).

## (actual ~20:45) Rounds 125–127: 3D re-run on the realistic FLAT (non-rolling) body: earlier 3D conclusions CHANGE
Wheels, 5k, wariness, seeds 700–707:
| schedule / posture | full | planes | planes+ | selected |
|---|---|---|---|---|
| all at once, direct angles | 10.11 | 5.69 | 8.74 | **11.54** |
| curriculum 40/40/20, direct | 4.63 | 3.15 | 4.38 | 5.34 |
| curriculum, marker posture | 3.43 | 1.70 | 2.29 | 3.51 |
| all at once, marker posture | 5.12 | 4.10 | 4.74 | 6.18 (bimodal: 4 worms about 12, 4 about 0.5) |
| all at once, marker posture + learned transitions | 7.23 | 3.39 | 5.07 | **8.16** |
Tuned wave (equal budget) on the flat body: **9.04** (all 8 picked sideways bending).
- **Corrections:** on the realistic body, learning all joints at once works (11.5, **1.28× the tuned wave**), and the planes curriculum *hurts* (5.3). The Round 101–102 "curriculum helps in 3D" was an artifact of the rolling body. Retracted.
- Marker-read posture: calibration is right on 8/8 (joint types and signs). Failures came from the planner assuming that a command moves the *seen* posture one step (false when a joint is pressed against the floor). Learning the actual effect of moves lifts it to 8.16 = 71% of direct reading (Director bar 90%: not met).

## (actual ~20:40) Director step back #3
Keep: the MuJoCo pair headline; flat-body 3D. Drop: Swimmer/phase, 3D curriculum, capsule body, planner fixes for 40% failure (unless step 5 points to one). Seeds change babbling tie-breaks only (evaluation is deterministic), so add random start heading and posture. Plan: (1) replicate flat 3D with random starts, seeds 710–717 (pass ≥6/8 vs tuned wave, ≥1.15×); (2) hold-until-reached retry primitive to close the marker gap (pass ≥90% of direct); (3) build gate for a 3D flat pair; (4) 3D pair headline (seeds 720–727; discovered ≥ own on 6/8, mean ≥ wave); (5) 40%-failure diagnosis: settle ×2, retry primitive; (6) "helping" test: a dead worm carried by its partner; partner law ≥1.3× own on 6/8; (7) 06:30 freeze; MORNING/FINAL by 08:00.

## (actual ~21:10) Round 128: flat-body 3D replication with random start heading + posture (seeds 710–717): PASS
Learner (all at once, wariness, test-drive selection, direct angles): **10.81** [13.5, 12.9, 7.9, 13.1, 11.9, 11.6, 3.9, 11.7].
- The first tuned-wave run gave 3.24, but diagnosis showed a baseline flaw: the best waves move only the yaw joints, so a worm that *starts* with bent pitch joints stays arched forever (random heading alone: 9.2–9.4; random posture: 0.2–6.7). Fixed fairly: the wave first straightens every joint (moves counted). **Tuned wave: 8.12** [11.6, 6.7, 9.5, 7.0, 7.5, 4.3, 7.0, 11.4].
- **Learner beats the wave 6/8, 1.33×** (pass bar ≥6/8, ≥1.15×). The posture-feedback learner also copes with odd starting postures by itself.

## (actual ~21:00) Round 129: closing the marker-posture gap with hold-until-seen (Director step 2): NOT closed
Flat body, random starts, seeds 710–717, marker posture + learned transitions: without hold **4.61** · with hold (wait up to 2 extra settle periods while the seen posture hasn't changed; waits count as moves) **5.79**. Direct-angle reading: 10.81. **54% of direct (bar 90%): limitation recorded.** Still bimodal across worms: some read-and-plan loops get stuck.

## (actual ~21:25) Round 130: 3D headline screen: two flat wheeled worms joined (`worm/mj3d_pair.py`, 10k budget, random starts, seeds 720–723)
own 4.68 · hand (+p0) 3.90 · **discovered 9.86** (beats own 3/4; terms found: o3·p1, o2·p0, o3·p0, p0·p2, i.e. own-joint × partner-joint interactions) · **tuned central wave 13.49** (beats discovered 4/4).
- The partner-law gain over own-only reproduces in 3D (2.1×), but **a centrally tuned wave wins** (bar: discovered ≥ wave): FAIL at 10k. The joint posture space is 5^8 = 390k; next, both at 20k.

## (actual ~21:45) Round 131: 3D pair at 20k (seeds 720–723): central wave dominates
own 2.21 · hand 4.62 · discovered 7.26 (beats own 3/4) · **tuned central wave 21.07**. With 10k: discovered 9.86 vs wave 13.49.
- **FAIL: in 3D, a centrally tuned rhythm clearly beats the discovered decentralised law**, and the gap grows with budget (the wave keeps improving; the tabular learner over 390k joint postures doesn't). The partner terms still help relative to own-only (2–3×). The 2D headline does not transfer to 3D with this learner.

## (actual ~22:00) Round 132: 40%-failure diagnosis (a): settle time ×2 (seeds 620–627, 5k): REFUTED
own 1.34 · hand 2.44 · discovered 1.06 · tuned wave 5.08 (same as at normal settle, 5.09). Slow settling is not the cause of the collapse.

## (actual ~22:30) Round 133: 40%-failure diagnosis (b): cross learning vs execution failure rate (seeds 620–627, 5k)
| learn fail / execute fail | own | hand | discovered |
|---|---|---|---|
| 0.4 / 0.2 | 2.15 | 2.37 | 1.87 |
| 0.2 / 0.4 | 2.06 | 5.55 | **10.64** |
- **The collapse is in LEARNING, not execution**: a law learned at 20% failure executes fine at 40% (10.6, about 2× the tuned wave at 40%, 5.08). Learning from 40%-failure experience is what breaks it (both the fit and the test-drive search are polluted by no-op moves). Next: learn only from moves that visibly took (the worm can see when a joint didn't move).

## (actual ~22:45) Round 134: 40%-failure FIX: learn only from moves that visibly took (CLEAN=1), seeds 620–627, 5k: PASS
own 3.78 · hand 8.24 · **discovered 8.60** [11.7, 9.8, 7.7, 10.0, 11.3, 3.5, 10.4, 4.3] vs tuned wave 5.08: **beats the wave 7/8** (was 1/8), beats own 7/8.
- The worm can see when a joint didn't move, so it discards those practice moves (moves at a joint limit are kept). The headline now passes **4/4 harsh conditions**. Check pending: does CLEAN hurt at the normal 20% failure (seeds 600–607, previous 12.87)?

## (actual ~23:05) Round 135: CLEAN at the normal 20% failure (seeds 600–607, 5k): big IMPROVEMENT
own 4.43 · hand 11.04 · **discovered 16.23** [16.1, 17.6, 17.6, 16.2, 12.2, 15.7, 18.8, 15.7] (was 12.87 without CLEAN); beats own 8/8, hand 8/8; every pair above the tuned wave's mean (8.60). Learning only from moves that visibly took is now the default ingredient.

## (actual ~23:05) Round 136: bridge step 1, gap gate (`worm/mj_bridge.py`, `bridge_gate.py`; 24 random crawling waves each, no sticky ends)
| gap | one worm: crossed / fell / stuck | joined pair: crossed / fell / stuck |
|---|---|---|
| 0.20 m, kp 1.5 | 0 / 7 / 17 | 1 / 7 / 16 |
| 0.30 m, kp 1.5 | 0 / 10 / 14 | 0 / 8 / 16 |
| 0.20 m, kp 5 | 0 / 7 / 17 | 3 / 7 / 14 |
- Plain crawling almost never crosses a gap, and length alone barely helps (the joined pair crosses 0–3/24). As expected, a bridge needs gripping. Next: a physics gate with sticky ends, scripted, no learning. Can a worm stuck at both ends span a 0.3 m gap and carry a second worm crawling over it? If yes, define the learning task.

## (actual ~22:50–23:40) Rounds 137–144: BRIDGE attempt (the user's aim): physics/body engineering; not reached yet
Director #4 (23:40) audit found a real flaw: A's sticky ends also grabbed B (MuJoCo adhesion and the max-friction rule apply to every contact). Fixed with separate sticky foot bodies that touch only platforms. Its predictions: step 1, 0–2/24 cross (actual 0/24 ✔); step 2, 5/8 with A (actual 0/8 ✘).
What was built and learned (`worm/mj_bridge.py`, `bridge_*.py`):
- Gripping body: adhesion feet with a sideways-grip friction switch. **A bridge worm stuck at both ends holds across a 0.3 m gap** (sag about 2 mm, even with B pushing on it).
- Climbing onto A: B stops at A's edge (1.8 cm thick). Tapered lips at the ends let B get on, but its sideways wriggle swings it off A.
- Inchworm gaits (stick, extend, stick, pull): an up-down hump lifts the feet off the ground (wrong); the corrected anchoring order gives 1.7 cm/cycle; a sideways S-bend gives 2.8 cm/cycle; none crosses.
- "Flush" bridge (A lying in a shallow slot, level with the platforms): no climbing needed. With a stiff bridge worm, B's head reaches the far platform (0.41 m) on 8/8 but then falls: open-loop and simple feedback steering all veer B off at an angle (up to 0.5 m sideways). No steering setting crossed (0/8 × 6 settings). B alone always falls (0/8).
- **Honest status:** the physical ingredients now exist (gripping feet that hold a bridge; a crossing worm that gets to the far end). The missing piece is *straight travel / steering* along a narrow beam. That's what a learner sensing its offset and heading relative to A should learn, so far the scripted gate (step 2) is 0/8. (I first wrote that I was switching to the fallback at "02:20"; that was a clock misreading. It was 23:40, and the Director's switch criterion is 02:30, so the bridge continues.) Next: a random search over crawl wave + steering feedback on the flush bridge, to find whether ANY controller crosses.

## (actual ~00:30) Rounds 145–149: BRIDGE PHYSICS WORKS: a 3-worm bridge (2 worms side by side as the deck, a 3rd crosses)
- Random search over crawl + steering found 0/64 crossers. Pre-screening for forward crawlers: still 0/24 on a 1-worm bridge. **Rendered image** of the stuck moment: B's nose caught on A's segment cracks and on a 3 mm step down to the bridge, then B buckled sideways.
- Fixes (body/terrain, not controller): segment cracks 8 mm → 2 mm (CRACK=0.001); slot depth matched so the bridge deck is level with the platforms within 1 mm (D=0.018); a wide deck from 2 bridge worms side by side.
- **Gate (16 forward-crawling controllers × 2 starts, gap 0.3 m):**
| deck | controllers that get B across (≥1 of 2 starts) | from both starts |
|---|---|---|
| no bridge | 0/16 | 0 |
| 1 bridge worm (16 cm) | 1/16 | 0 |
| **2 bridge worms side by side (32 cm)** | **5/16** | **2** |
- Failing runs now reach 0.6–0.8 m (onto the far platform). **Crossing is possible only over other worms' bodies, and works best over two**: a true multi-worm structure. Caveat: the bridge worms are *placed* in the slot (they didn't build it); B's controller is a searched pattern, not yet learned.

## (actual ~00:45) Director #5 (audit + plan)
Audit of Rounds 145–149: fair comparison, but weaker than it sounds. 5/16 vs 1/16 is not significant (p≈0.17; only vs 0/16, p≈0.04); the 2 starts are nearly identical; **the deck worms are effectively planks held end to end by the slot (sticky feet untested), stiffened by code, and they never act.** Director hit rate so far 1/2.
Plan (predictions in brackets): (1) replication, 24 controllers × 4 fresh starts × {2 stuck, 2 limp unstuck, 1, none} [20/10/4/0%]; (2) B LEARNS to cross (posture + offset/heading bins; CLEAN; value iteration; test-drive selection) vs search at equal budget, 8 held-out starts, pass ≥5/8 & 0 without deck [3/8 → fail]; (3) remove the slot end walls: stuck vs unstuck deck [5/8 vs 1/8]; (4) gap sweep [6, 3, 0 of 8]; (5) animation. Freeze 06:30. If (2) fails, keep the bridge story honest; no heavy-box fallback.

## (actual ~00:57) Round 150: bridge replication (Director #5 step 1), 24 controllers × 4 fresh starts (offset ±3 cm, heading ±5°)
| deck | crossed | controllers with ≥1 crossing | Director predicted |
|---|---|---|---|
| **2 worms, gripping + stiff** | **19/96 (20%)** | 10/24 | 20% ✔ |
| 1 worm, gripping + stiff | 1/96 (1%) | 1/24 | 4% ✔ (roughly) |
| none | 0/96 | 0/24 | 0% ✔ |
| **2 worms, limp (not gripping, normal servos)** | **0/96** | 0/24 | 10% ✘ |
- Significant now (19/96 vs 0/96, p < 1e-5). Crossing needs **two** worms side by side, **and they must actively hold** (limp deck worms give 0%), so they are not mere planks. Confound: "limp" removes both grip and stiffness; separate them next. Director #5 hit rate 3/4 this round (cumulative 4/6).

## (actual ~01:18) Round 151: B LEARNS to cross (Director #5 step 2, `worm/bridge_learn.py`, 12k moves, 8 seeds × 8 held-out starts): FAIL
Crossed **0/64** with the deck (no deck 0/64). Typical progress 0.6–0.7 m (it reaches the deck/gap region, about halfway; crossing needs about 1.2 m); seed 906 learned to go backwards. Test-drive selection picked post / post+steer / post+steerXyaw about evenly. Director predicted 3/8: ✘ (hit rate 4/7). Diagnosing how runs end (fall vs stall).

## (actual ~01:45) Rounds 152–153: what makes the deck work, and why the learner failed
- **Grip vs stiffness** (same 24 controllers × 4 starts): 2 worms stiff, no grip **20/96 (21%)** · 2 worms gripping, soft servos **0/96** (vs both 19/96, neither 0/96). **The deck worms must hold their joints stiff; sticky feet don't matter** while the slot holds them (the slot ends confine them, as Director #5's audit warned). So "the bridge worms actively hold" is about body stiffness, not grip.
- **Learner failure diagnosis** (seeds 905–906, saved policies): 905 picked the steering-free law and fell off the side at head x ≈ 0.25 with offset ≈ 0.4 m (drift); 906 learned to go backwards. Cause: steering wasn't selected, because 2 short test drives from near-straight starts can't reveal drift. Fix being tested: babble starts 2.5× wider (offset ±12 cm, heading ±30°), 15 steer bins, fall penalty 1.0, selection by 3 × 900-move drives from crooked starts (crossing counts), budget 20k.

## (actual ~02:15) Round 154: learner v2 (wide babble, 15 steer bins, fall penalty 1.0, crooked test drives, 20k): WORSE: 0/64, mostly timid
Most seeds learned to barely move (progress ≈0.02 m in 900 moves): with a large fall penalty, standing still is safe. Seed 912 again drifts off the side. Next: same but fall penalty back to 0.3.

## (actual ~02:45) Round 155: learner v3 (as v2, fall penalty 0.3): 0/64, same as v2
Nearly identical to v2: most seeds barely move. The posture-only law gets the same test-drive scores in v2 and v3, so the fall penalty is not the cause; the wide babbling distribution seems to degrade the posture law (v1 with narrow babbling moved about 0.6 m). Step-back: Director #6 called.

## (actual ~02:55) Director #6 (step back)
Audit: my claim "the fall penalty isn't the cause" was wrong. The penalty (0.3–1.0) is 400–1,400× the per-move progress (about 0.7 mm), and wide babbling makes falls frequent, so it swamps the posture law. A deeper flaw: value iteration holds the steer bin fixed and the reward is progress only, so the learner cannot represent "re-centre now". Held-out starts were also harder than the replication's. Hit rate 4/7. Plan: (1) learner v4, one shot: narrow babbling, no fall penalty, reward = Δx − 1.0·Δ|offset| (a *disclosed* stay-centred term), 15 steer bins, crooked test drives; also evaluated on the replication starts [prediction about 3/64, fail]; then stop the learner. (2) Fresh-pool replication: new controller seeds, 2 / 1 / 0 deck worms [18% / 2% / 0%]. (3) Animation, page, MORNING/FINAL. Deck worms acting = tomorrow.

## (actual ~03:15) Round 156: learner v4 (narrow babble, no fall penalty, disclosed stay-centred reward, 15 steer bins): 0/64; replication starts 0/32. LEARNER STOPPED
The best seeds (910, 912, 914) move about 0.65 m and stop or slide; test-drive selection mostly picks the steering-free law. Director #6 predicted about 3/64, fail ✔ (hit rate 5/8). Conclusion: our tabular posture learner did not learn to cross the bridge in 4 versions (0/256 total). Diagnosed limits: steering must be planned across steer states (value iteration held them fixed), and falls are rare, heavy events relative to mm-scale progress.

## (actual ~03:30) Round 157: fresh-pool bridge replication (new controller seeds 600–1199, 24 × 4 starts): REPLICATES
2 stiff deck worms **18/96 (19%)** (10/24 controllers) · 1 worm **0/96** · none **0/96**. Director #6 predicted 18% / 2% / 0% ✔ (hit rate 6/9). Combined over both pools: 2 worms 37/192, 1 worm 1/192, none 0/192.

## (actual ~03:35) Round 158 (started): learner v5, the diagnosed fix: joint planning over (steer state, posture)
Write-ups were done by 03:30, leaving 3 h before the freeze, so I'm trying the top next step despite Director #6's "stop the learner" (that advice assumed the time was needed for writing). v5: learned steer transitions P(steer'|steer, move), including falling as an outcome; value iteration jointly over 15 × 625 states; expected fall cost 0.02 per move (about 30× per-move progress, not 400×); narrow babbling; stay-centred term 1.0; crooked test drives. My prediction: 1/8 seeds cross at least once.

## (actual ~04:05) Round 158: learner v5 (joint steer × posture planning): 0/64; replication starts 0/32. LEARNER STOPPED (5 versions, 0/320)
Failure mode unchanged: the learned crawl has a built-in turning bias; runs drift 0.4–0.65 m sideways (seeds 910 and 914 always to +y) and fall at head x ≈ 0.22–0.26. Planning over steer states didn't let the steering terms cancel the bias. My prediction (1/8 seeds cross at least once) ✘. Next idea for a future session: learn the steering *correction* as its own law on yaw targets (what the searched controllers have), rather than per-posture moves.
Now (last experiment before the freeze): **does crossing improve with MORE deck worms?** 3 and 4 stiff worms side by side.

## (actual ~04:30) Round 159: MORE WORMS, MORE CAPABILITY: crossing rate vs number of deck worms (fresh controller pool, 24 × 4 starts)
| deck worms side by side | 0 | 1 | 2 | 3 | 4 |
|---|---|---|---|---|---|
| crossed | 0/96 | 0/96 | 18/96 (19%) | **46/96 (48%)** | 42/96 (44%) |
| controllers with ≥1 crossing | 0/24 | 0/24 | 10/24 | 17/24 | 16/24 |
- Capability rises steeply with helpers (0 → 19% → 48%) and saturates at 3 (a 48 cm deck covers the crawler's side-to-side wobble; the remaining failures are elsewhere). First direct evidence in this project for the user's intuition that more organisms multiply what's possible, with an honest ceiling.

## (actual ~05:18) Round 160: 3-worm deck on the ORIGINAL controller pool: replicates
3 stiff deck worms: **39/96 (41%)**, 18/24 controllers (the same pool gave 19/96 over 2 worms). Combined over both pools: 3 worms 85/192 (44%), 2 worms 37/192 (19%), 1 worm 1/192, none 0/192.
Freeze at 06:30; no new experiments after this. MORNING.md, FINAL.md and the visual page are up to date.

## (actual ~08:00, 19 Dec) Rounds 161–164: Challenge 1 (heavy log) gate (`worm/mj_log.py`, `log_gate.py`; 4 forward-crawl controllers, 150 rounds, log 0.9 m wide)
(First attempts were invalid: the log sat past the platform edge and fell in. Fixed.)
| log mass / friction | 1 worm | 3 worms | 5 worms |
|---|---|---|---|
| 0.1 kg / 0.1 | 23.8 cm | 30.4 cm | |
| 0.2 kg / 0.25 | 6.7 cm | 12.5 cm | 15.9 cm |
| 0.3 kg / 0.3 | 2.5 cm | 6.2 cm | 8.9 cm |
| 0.4 kg / 0.35 | 0.9 cm | | 4.9 cm |
| 0.5 kg / 0.4 | 0.4 cm | | 2.7 cm |
| 1.0 kg / 0.5 | 0.0 | 0.1 cm | |
- More worms push further (about 4–5× for 5 worms vs 1 at heavier logs), but **no sharp threshold**: one wheeled crawler always nudges a little, and all pushing is slow (the crawlers are weak pushers). Wall times 4–7 min per gate (cap respected). Director #7 called to plan the 4 approved goals given this.

## Director #7 (08:10): plan for today (log re-gate → learned log push → corner → spoon drag gate → learned drag → lift gate → learned lift → sweep → carry → videos). Audit: no threshold may come from soft contact; settings not recorded (fixed: LOGW default 0.45, NOSLIP=10, ROUNDS logged).
## Round 165: log re-gate with no-slip contacts (Director prediction: "passes at 0.5 kg": MISS)
- 0.3 kg: 1 worm 2.5 cm, 3 worms 6.3 cm. 0.5 kg: 1 worm 0.3 cm, 3 worms 1.2 cm. Identical to soft contacts, so contact softness wasn't the cause. The worms' pushes add roughly linearly and are weak. **The log is not a clean cooperation task with these bodies** (no level where 1 fails and 3 succeed). Parked; moving to the spoon (Director: most learnable). Hit rate 6/10. Wall 3.6 min.

## Rounds 166–171: goal 2, lift a spoon (`worm/mj_spoon.py`, `lift_gate.py`, `lift_learn.py`, `law_lift.py`)
- **Spoon:** 30 cm handle plus a flat bowl holding 60% of the mass; 40–60 g; varied ±1 cm per try.
- **Placement (disclosed):** worm A's sticky end rests on the handle; worm B faces the other way with its sticky end on the bowl.
- **Body changes (disclosed):**
  - grip strength ADH 2 → 10, because the bowl end slipped at 2;
  - worm_xml gained a facing direction (yaw).
- **Gate (scripted), Director prediction "passes": HIT.**
  - One worm lifts only its own end, 9–10 cm, while the other end stays at about 1 cm (tilt 13–15°).
  - Two worms lift both ends 8–9 cm, tilt about 2°.
  - A heavier spoon (150 g) defeats the bowl worm, and stronger servos (kp 5) were erratic.
- **Learned lift.** Each condition had the same 200 practice tries; success means both ends ≥2 cm with tilt under 10°, checked on 4 fresh layouts per seed.

| Learner | Level lifts |
|---|---|
| Tabular Q, shared reward | 0/32 (learned to do nothing: lifting alone tilts and is punished) |
| Tabular Q, optimistic | 0/32 |
| Random search over action sequences | 9/32 |
| Discovered laws (ridge, grip×angle features) plus joint planning | 10/32 |
| Discovered laws plus 50 test drives of the top-10 plans | **15/32 (4/8 seeds ≥3/4)** |
| Any learner, worm A alone | 0/32 |

- **Replication on laptop 2, fresh seeds 100–107 (laws without test drives):** laws 3/32, random 4/32, A alone 0/32. This confirms plain laws ≈ random; the pair fails mostly on the handle end. The test-drive version is being replicated there next.
- Predictions: Director "learned lift 7/8": MISS. Mine "Q learner 2/8 seeds": MISS, it was 0. Mine "laws ≥6/8 seeds": MISS. Hit rate 7/13. Wall times 2–7 min.

## Rounds 172–173: replication and the fair baseline (laptop 2's critique)
- **Laptop 2, seeds 100–107, laws + 50 test drives:** 22/32 level lifts (5/8 seeds), against random action sequences 4/32 and plain laws 3/32. The gain replicates.
- **Laptop 2's critique:** random search optimises 6-step action sequences, while the laws pick target postures. The format may be doing the work.
- **New baseline, random search over the same target-posture format, 200 tries, seeds 0–7: 23/32 (6/8 seeds).** That beats laws + TD (15/32). **The critique holds: on this task, the discovered laws add nothing beyond the posture format.** The level lift is easy to stumble on once you search over postures. Sent to laptop 2 to check on seeds 100–107.
- What this means: one fixed plan works on every layout here, so a learner has nothing to generalise. For learning to matter, layouts must vary enough that one plan fails. Examples: the spoon at different angles or positions, so each worm must reach and grip differently; a longer sequence such as gripping, lifting and then moving it. Next step for the lift.
- **Laptop 2, seeds 100–107, posture random search: 26/32 (7/8 seeds) vs laws + TD 22/32.** Confirmed on both seed sets: the gain comes from the posture format, not the laws. Its hypothesis: real evaluations beat a poor ridge model. Test: TD=100/150, sent as job 5.

## Director #8 (about 10:00): a lift where one fixed plan can't work
- **Audit:** budget fair. Caveats: laws judged on an execution path they never saw; randpost keeps the best single noisy try; arms not on identical layouts (fixed in the new scripts with a separate evaluation rng).
- **Plan:** varied-side lift gate → closed-loop laws on a held-out combination → 2b drag → video → carry.

## Round 174: laptop 2 job 5, test-drive sweep (seeds 100–107)
- TD50 22/32, TD100 20/32, TD150 19/32, all below posture random search (26/32).
- Laptop 2's reading: more test drives only repeat the same ≤10 law-chosen plans, while the babble shrinks.

## Round 175: varied-side gate (`side_lift.py`; spoon ±7 cm sideways, ±20° turn; worms reach with yaw joints before gripping)
- Scripted side-aware plan, two worms: 7/8 (prediction 7/8: HIT).
- A alone: 0/8.
- Best fixed plan (random posture search, 400 tries): 2, 6, 8, 5 of 16 (mean 33%). Bar was ≤6/16 per seed: 2/4 seeds over. Partial.
- Widening to ±10 cm breaks even the scripted plan (3/8), because the worms can't reach that far; kept ±7 cm.
- Wall about 2 min each.

## Round 176 (running): held-out combination (A's end right, B's end left), never seen in training (`side_learn.py`)
- Arms: laws (per-worm additive law of the shared score × own sense), fixed, per-cell search, A alone, scripted reference.
- Director prediction: laws ≥3/4 in 4/8 seeds (miss of the bar).
- My prediction: laws beat cell and fixed, but under 50% of lifts.
- Laptop 2 replicates on seeds 100–107.
- **Round 176 result: held-out combination (A right, B left).**

| Arm | Seeds 0–7 (this Mac) | Seeds 100–107 (laptop 2) |
|---|---|---|
| laws | 1/32 | 0/32 |
| fixed | 9/32 | 14/32 |
| cell | 9/32 | 14/32 |
| A_alone | 0/32 | 0/32 |
| scripted | 19/32 | 17/32 |

  - **The learner fails to transfer.** Both predictions missed (Director 4/8 seeds, mine "beats baselines"). Hit rate 7/15.
  - **Laptop 2's flaw list (accepted):**
    1. cell = fixed, because the held-out cell never appears and the arm falls back to the best plan overall;
    2. 373 weights from 200 tries, with the held-out blocks the sparsest;
    3. an additive per-worm score can't represent the min;
    4. scripted gets extra probes and exact offsets, so it is a feasibility check, not a bound;
    5. A_alone picks no-grip.
  - **Also:** the held-out cell isn't harder for a fixed plan (7/16 there vs about 5/16 on random layouts).
  - **V2** fixes flaws 1–2 and is running on both Macs.
- **Round 177, V2 on laptop 2 (seeds 100–107):** laws 1/32; per-worm cell backoff 0/32 (fixed 14/32).
  - Laptop 2's reading: half-plans from different cells don't combine. The lift needs coordination, so the per-worm split itself (flaw 3) is the common factor.
  - My caveat: the scripted plan IS a per-worm split (each picks its own j1 independently) and gets 7/8. So splitting can work; the learned halves are probably noisy best-of-few picks (winner's curse) more than inherently incompatible.
  - **Lift closed for today.**
    - What holds: a valid two-worm cooperation task (gate), shown in video.
    - What failed: no learner beat search, and nothing learned transferred to the held-out combination.
    - Next time: pair-level laws with coordinate ascent; laptop 2's split-isolation test.
- **Moving to goal 2b, drag a spoon.**
- **Clock correction:** Director #8's "about 10:00" was my wrong estimate. Real time at Round 178 is 08:15.
- **Round 177 on this Mac (seeds 0–7), V2:** laws 2/32, per-worm cell 4/32 (fixed 9/32). Agrees with laptop 2.

## Round 178: goal 2b drag gate (`drag_gate.py`; spoon across the path; worms face away with sticky first segment on the handle; 4 straight crawl waves; 150 rounds)
| Spoon | 1 worm | 2 worms |
|---|---|---|
| 50 g, friction 0.3 | 15.4 cm | 17.8 cm |
| 150 g, friction 0.6 | 1.0 cm | 1.9 cm |
| 300 g, friction 0.8 | -0.1 cm | 0.1 cm |
- **No threshold, the same as the heavy log** (Director prediction "passes at 0.2 kg": MISS; hit rate 7/16).
- **Lesson across today's gates:** with wheeled-traction bodies, FORCE tasks (push, drag) add roughly linearly and never give a clean "one fails, two succeed". SHAPE tasks that need two contact points at once (the spoon lift) do.
- Next: goal 3, carry a long rod on two backs. It is a shape task: one worm can't balance a rod much longer than itself.

## Round 179: goal 3 carry gate (`carry_gate.py`; 1 m beam crosswise on backs; 8 crawl waves; 200 rounds)
- A round rod rolls off the wriggling backs and away (a physical, not a code, result); switched to a square beam.
- Beam 50 g / 100 g: **1 worm carries it 8/8 (moved 31–78 cm); 2 worms 8/8.** The flat 16 cm-wide body is a stable platform. Not a cooperation task.
- **Common cause of log / drag / carry, found:** propulsion is an applied "wheel" force proportional to slip velocity (drag × ratio), **not capped by friction × normal load**. So one worm can push any load, just slower, and load doesn't reduce its traction. Real crawlers are Coulomb-limited (push ≤ μ·N). Proposed fix: cap each segment's propulsive force at μ·(its contact normal force). Then a heavy log can't move until enough worms push (a real threshold). Director #9 asked to audit the fix.

## Director #9 (08:40): fix the propulsion model. Audit: viscous force with no ceiling; grip from ANY contact (objects, other worms); a lifted segment borrows grip from its parent; grip anchored to the world.
## Rounds 180–181: traction-capped physics (`mj_bridge._wheels_cap`, CAP=1; ground-only grip; friction ellipse MUT 0.3 / MUL 1.0)
- Free crawl: ground-only grip halves crawl speed (0.32 → 0.16 m per 150 moves); the cap itself barely binds. Part of the old crawl came from lifted segments borrowing grip.
- Log gate under CAP (4 controllers, 250 rounds; log friction × weight = 1.0 / 1.8 / 2.7 × one worm's max push):
  - 1 worm moved it 3.0 / 0.8 / 0.5 cm;
  - 3 worms moved it 6.3 / 2.9 / 1.2 cm.
- **Still no threshold** (Director prediction "passes at 1.8×": MISS; hit rate 7/17). One worm creeps an over-heavy log by jiggling it (stick-slip), and 3 worms ≈ 2–3× one worm.
- **Force tasks closed for today.**
- **Back to the lift with a law-based learner:** each worm learns a REACH LAW (how each yaw move shifts its foot relative to its spoon end; additive, ridge) plus the best lift-part move from aligned practice tries. Per-worm laws should compose on the held-out combination.

## Rounds 182–184: reach-law learner on the held-out lift (`side_learn.py`, CONDS=reach)
- **reach** (each worm's additive yaw → offset law from 200 babble tries, plus the lift part from the best aligned try): **5/32** on seeds 0–7 and 5/32 on laptop 2's seeds 100–107. Better than laws (1–2), below fixed (9, 14).
- **Diagnostic LIFTFIX=1** (reach law plus the scripted lift part (0, ·, −2, ·, 0, 1)): **21/32 on seeds 0–7, 5/8 seeds ≥3/4.** That beats scripted (19/32, which probes 5 times per evaluation) and fixed (9/32). **The learned reach law works and transfers to the unseen combination; the failure was in picking the lift part.**
- Laptop 2's independent diagnosis agrees:
  - the lift part is a winner's-curse pick from 13–21 aligned tries, and 3 of 8 seeds don't even grip with both worms;
  - also, the law under-predicts large corrections (needs an o0 × yaw term).
- Running: LTD=50 (lift-part test drives) on both Macs; LIFTFIX on laptop 2.

## Rounds 185–188: making the lift part learned
- Laptop 2, seeds 100–107: LIFTFIX 25/32 (reach law transfers; scripted 17, fixed 14); LTD50 2/32.
- **Laptop 2 diagnosis, the zero-score trap:** doing nothing scores exactly 0, while real attempts that tilt score slightly negative. So best-of selection picks no-ops, and the aligned filter throws away most data.
- Here: LTD50 2/32; staged reach2 (60 reach babble, 100 aimed random lift parts, 40 test drives) 10/32; SEL=sum 8/32. Random lift search is too sparse: a working joint lift part is about 1 in 100.
- **reach3, all learned, per worm:** a reach law (yaw → own offset) plus a LIFT law (own j0, j2, grips → own end's lift; ridge), both from the same 200 babble tries.

| Held-out combination, seeds 0–7 | Level lifts |
|---|---|
| reach3 (learned) | **21/32, 5/8 seeds ≥3/4, handle 8.4 / bowl 8.7 cm** |
| scripted (probes 5× per evaluation) | 19/32 |
| fixed | 9/32 |
| A alone | 0/32 |

  - Every seed discovered the key move: rear with j2 = −2 and grip foot 2.
- **Disclosure:** the lift law's target is each worm's OWN end height (seen locally), not the shared score. Both ends are part of the group outcome, but this is a per-worm credit signal, a deviation from "shared reward only". The reach law uses continuous own-offset sensing.
- Replication on laptop 2 sent (job 10).
- **Laptop 2, reach3 on seeds 100–107: 25/32 (6/8 seeds), handle 10.0 / bowl 9.2** (scripted 17, fixed 14). All 16 learned lift parts found j2 = −2 plus grip on foot 2. No leak found.
  - Its ruling on rules: the own-end lift target IS a local, designer-given credit split (A owns the handle, B the bowl), which breaks "shared reward only" as written.
- **Round 189, reach4, the shared-reward version:** joint laws of (handle, bowl, tilt) from both worms' lift features; lift parts chosen jointly by coordinate ascent on predicted min − 0.3|tilt|. Seeds 0–7: **11/32 (3/8 seeds)**. Above fixed (9), far below reach3 (21).
  - **So the per-worm credit split does much of the work.** Under strictly shared reward, the learned reach law plus joint lift laws give a modest gain only.
  - Laptop 2 replicating.
- Video (viz/side_learned.mp4 vs side_fixed.mp4, held-out layout seed 0): learned reach3 lifts handle 10.9 / bowl 9.1 cm level; the fixed plan misses (pink rears without the spoon). Added to the visual page.
- **Laptop 2, reach4 (coordinate ascent), seeds 100–107: 9/32.** Its diagnostic:
  - the joint SHARED-reward model is fine; coordinate ascent stalls on the flat plateau of min() (each worm raises its end only to the other's level);
  - an exhaustive joint argmax over all 100 × 100 part pairs, with the same laws and objective, gives **25/32**, equal to reach3;
  - it revised its earlier ruling: the credit split was not doing the work.
- **Round 190, JOINT=exh on seeds 0–7: 19/32 (3/8 seeds), handle 5.6 / bowl 7.8** (reach3 21, scripted 19, fixed 9, A alone 0).
- **Conclusion:** under STRICTLY SHARED reward, per-worm reach laws plus joint lift laws with an exhaustive joint choice give 19/32 and 25/32 on the unseen combination, against 9 and 14 for the best fixed plan. The earlier reach4 failure was the planner, not the reward.

## Director #10 (09:05): step-back
- **Shown today:** force tasks add linearly; shape tasks give real cooperation gates; law learner transfers under shared reward.
- **Audit:**
  - the reach TARGET (offset 0) was designed, not learned;
  - latent bug: V shadowed in run() would crash the cell arm (no reported number affected), now fixed.
- **Plan:** learned setpoint → crawl-to-spoon gate → crawl + reach + lift learner on a held-out distance × side → video.
- Rounds 182–190 had no logged predictions, a protocol slip; resumed now.

## Round 191: learned foot setpoint (SETPT=1, reach4 JOINT=exh)
- Each worm's target post-yaw offset comes from a shared-score law over 1.5 cm offset bins (bins with fewer than 3 tries excluded).
- **17/32 (2/8 seeds ≥3/4)** on seeds 0–7. Predictions: mine 17 (HIT), Director 15 (MISS). Hit rate 8/19.
- Learned setpoints scatter widely (−8 to +8 cm), yet results stay close to the hand-set 0 target (19/32). The grip tolerates offset (foot 10 cm, body 16 cm wide).
- Now the whole policy (reach model, foot target, lift parts) is learned from shared reward, apart from the yaw → grip → rear order and the posture format.

## Rounds 192–196: crawl to the spoon first (`side_crawl.py`): PARKED (time box exceeded, about 40 min)
- Speed check: 100 rounds × 2 worms takes 3.6 s; 15 cm gaps would exceed the 10-min cap, so gaps were shrunk to 5–12 cm and E to 100 (Director fallback).
- Bug: the crawl skill was run without its searched steering, so worm A veered 31 cm sideways. Fixed (mirrored for B).
- **Physical blocker:**
  - with the 8 mm spoon in front, worms crawl straight without it (12–13 cm per 60 rounds) but jam against it and shove it; box bodies can't climb even a small step;
  - a thin realistic spoon (2.4 mm) plus sloped lips lets both reach their grip points, but the grip then catches unreliably (lift gate 3–4/8 instead of 7/8; ADH 25 → 0/8);
  - with a 4 mm spoon and lips the lift gate is 5/8, but crawl-and-lift scripted reference is 0/8.
- Predictions: Director "scripted 5/8": MISS (0). Hit rate 8/20.
- **Lesson:** approaching and mounting an object is a body / contact-design problem (a step-over skill, softer or rounded ends), not a learning one. Recorded for next session.

## Round 197: laptop 2 job 12, learned setpoint on seeds 100–107
- SETPT=1: 17/32. Control SETPT=0 at the same commit: 23/32. **The learned setpoints are noise** (−8 to +8 cm, 6/16 in the outer bins).
  - The score law is fitted on babble whose random lift parts mostly don't lift, so the offset effect is buried. Winner's curse over bins; the yaw saturates toward far targets.
  - Fix for later: learn the setpoint AFTER the lift part, from aimed tries, with a smooth fit.
- **Laptop 2 caught a physics change:** making spoon thickness adjustable (SPT) also moved the spoon's start height from H+0.012 to H+0.004, which shifted reach4-exh from 25 to 23/32 on its seeds. **Reverted the start height** (SPT default thickness was unchanged). Rounds 191 and 197 ran with the moved start height.

## Rounds 198–200: three-worm tray (`tray_gate.py`, `tray_learn.py`)
- **Gate (scripted, tray radius 18 cm, feet 15 cm from the centre, 80 g): HIT on cooperation.**
  - 1 worm can't lift its edge at all.
  - 2 worms lift their edges 7 cm but tip the tray 16° (third edge at 0.8 cm).
  - 3 worms lift all edges 8.2–8.3 cm, tilt 0.3°.
  - Other geometries: radius 12 cm, feet 10 cm also clean (2 tip 25–27°; 3 level within 1°); a 22 cm tray gives no lift at all.
- A held-out sideways shift is the wrong test for a disc: the foot lands on it anyway. What matters is radial position, which needs crawling (parked). Scripted fails on big shifts.
- **Scaling test** (shifts ±1 cm, 200 tries each, shared reward, exhaustive 3-way joint choice over 10⁶ part triples):

| Arm | Level lifts | Seeds ≥3/4 |
|---|---|---|
| laws | 12/32 | 4/8 |
| random posture search | 9/32 | 2/8 |
| two worms (laws) | 0/32 | 0/8 |

  - Predictions: mine "laws ≥6/8 seeds": MISS; mine "search ≤2/8": HIT. Hit rate 9/22.
  - Laws ahead, but modestly; random search did better than the 1-in-1000 estimate implied.
  - Wall 8 min (near the cap).
- Tray video (viz/tray_two.mp4, tray_three.mp4): filming with shorter steps first made one grip slip (3 worms ended at 12.6° tilt); filmed with identical step timing it is level (8.4/7.6/8.1 cm, 1.9°). The lift is timing-sensitive; disclosed on the page.

## Rounds 201–202: tray, laptop 2 diagnosis and fix
- **Laptop 2, seeds 100–107 (OBJ = tilt):** laws 6/32, fixed 5/32, two 0/32.
- **Its diagnosis:**
  - the tilt law is additive in each worm's features, but real tilt depends on DIFFERENCES between rim heights. From babble it learns "rearing adds tilt" (it predicts 14–21° for the right plan, where the real value is 1–3°), so the planner avoids full rearing;
  - coverage: 0/200 babble tries had all three worms rearing with a foot-2 grip. The laws must extrapolate; rim laws can, tilt can't;
  - same laws with objective = min rims − 0.3·spread(rims): 24/32.
  - Also: the two-arm feature row bug (fixed), and fixed is a weak baseline, hence a new fixed2 arm (150 random tries + 50 test drives of the top 10 by mean).
- **Round 202, seeds 0–7, OBJ = spread** (shared reward; the planner judges levelness from predicted rim spread instead of a tilt law, disclosed):

| Arm | Level lifts | Seeds ≥3/4 | Lowest rim |
|---|---|---|---|
| laws | **25/32** | 5/8 | 6.3 cm |
| fixed2 (stronger search) | 4/32 | 1/8 | 0.3 cm |
| fixed (Round 200) | 9/32 | | |
| two worms | 0/32 | | |

- **This is the scaling result:**
  - with 2 worms, random posture search matched the laws (about 1/100 random pairs works);
  - with 3 worms, the working joint plan is never seen in 200 random tries, and search fails;
  - per-worm additive laws extrapolate to the unseen combination and succeed.
- No prediction was logged before this run (slip). Wall 4.8 min.
- **Laptop 2, seeds 100–107 (OBJ = spread): laws 24/32 (6/8 seeds), fixed2 5/32, two 0/32.**
  - Both seed sets: laws 49/64 vs search 9/64 vs two worms 0/64.
  - Predictions (mine): laws ≥20: HIT; fixed2 ≤8: HIT.
  - Flaw it found: fixed2 still ranked by the zero-floored score. Fixed, now ranked by the spread objective.

## Round 203: COMPOSITION test, designed by laptop 2 (`tray_learn.py` CONDS=comp)
- Practice ONLY in 2-worm sessions: pairs (0,1), (1,2), (0,2) in rotation, third worm idle, 200 tries total.
- Per-worm reach laws come from the sessions where that worm was active; rim laws are pooled.
- Test: all three worms together (never practised), exhaustive joint choice, no retraining, no test drives.

| Seeds 0–7 | Level lifts | Seeds ≥3/4 |
|---|---|---|
| comp (trained in pairs, tested as trio) | **23/32** | 5/8 |
| laws trained as a trio (Round 202) | 25/32 | |
| fixed2, fairly ranked | 6/32 | 1/8 |

- Predictions (mine): comp ≥17: HIT; fixed2 ≤8: HIT. Hit rate 13/26.
- **Laws learned in pairs compose into a working trio they never practised in (92% of trio-trained).** Replication sent to laptop 2.
- **Laptop 2 job 15, seeds 100–107: comp 13/32 (3/8 seeds), fixed2 7/32.**
  - Pooled over both sets: comp 36/64 (73% of trio-trained 49/64; about 3× search 13/64).
  - My prediction comp ≥17: MISS on this set. Hit rate 13/27 (fixed2 ≤8: HIT, 14/28).
- **Its ablation, which corrects my claim:**
  - scramble (rim readings permuted per try, breaking worm-to-rim ownership) = 13/32, the same as comp; swap01 11/32; no aiming 9/32;
  - because the tray and worms are symmetric, one generic "rearing lifts a rim" law reproduces the plan. So this shows a GENERIC law learned in pairs extrapolates to a trio, NOT that per-worm laws compose;
  - distribution shift: pair sessions leave the third rim down, so the laws learn a big spread and pick partial rears (j2 = −1) on 6/8 seeds.
- **Next (laptop 2's design):** break the symmetry. Worm 1's rearing joint is mounted inverted (actuator gear −1), so it must bend +2 to lift. Then scramble should collapse while true per-worm composition holds.

## Round 204: asymmetric tray (INV=1: worm 1's rearing joint inverted)
- Gate: all bend −2 gives rims 7.3 / 0.8 / 7.4 at 16.8° (fails); worm 1 bends +2 gives 8.6 / 7.8 / 8.4 at 1.9° (level). Each worm now needs its OWN law.
- Running laws, comp, scramble (rim ownership destroyed), fixed2 on seeds 0–7; laptop 2 on 100–107.
- **Predictions (mine): laws ≥20, comp ≥14, scramble ≤6, fixed2 ≤8.**
- **Round 204 results (asymmetric tray, INV=1).**

| Arm | Seeds 0–7 (this Mac) | Seeds 100–107 (laptop 2) | Pooled |
|---|---|---|---|
| laws (trio-trained) | 24/32 (6/8 seeds) | 22/32 | **46/64** |
| comp (pair-trained, trio test) | 27/32 (7/8 seeds) | 18/32 | **45/64** |
| scramble | 26/32 | 20/32 | 46/64 |
| fixed2 (search) | 15/32 | 9/32 | 24/64 |

  - Predictions (mine): laws ≥20 HIT (2/2 sets); comp ≥14 HIT (2/2); scramble ≤6 MISS; fixed2 ≤8 MISS (15 here, 9 there). Hit rate 15/31.
  - **Laptop 2: scramble was the wrong control (its own design error).** Worm identity lives in the INPUT feature blocks; permuting rim readings only blurs rim attribution, and the spread objective is symmetric. The correct identity controls are swap (two worms exchange laws) and pooled (one shared law).
  - **Committed identity controls on this Mac: swap01 → laws 0/32, comp 0/32.** Laptop 2's scratchpad: swap 0/32 and 0/32; pooled 8/32 (trio) and 2/32 (pairs). Pooled is running here.
  - Chosen j2 per worm: [−2, +2, −2] on 8/8 seeds for trio-trained laws. **Each worm learned its own law, including worm 1's inverted rearing, and laws learned in pairs compose into a trio lift; swapping two worms' laws destroys it.**
  - Caveats: the pair-to-trio shift (comp picks partial rears on some seeds); search is stronger with INV on this seed set (15/32), so the law-vs-search gap is about 2×, not 5×.
  - **Committed pooled control (one shared law, same part for every worm), seeds 0–7: laws 1/32, comp 0/32.** Both identity controls collapse here (swap 0/0, pool 1/0) while the per-worm laws get 24 and 27. Composition with per-worm laws is confirmed on both Macs.

## Director #11 (10:50): step-back
- **Audit:** the comp path trains only on pairs (reach law included); no evaluation leak. Caveats: idle-worm Z rows cause the pair-to-trio shift; OBJ/INV were chosen with seeds 0–7 in view; scripted is reference-only.
- **Next increment:** N=4 heterogeneous worms trained only in pairs, tested as a group; coordinate ascent with restarts (exhaustive is 100⁴); controls swap / pool / N−1.
- **Scoring the pooled-control predictions** (none were logged before that run, a slip). Hit rate stays 15/31.

## Round 205: N=4 heterogeneous tray (Director #11 step 1)
- Bodies (`tray_gate_n.py`): worms 1 and 3 have their rearing joint inverted; worm 2 at gear 0.7. Tray 18 cm, worms at 90°.
- Scripted gate, 80 / 110 / 140 g: 4 lifting gives tilt 3.6–3.8° (level); 3 lifting gives tilt 15.4–16.9° (fails). **PASS. Prediction (passes at 100–120 g): HIT.** Hit rate 16/32.
- `tray_learn_n.py`: N-worm learner. Arms: comp (all 6 pairs in rotation), laws, fixed2, swap, pool, nm1. Coordinate-ascent planner with 20 restarts (PLAN=exh only for N=3).
- **Predictions (Director): comp 16, laws 20, fixed2 3, swap 0, pool 1** (nm1 ≤2, mine).
- **Round 205 results, N=4, seeds 0–7 (this Mac, 13 min wall, over the 10-min cap):**

| Arm | Level lifts | Seeds ≥3/4 |
|---|---|---|
| laws (all 4 practise together) | **19/32** | 3/8 |
| comp (practise only in pairs) | **5/32** | 1/8 |
| fixed2 (search) | 1/32 | 0/8 |
| swap | 0/32 | |
| pool | 0/32 | |
| nm1 (3 worms act) | 0/32 | |

  - Predictions: laws 20 (19, HIT within 2); comp 16 MISS; fixed2 3 HIT; swap 0 HIT; pool 1 HIT; nm1 ≤2 HIT. Hit rate 21/38.
  - **Reading:** per-worm laws learned by the whole group beat search 19 to 1, and every control fails. But **composition from pairs does NOT yet scale to 4** (5/32). Diagnosing next.
- **Laptop 2 job 17:**
  - Planner gate PASSES: at N=3, coord vs exhaustive gives comp 14 vs 16 and laws 24 vs 24, identical plans on 7/8 and 8/8 seeds.
  - N=4 on seeds 100–107: comp 8, laws 17, fixed2 7, swap 0, pool 1, nm1 0.
- **Its diagnosis, which matches mine (DBG):** optimiser's curse. Over 100⁴ joint plans the planner finds combinations whose additive-model errors predict a perfectly even lift (rims equal within 0.1 cm); in reality they get 0.
  - The right-way full-rear plan, under the same laws and aiming, gets comp 29/32 and laws 32/32, but the model under-rates it.
- **Fairness note (laptop 2):** swap and pool fail by construction once worms 1 and 3 are inverted. They show the task needs identity; the evidence that the laws learned it is comp/laws vs fixed2. pool still uses per-worm reach laws, and nm1 doesn't replan (harmless).
- **Fix (TD=1):** 180 babble tries + 20 real test drives of the planner's top 5 distinct plans (4 each, training layouts); keep the best mean. **Predictions: comp ≥14, laws ≥22.**
- **Round 206, TD=1, N=4, seeds 0–7:**
  - **laws 28/32 (6/8 seeds)**, up from 19; vs fixed2 1/32 under the same budget.
  - comp 12/32 (2/8 seeds), up from 5.
  - Predictions: laws ≥22 HIT; comp ≥14 MISS. Hit rate 22/40.
  - Wall 8 min.
  - Group-trained per-worm laws with a short reality check now lift with four heterogeneous worms. Composition from pairs is improved but still weak at N=4. Waiting for laptop 2's top-5 coverage check.
- **Video:** `render_tray4.py` films seed 0's learned plan (TD=1 laws, reproduces 28/32) on its first evaluation layout: level, rims 7.1–9.6 cm, 5.4°. Swapped laws (worms 0 and 1): rims 1.3–8.8, 16.3°. Both are on the page.
- **Laptop 2 job 18, TD=1, N=4, seeds 100–107: laws 27/32 (7/8 seeds), comp 5/32.**
  - Both sets: laws 55/64 vs fixed2 8/64 (earlier runs); comp 17/64.
  - Predictions: laws HIT, comp MISS. Hit rate 23/42.
  - **Top-5 diagnostic:** for comp, the right-way plan is in the top 5 on 0/8 seeds (any right-sign + grip plan on 2/8), so the drives choose among failures. For laws, a right-sign + grip plan is in the top 5 on 7/8 and kept on 6/8.
  - Adding a per-worm greedy candidate: comp 9/32.
  - **Root cause:** the pair-to-quad shift. In pair sessions only 2 of 4 rims rise, so the pooled cross-worm rim terms learn that a full rear makes a big spread, and comp picks partial rears even with the signs right.
  - **Report:** with all four practising, N=4 works (27–28/32). Pair-only composition does NOT hold at N=4 yet.
- **Next (laptop 2 hypothesis, LOCAL=1):** each rim is modelled only from its own worm's features, fitted on the sessions where that worm acted (no cross-worm terms). This is a model-structure choice, not a reward split: rims are shared observations and the objective is still min − 0.3·spread. Disclosed. **Prediction: comp ≥12/32.**
- **Round 207, LOCAL=1, N=4, seeds 0–7.**
  - The first run collapsed to 0/32 and 1/32: a PLANNER bug. With separable own-rim models, raising any single rim only widens the spread, so coordinate ascent never leaves "all down" (the flat-min plateau trap again).
  - Fix: restart 0 now starts from the per-worm greedy plan (each worm maximises its block's mean rim). This also changes restart 0 for the non-local arms, which used to start from part 0.
  - **Result: laws (LOCAL) 23/32 (6/8 seeds); comp (LOCAL) 4/32.** Prediction comp ≥12: MISS. Hit rate 23/43.
  - **Reading:** removing cross-worm terms does NOT rescue pair-only composition at N=4. The shift is in the PHYSICS, not just the model: a full rear in a 2-of-4 session doesn't raise the worm's own rim the way it does in a full team (it depends on the partners).
  - **Honest conclusion:** per-worm laws learned by the group scale to 4 heterogeneous worms; pair-only practice composes to 3 but not to 4.
- Next: laptop 2 tests a curriculum (pairs + triples → quad, CURR=23); this Mac runs the N=6 gate.

## Round 208: N=6 heterogeneous tray (worms 1, 3, 5 inverted; worm 2 weaker), worms at 60°
- Gate, 120 / 180 / 240 g: 6 lifting gives tilt 4.5–6.9° (level); 5 lifting gives 18.2–20.1° (fails). **PASS.**
- Screen: 4 seeds, laws (all six practise) TD=1 vs fixed2. 100⁶ joint plans.
- **Prediction: laws ≥8/16, fixed2 ≤2/16.**
- **N=6 screen (seeds 0–3), 7 min: laws 10/16 (2/4 seeds), lowest rim 5.7 cm; fixed2 0/16.** Predictions laws ≥8 HIT, fixed2 ≤2 HIT. Hit rate 25/45. Confirming on seeds 4–7.
- **Laptop 2 job 19: CURRICULUM (practise in pairs + triples, never all four), N=4, TD=1:**
  - **comp 25/32 (seeds 100–107) and 18/32 (seeds 0–7), pooled 43/64.**
  - Pairs-only control at the same commit: 6/32. Prediction ≥12: HIT ×2. Hit rate 27/47.
  - Diagnostic: dropping the triple tries gives 7/32; 180 pair tries still give 6/32, so it is NOT the try count.
  - Triple sessions give about 5% near-full-team states (≥3 of 4 rims up); all four rims up = 0 in every variant ("never the full group" holds in the data).
  - The model's predicted objective for the right-way plan rises from about 0 to about 1.8; kept plans have a full right-way rear in 19/32 worm slots vs 9/32.
  - **Claim scope:** laws learned in subgroups of at most 3 compose to 4 (triples = N−1, a short step); pairs alone don't.
  - **Caveat:** the greedy restart-0 change affects every coord arm, so laws and fixed2 at N=4 will be rerun at the same commit before tabulating.
- **N=6 seeds 4–7: laws 10/16, fixed2 3/16. N=6 total: laws 20/32 vs fixed2 3/32** (all six practise together, TD=1). Six heterogeneous worms, 100⁶ joint plans, 200 tries.
- Video: `render_tray4.py` OUT=tray6 films seed 4's N=6 learned plan on its first evaluation layout: level, rims 8.1–12.2 cm, 7.8°. Swapped laws: 18.0°. Both are on the page.

## Round 209: N=6 curriculum (can subgroups smaller than N−1 suffice?)
- CURR=2,3,4 (all groups of 2–4 of the 6, never 5 or 6) vs CURR=2,3,4,5 (up to N−1), comp arm, TD=1, seeds 0–3 screen.
- **Predictions: up-to-4: ≤5/16; up-to-5: ≥8/16** (my guess, from N=4 where N−1 was needed).
- **N=6, CURR=2,3,4 (never 5 or 6), seeds 0–3: comp 8/16 (2/4 seeds)**, vs all-six practice 10/16 and fixed2 0/16 (same seeds). Prediction ≤5: MISS. Hit rate 27/48.
  - Subgroups of N−2 suffice at N=6. Next: CURR=2,3 at N=6 to find where it breaks. Prediction: ≤4/16.
- **N=6, CURR=2,3, seeds 0–3: comp 4/16 (1/4 seeds).** Prediction ≤4: HIT. Hit rate 28/49.
- **Group-size curve, N=6, seeds 0–3 (level lifts /16):** up to 3: 4; up to 4: 8; all six: 10; search 0.
  - At N=4: pairs only 6/32; up to 3 gives 43/64 pooled; all four 55/64.
  - **Pattern: practice groups need to reach about two-thirds of the team for laws to compose.** 4 seeds, a screen; replication sent to laptop 2.

## Director #12 (12:05)
- **Audit:** "about two-thirds of the team" is suggestive, not established.
  - Group size is CONFOUNDED with data per worm: at N=6, up to 3 gives about 77 sessions per worm, up to 4 about 90, all six 180.
  - 4 vs 8 out of 16 is 1/4 vs 2/4 seeds (p ≈ 0.27); "more than half" fits the data equally well.
- **Plan:**
  1. data-matched control;
  2. carry gate (groove / ≥6 cm under 10°);
  3. carry learner;
  4. division-of-labour readout;
  5. video; FINAL. Sweep not attempted.

## Round 210: data-matched group-size control (N=6, seeds 0–3)
- CURR=2,3 at E=230 (about 90 sessions per worm, matching up to 4); laws at E=110 (about 90 per worm).
- **Predictions (Director): CURR=2,3 at E=230 ≤6/16; laws at E=110 ≥8/16.**

## Round 211: carry gate (`carry_spoon.py`)
- Two worms lift the spoon level (lift-gate placement, ADH=10, rear sign −1), keep the rear, then each runs a crawl wave on j0/j1/j3.
- SIGN=+1 lifts nothing (0/64), the wrong rear direction. SIGN=−1: lifted level 64/64.
- **Carried ≥6 cm level: 3/64** random wave pairs (10–13 cm, ends 7–12 cm up, tilt 3–8°). One worm can't lift it level (lift gate), so carry is a two-worm task.
- **PASS. Prediction (55%): HIT.** Hit rate 29/50.
- Random waves rarely work (about 5%), so there is room for learning. Next: the carry learner.
- **Round 210 results (data-matched, N=6, seeds 0–3):**
  - CURR=2,3 at E=230 (about 90 per worm): 5/16 (vs up to 4 at E=200: 8/16);
  - laws (all six) at E=110 (about 90 per worm): 4/16 (vs E=200: 10/16).
  - Predictions: CURR=2,3 ≤6 HIT; laws ≥8 MISS. Hit rate 30/52.
  - **Reading: data per worm matters strongly** (all-six drops from 10 to 4 when its data is halved). At matched data, up to 3 vs up to 4 is 5 vs 8, but all-six is 4, so 4 seeds cannot separate group size from noise. **The "about two-thirds of the team" claim is WITHDRAWN as unestablished.**
  - What stands: at N=4, pairs-only fails (6/32) and pairs + triples works (43/64) with the try count controlled (laptop 2's ablation).

## Round 212: carry learner (`carry_learn.py`)
- **Library survey:** 24 waves per worm, 576 pairs.
  - At 36 rounds of crawling: 0/576 carry ≥6 cm toward +x (best 4.3 cm). Note the gate's 3/64 counted |dx|; only 1 of those went toward +x.
  - **Design change (disclosed): crawl time 72 rounds, same 6 cm bar.** Then 4/576 carry level; all 4 are robust on varied layouts (3–4/4). They share worm B's wave 14 or 10, structure additive per-worm laws could find.
- Running laws vs fixed2, seeds 0–3 (ROUNDS=72).
- **Predictions: laws ≥8/16, fixed2 ≤4/16** (Director: laws 4/8 seeds, fixed2 1/8).
- **Round 212 results, seeds 0–3: laws 10/16 (2/4 seeds), fixed2 14/16 (4/4 seeds).** Predictions: laws ≥8 HIT; fixed2 ≤4 MISS. Hit rate 31/54.
  - **Reading:** carry is learnable from shared reward (both arms find the robust wave pairs, mostly A=5 with B=14 or 10), but laws do NOT beat search here.
  - The reward is graded (cm of progress), so ranking 150 random tries and test-driving the top 10 reliably reaches the good region of a 576-pair space. Unlike the N≥3 tray, the winning combination isn't astronomically rare.
  - Laws help when joint plans are combinatorially rare (tray N=3–6); they don't when the space is small and the reward graded.
- Video: `render_carry.py`, pair (A=5, B=14) chosen by laws on seed 0 and search on seeds 0–1, evaluation layout 0: carried 7.8 cm, ends 12.7 / 8.3 cm up, tilt 7.5°. Only A crawling: 2.4 cm. On the page, with the honest search-wins result.

## Round 213: division-of-labour readout (no new runs; saved laws plans, N=4 seeds 0–3 and N=6 seeds 4–7)
- **Inverted worms (1, 3, 5):** rear j2 = +2 or +1 in 19/20 worm slots, the opposite of normal worms (−2). Forced by the body, so NOT emergent.
- **Weak worm 2 (gear 0.7) vs normal worm 0, on (j2, g0, g1):** differs on 5/8 seeds, but NOT systematically.
  - Extra tail grip g0 on 2 seeds; a dropped foot grip on 1; the wrong sign on 1 (seed 6, which still went level on that eval); j2 = −1 for worm 0 on 1.
  - j0 choices look random (they barely affect the lift).
- Prediction (≥5/8 differ): literally HIT (5/8), but no consistent role, so **no evidence of emergent division of labour beyond body-forced roles.** Scored as a MISS on substance. Hit rate 31/55.

## Round 214: sweep gate (`sweep_gate.py`; 60 cm broom bar on the floor ahead; 8 pre-screened steered crawl waves; 200 rounds)
- Swept = bar ≥15 cm in +x with yaw <15°.
- 50 g bar: 1 worm behind one END 0/8 (bar swings 20–51°); 2 worms behind both ends 7/8 (yaw about 1°).
- 100 g, μ 0.5: 1 worm at an end 0/8; 2 worms 3/8.
- **But 1 worm at the CENTRE: 6/8** (yaw 0–12°). So the end-vs-both contrast is about placement, not a task threshold.
- **Sweep FAILS as a gate**, like the heavy log, drag and the first carry design: a well-placed single worm suffices for pushing tasks.
- No learner. No prediction was logged before the centre check (I suspected it). Hit rate unchanged at 31/55.

## Director #13 (13:02)
- **Audit:** the most at-risk claim is the core lesson "laws beat search only where joint plans are rare". It rests on one post-hoc contrast (tray vs carry), which also differs in reward shape, N and physics. Carry 10 vs 14 out of 16 is thin. FINAL calls it a hypothesis unless the falsifier holds.
- **Plan:**
  1. low-choice tray (625 plans);
  2. **FALSIFIER: rare carry** (100 waves per worm, 10,000 pairs, 200 tries). If fixed2 ≥ laws, the rarity lesson is falsified;
  3. four worms carry the tray;
  4. laptop 2 replicates.

## Round 215: rare carry (falsifier)
- Survey: 1,000 random pairs from the NWV=100 library. Proceed only if fewer than 0.5% carry.
- **Survey result: 12/1000 = 1.2% carry** (top 15.5 cm), MORE than with 24 waves (0.7%). Fails the <0.5% precondition, so the falsifier is NOT run in this form. A bigger wave library doesn't make carrying rarer: about 1% of random wave pairs work regardless. (Raising the bar to 10 cm would give about 0.5%, but that is a post-hoc bar change, not done.)

## Round 216: low-choice tray, N=4 (Director step 1, the mirror test)
- Each worm may use only 5 lift parts (j0, j2, g0, g1): (0,−2,0,1), (0,2,0,1), (1,−2,1,1), (−1,2,1,1), (0,0,1,1). 625 joint plans; 2 of 5 parts are right-way for each body.
- **Predictions (Director): laws 12/16, fixed2 11/16, i.e. search catches up when plans aren't rare.**
- Gate: random joint plans level 1/160 (0.6%), just under the 1–5% target. The random plans also draw the yaw aim (j1, j3) at random.
- **Audit note (mine):** in ALL tray comparisons fixed2 uses a fixed random aim, while the laws arms aim per layout with the learned reach law. Closed-loop aiming is a built-in advantage for laws. Laptop 2 measured it at N=3: no-aim 9/32 vs 13/32. The shifts are only ±1 cm, so the effect is modest but real; disclose it in FINAL.
- **Round 216 results (PSUB=5, N=4, seeds 0–3):**

| Arm | Level lifts |
|---|---|
| laws | **16/16** |
| laws without aiming (NOAIM=1) | 16/16 |
| fixed2 | 12/16 |

  - Predictions: laws 12 MISS (by 4); fixed2 11 HIT. The pass bar "fixed2 within 2" narrowly fails (gap 4). Hit rate 32/57.
  - **Reading:** with 625 plans instead of 100⁴, search jumps from 1/32 (full library) to 12/16. That SUPPORTS the rarity lesson: search's failure on the full tray is mainly rarity.
  - Laws still lead by 4/16. It is NOT aiming (NOAIM gives the same 16/16), so it is better lift-part choice. One 4-seed screen.
  - The aiming confound is shown to be negligible at N=4 with ±1 cm shifts.

## Round 217: four worms carry the tray (`tray_carry_gate.py`; right-way scripted lift, then 72 rounds)
- All four crawl random waves: carried level 0/96 (tray moves up to 36 cm, but only 2/96 stay level).
- Only worm 0 crawls: 0/96 (10 still level). Only the axis worms 0 and 2 crawl: 0/96 (11 still level).
- **Hold only (no crawling): still level 0/96.** The four-worm lift does NOT persist: within 72 rounds the tray always loses levelness.
- **GATE FAILS. Step 3 is stopped.** Prediction (gate passes 60%): MISS. Hit rate 32/58.
- **Caveat for all tray results (disclose in FINAL):** "level lift" is measured a few rounds after lifting. The lift is momentary, not a sustained hold. A sustained hold / carry would need stronger grip or bracing.
- **Hold diagnosis:** at KP 1.5 (default) the lift holds about 36 rounds, then one grip fails (lowest rim 7.8 → 1.8 cm, tilt 17°). At KP 3 the lift holds level all 72 rounds (8.5 cm, 2.9°); ADH 20 doesn't help.
- **Gate at KP 3:** hold-only level 96/96; all crawl: carried 0/96 (0 still level); axis crawl: 0/96 (1 still level). Crawling while holding breaks levelness. **Four-worm tray carry is NOT feasible with these bodies. Stopped.**
- Laptop 2 shows OFFLINE (Remote Control); jobs 20–22 are unconfirmed. Running the same-commit N=4 table here.

## Round 218: same-commit N=4 table (seeds 0–7, TD=1, current HEAD)
- **Predictions: laws ≥24/32, fixed2 ≤8/32.**
- **Round 218 result: laws 28/32 (6/8 seeds), fixed2 1/32 (0/8)** at the current HEAD, seeds 0–7, 7 min. Predictions HIT ×2. Hit rate 34/60.
  - This is the clean same-commit N=4 number for FINAL; it matches the pre-change 28/1.

## Round 219: N=6, more seeds (8–11), laws vs fixed2
- **Predictions: laws ≥8/16, fixed2 ≤3/16.**
- **Round 219 result (N=6, seeds 8–11): laws 8/16 (2/4 seeds), fixed2 6/16 (1/4 seeds).** Predictions: laws ≥8 HIT; fixed2 ≤3 MISS. Hit rate 35/62.
  - N=6 over 12 seeds: laws 28/48 vs fixed2 9/48. Large seed variance; running seeds 12–15.
- **Seeds 12–15: laws 3/16, fixed2 0/16.**
  - **N=6 over 16 seeds: laws 31/64 (48%) vs fixed2 9/64 (14%).** About 3.4×, with large seed variance (per-4-seed laws scores 10, 10, 8, 3).
  - Prediction for seeds 12–15 not logged separately (Round 219's prediction covered seeds 8–11 only).

## Round 220: curriculum on fresh seeds (N=4, seeds 8–15, TD=1)
- CURR=23 (pairs + triples) vs CURR=2 (pairs only), comp arm. **Predictions: CURR=23 ≥16/32, CURR=2 ≤8/32.**
- **Round 220 results (seeds 8–15): CURR=23 26/32 (6/8 seeds); CURR=2 16/32 (4/8 seeds).** Predictions: CURR=23 HIT; CURR=2 ≤8 MISS. Hit rate 36/64.
  - Pairs-only is NOT a clean failure: 6/32 on seeds 100–107 (laptop 2), 16/32 here. Running CURR=2 on seeds 0–7 at the same commit for a matched table.
- **CURR=2 seeds 0–7: 14/32.**
- **Matched curriculum table, N=4, TD=1, 24 seeds per arm** (seeds 0–7, 8–15 here; 100–107 laptop 2):

| Arm | 0–7 | 100–107 | 8–15 | Total |
|---|---|---|---|---|
| pairs + triples (never all four) | 18 | 25 | 26 | **69/96 (72%)** |
| pairs only | 14 | 6 | 16 | **36/96 (38%)** |

  - Reference, all four practising: 28/32 (0–7), 27/32 (100–107). Search: 1/32, 7/32.
  - **Corrected claim:** triples roughly DOUBLE success over pairs-only. Pairs-only is weak but not a failure (the earlier "pairs fail" came from the 6/32 seed set).

## Director #14 (14:00)
- **Audit:** fixed2 is BLIND random search; no structured search was ever run. The honest claim so far is "laws beat RANDOM search".
- Also for FINAL: the lift is momentary; the curriculum table mixes two commits (laptop 2's seeds 100–107); hit rate 36/64.

## Round 221: structured-search baseline `hill` (N=4, TD=1, seeds 0–7)
- 50 random plans, then 150 single-worm mutations, each kept only if its real training-layout score (min − 0.3·spread) improves. Same fixed aim as fixed2.
- **Prediction (Director): hill 7/32** (stalls on the flat min-minus-spread plateau). If hill ≥20/32, the headline becomes "laws match smart search".
- **Round 221 result: hill 23/32 (6/8 seeds)**, vs laws 28/32 and fixed2 1/32 on the same seeds. Prediction 7: MISS (badly). Hit rate 36/65.
  - **The headline changes:** a simple structured search (single-worm mutations judged by real trials) nearly matches the learned laws at N=4. "Laws beat search" was "laws beat BLIND search".
  - Next: N=4 laws vs hill on seeds 8–15; hill at N=6 (laws 31/64, blind search 9/64). **Predictions: N=4 seeds 8–15: laws 26, hill 22; N=6 hill ≈ laws (within 6/32 on 8 seeds).**
- **Round 222 results.**
  - **N=4, seeds 8–15: laws 26/32 (7/8 seeds), hill 15/32 (4/8).** N=4 over 16 seeds: **laws 54/64 (84%) vs hill 38/64 (59%)** vs blind search 1/32 (seeds 0–7).
  - **N=6, seeds 0–7: hill 6/32 (1/8)**, vs laws 20/32 on the same seeds.
  - Predictions: laws 26 HIT; hill 22 MISS; N=6 hill within 6 of laws MISS. Hit rate 37/68.
  - **Reading: the laws' lead over a sensible structured search grows with team size** (N=4 about 1.4×, N=6 about 3.3×). Hill-climbing with real trials gets stuck as the joint space explodes; per-worm laws extrapolate.
  - Running hill on N=6 seeds 8–15 to match the 16-seed laws total (31/64).
- **N=6 hill, seeds 8–15: 12/32** (laws on these seeds: 11/32, a tie).
  - **N=6 over 16 seeds: laws 31/64 vs hill 18/64 vs blind 9/64.**
  - The laws' lead over structured search is about 1.4× at N=4 (54 vs 38) and about 1.7× at N=6 (31 vs 18): modest growth with team size, NOT the 3.3× the first 8 seeds suggested.

## Round 223: N=8 gate (worm 7 also inverted)
- 18 cm tray: all rims 0.0 (8 worms too crowded to grip; broken setup).
- 24 cm tray (TRG 0.21), 160 g: 8 lifting gives level 2.2°; **7 lifting also gives level** (4.3°).
- **GATE FAILS at N=8:** neighbours carry a missing worm's edge, so the team is redundant. No prediction was logged before the gate (slip).
- Exploratory only (no gate): N=8 laws vs hill, 4 seeds, 24 cm tray. Prediction: laws ≥ 1.5× hill.
- **N=8 exploratory (no gate), seeds 0–3: laws 8/16 (2/4 seeds), hill 0/16** (lowest rim 0.0, it never gets a full lift). Prediction (laws ≥1.5× hill): HIT. Hit rate 38/69. Wall 10.5 min (over the cap). Confirming on seeds 4–7.
- **N=8 seeds 4–7: laws 8/16, hill 0/16. N=8 over 8 seeds: laws 16/32 vs hill 0/32** (hill never lifts every rim).
- **Laws vs structured search by team size:** N=4 54/64 vs 38/64; N=6 31/64 vs 18/64; N=8 16/32 vs 0/32. The gap widens sharply at N=8. Caveat: the N=8 task has no gate (7 worms suffice on the 24 cm tray), which should make it EASIER for search, yet hill gets 0.
- Video: N=8 seed 0's learned plan on its FIRST evaluation layout (not cherry-picked): rims 3.2–6.7 cm, 4.9°, level. Swapped laws (worms 0 and 1) alongside. Both are on the page. The N=8 rerun with SAVE reproduces 8/16.

## Director #15 (15:05): FINAL audit
- Fixes applied: hit rate 38/69; mixed denominators; 'seconds' changed to 'partway through a short hold'; laptop 2 repeated only the morning's tests; N=8 softened to 'clearly, in an early test'; headline caveats added (placement, momentary lift, seed variance, aiming, by-design controls); curriculum mixed commits; carry crawl time doubled; jargon ('Director', 'rhythm pairs') explained; page link moved to the end.
- **N=8 fixed2 (blind search), seeds 0–7: 0/32.** N=8 table: laws 16/32, hill 0/32, blind 0/32.

## Round 224: sustained-lift test (N=4, KP=3, HOLD=36 rounds before scoring, seeds 0–7)
- Removes the momentary-lift caveat if it holds: training AND evaluation are both scored after a 36-round hold, with stronger joints.
- **Predictions: laws ≥22/32, hill ≤20/32.**
- First attempt (8 seeds, laws + hill) hit the 25-min timeout with no output (episodes much longer). Re-running at 4 seeds, one arm at a time.
- **Laws (KP=3, HOLD=36), seeds 0–3: 9/16 (3/4 seeds)**, lowest rim 3.4 cm, tilt 9.4°. Prediction ≥22/32 (≈11/16): MISS. Hit rate 38/70. Wall 8.7 min. Running hill under the same conditions.
- **Hill (KP=3, HOLD=36), seeds 0–3: 11/16 (3/4 seeds)** vs laws 9/16. Prediction hill ≤20/32 (≈10/16): MISS (by 1). Hit rate 38/71. **Sustained lift at N=4: search matches (slightly beats) the laws.** Consistent with laws' edge at N=4 being modest; 4 seeds only.

## Round 225: sustained lift at N=6 (KP=3, HOLD=36, seeds 0–3)
- Does the laws' edge over hill return at N=6 for lasting lifts? **Prediction: laws ≥ hill + 3/16.**
- **Round 225 results (N=6, KP=3, HOLD=36, seeds 0–3): laws 10/16 (3/4 seeds) vs hill 2/16 (0/4).** Prediction laws ≥ hill + 3: HIT. Hit rate 39/72.
  - **For lasting lifts, the same pattern holds:** search matches the laws at N=4 (11 vs 9) but falls well behind at N=6 (2 vs 10). 4 seeds each.

## Page redesign (16:45, user: 'The artifact is too long')
- Rebuilt index.html: 446 KB → 9.6 KB. Hero (six-worm clip + team-size chart), one 'swap laws' toggle instead of paired clips, gate clips, two short bullet lists, carry, earlier work collapsed.
- Old 2D canvas animations dropped; the old page is saved as viz/index_long_backup.html. Renamed to 'Worm teamwork'.

## Loop end (17:57, 19 Dec 2026)
- Day complete. FINAL.md has today's section in plain language. Page shortened. Final hit rate 39/72. Loop stopped (keep-awake timer ended 17:56).
