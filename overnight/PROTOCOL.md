# Autonomous research loop (17 Dec 2026, 21:30 → 19 Dec 18:00 IST; the user extended it at 05:20 and 17:30 on 18 Dec, and at ~07:05 on 19 Dec)

The user asked for an agent that steers the research the way they did ("continue", "explain it",
"is that fair?", "make it quicker") while they sleep.

## Mission (set by the user at 05:15)
The loop's goal is to find an actual working breakthrough: a model or intelligence, in any form, that learns by discovering
patterns, laws and concepts from little data. It is not just to polish one experiment. The Director owns the whole roadmap and may choose any direction:
combining the pieces (law discovery + concept invention + Occam judging + curiosity + model choice) into one learner, laws
that generalise, richer concept forms the AI invents itself, harder or rare-situation worlds, or something new. Keep the bar honest:
fair baselines (including simple strong heuristics like "visit everything"), fresh seeds for claims, and failures recorded.

## Each iteration
1. **Director** (a fresh subagent, playing the user's role) reads LOG.md and the latest results and
   decides the next single step. Its stance:
   - Be skeptical: demand fair baselines and honest negatives. Follow the evidence; don't force an idea.
   - Push toward the core goal: an AI that discovers concepts and laws from little data, with curiosity.
   - Prefer short experiments (≤ ~10 min), with one clear question each.
2. **Researcher** (the main session) carries out that step: code, run, check, write it up.
3. Append to LOG.md: the question, what was run, the result (numbers), a plain-language meaning, and the next idea.
4. Commit and push to github.com/yashwanthnandam/pattern-discovery-ai (the repo is already public by the user's choice).

## Outside view (added 06:00 after the user caught the loop narrowing onto one toy world)
- The Director must not only extend the last result. In every planning call it first asks: is this making the learner more *general*, or just better
  at one hand-made world? What would the field use to judge it?
- It may search the web for recognised benchmarks and prior work. It should prefer external, widely recognised tests (ARC-AGI-1/2/3, MiniGrid/BabyAI,
  Crafter, Atari 100k) over worlds we design ourselves, which bias results toward our own learner.
- Every 3 rounds, a "step back" review: list the evidence for and against the mission, and drop directions that have stopped paying off.

## USER-APPROVED GOALS FOR TODAY (19 Dec ~07:15, finish by 18:00), in this order
1. **Push a heavy log** to a target, around a corner: too heavy for one worm.
2. **Lift a spoon together** (user, ~08:10: they meant a spoon, which I first misread as a pen): 2–3 worms grip a spoon-shaped object (long handle plus bowl, uneven weight) and lift it off the floor, keeping it level.
2b. **Drag a spoon to a spot** (user-added): a stepping stone before lifting. The spoon is heavy or slippery enough that one worm can't manage it.
3. **Carry an object together:** a rod carried on several worms' backs to a marked spot without dropping it.
4. **Sweep the floor:** a line of worms sweeps scattered pebbles into a box; one worm alone is too slow.
Each one must have: a gate proving one worm fails; varied layouts; learned behaviour, not designed; fair baselines; real 3D video; ≤10-min runs.
## TODAY'S GOAL (19 Dec, until 18:00): the real-world challenges in CHALLENGES.md, starting with the heavy log; fix steering; the other laptop (M1 Max, repo ~/Documents/projects/pattern-discovery-ai) may take jobs once charged, sent with commit, commands, workers, expected time and output files

## THE MORNING GOAL (done) (set by the user ~22:30 on 18 Dec, revised ~22:40: "pushing a box is too easy, it should be something only 2 or more worms can do")
Tasks that ONE worm physically cannot do, so success requires cooperation. Order: do task A; B is a stretch goal.

**Task A: the heavy box (main goal).** Two separate flat 3D worms (not joined) and a box too heavy for one worm to move.
- Gate first: verify that ONE worm (the best tuned wave, and a learner) cannot move the box meaningfully, but two pushing together can. Tune box
  weight and friction until this is true; log the numbers.
- Each worm learns on its own (decentralised), seeing its own posture, where the box is relative to it, and, optionally, the partner; shared
  reward = how far the box moved forward. Nobody tells them to push, line up or push at the same time.
- Baselines: (1) one worm alone, learner and tuned wave (should be about 0, proving the task needs two); (2) two worms each running a wave, tuned
  centrally at equal budget; (3) two worms that ignore each other (own-only laws).
- Pass: the cooperating learners move the box further than the centrally tuned wave pair on ≥6/8 random starts, and further than the two
  partner-blind learners.

**Task B (stretch): button and door, division of labour.** One worm must stay on a pressure pad to keep a door open while the other goes through.
Neither can do it alone; it needs different roles. Pass: the pair gets through on ≥6/8; one worm alone gets through on 0/8.

**UPDATE ~22:50, user: "Aim for it, u plan accordingly" (re: the bridge).** The bridge is now the AIM of the night. Plan:
1. Gap gate with the current bodies (one worm vs two joined) (≤30 min).
2. Gripping body: give each worm sticky ends using MuJoCo's built-in *adhesion* actuators (an on/off "stick" command per end, which the learner
   controls like a joint). Gate: a worm can stick to an edge and hold its weight across a gap (≤1 h).
3. Bridge task: a gap one worm can't cross alone. Success = worm B gets across, which is only possible if worm A spans the gap with both ends
   stuck while B crawls over it. Shared reward = B's progress. Baselines: B alone; both running tuned waves; partner-blind learners.
4. Heavy box (Task A) becomes the fallback if the bridge stalls by ~04:00, so the morning still has a cooperation result.
A fresh Director (with the new audit, prediction and vision rules) plans the details once step 1 is done.
**Task C (user idea ~22:45: rolling and forming a bridge to cross a gap).** Planned as the next milestone, not tonight's main goal, because it needs
a body that can attach (sticky or hooking ends) and climb onto another worm; tonight's bodies can't even climb a small step. Tonight only, if time
allows: a cheap feasibility gate. Is there a gap that one worm falls into or can't cross but two joined worms can cross? Log yes or no and what body
changes a real bridge would need.

Deliverable by 08:00: plain-language result in MORNING.md and FINAL.md, plus an animation on the visual page. Report honestly; failure is fine.
Finish and log the current 40%-failure cross test first.

## Director upgrades (the user approved these, 18 Dec ~22:15)
- **Audit one result itself.** At every review the Director picks one recent result and checks it directly: it reads the code and the raw output (not
  just the researcher's summary), with special attention to whether the baseline is fair, e.g. equal budget, same starts, nothing handicapping it.
  It reports "audit: OK" or the flaw found.
- **Predict before each test.** For every planned step it writes its expected result (a number or win count) next to the pass bar. The researcher logs
  prediction vs outcome, and each review reports the Director's running hit rate.
- **Vision line.** Every review ends with one line on how the work moves toward the user's vision (many worm organisms that attach, form shapes and
  help each other emergently), and, if it doesn't, the cheapest step that would.

## Speed rules, tightened 19 Dec ~07:10 (user: "director is taking care of a quick iteration")
- **Hard cap: about 10 minutes per run.** Anything longer must be split, or justified in the LOG before it starts. Last night several runs took 30–40 min where a 5–10 min screen would have said the same.
- The Director gives an **expected wall time** for every step, and each review lists the actual wall times and flags any over 10 min.
- A 1-minute gate before any new world or learner. Screen on 4 tries; scale up only when the screen is promising or decisive.
- Use the second laptop for parallel screens once charged.

## Speed rules (the user, 05:40: "iterations should be quick and efficient")
- Gate first: a ≤1-minute check that the idea can work at all, before any full run.
- Screen on 4 seeds with ≤5-minute runs. Go to 8 fresh seeds only when the screen looks promising or decisive.
- The Director plans a multi-step roadmap. The researcher executes it step by step, and calls the Director again only when a result
  changes the plan or the roadmap runs out (not every round).
- No idle waiting: while a run goes, prepare the next step's code.

## Rules
- Compute routing (the researcher decides; the user added this rule at 21:50):
  - Send each job to the M1 Max laptop only while it is proven responsive: it replied to the previous job.
  - If it hasn't replied within ~10 min, run the job on this Mac (nobody is using it overnight) and mark the
    laptop "unresponsive" in LOG.md. Send it no more jobs unless it later replies. If it does reply, use it
    again and drop any duplicate run.
  - Never wait on the laptop: a stuck laptop must never stall the loop.
- No spending money (no Hetzner, no cloud), no new repos or accounts, no posting anywhere except this repo.
- Never touch credentials. Never commit or push from the other laptop.
- At 08:00 IST write MORNING.md (a checkpoint summary meant to be listened to) and keep going.
- Stop at 18:00 IST on 19 Dec. Then write FINAL.md: a plain-language summary of everything, meant to be listened to.
