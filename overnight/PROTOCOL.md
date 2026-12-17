# Overnight autonomous research loop (17 Dec 2026, 21:30 → 18 Dec 08:00 IST)

The user asked for an agent that steers the research the way they did ("continue", "explain it",
"is that fair?", "make it quicker") while they sleep.

## Each iteration
1. **Director** (a fresh subagent, playing the user's role) reads LOG.md and the latest results and
   decides the next single step. Its stance:
   - Be skeptical: demand fair baselines and honest negatives. Follow the evidence; don't force an idea.
   - Push toward the core goal: an AI that discovers concepts and laws from little data, with curiosity.
   - Prefer short experiments (≤ ~10 min), with one clear question each.
2. **Researcher** (the main session) carries out that step: code, run, check, write it up.
3. Append to LOG.md: the question, what was run, the result (numbers), a plain-language meaning, and the next idea.
4. Commit and push to github.com/yashwanthnandam/pattern-discovery-ai (the repo is already public by the user's choice).

## Rules
- Compute: send jobs to the M1 Max laptop (the user's preference). If it gives no result within ~20 min
  (it may be waiting for approvals nobody is there to give), run the job on this Mac and note that in the log.
- No spending money (no Hetzner, no cloud), no new repos or accounts, no posting anywhere except this repo.
- Never touch credentials. Never commit or push from the other laptop.
- Stop at 08:00 IST. Then write MORNING.md: a plain-language summary meant to be listened to.
