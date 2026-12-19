# Final summary: 17–19 December 2026

This is written to be listened to. Every number has a matching entry in LOG.md, with the code beside it in the repository.

## The one-minute version

We built a small learner that writes down short, readable laws from its own experience, preferring the simplest law that fits. We tested it in three worlds.

In puzzle and game benchmarks, the results were real but small, and we paused that work.

In a grid-world benchmark called BabyAI, the laws it found transferred to colours and levels it had never seen, better than a decision tree or a neural network given the same inputs.

The most promising work came today, with a simulated worm. It doesn't know its own body: its motors are wired in a secret order. It works out its own body, invents its own way of crawling that beats one I designed by hand, re-learns after damage, and tells apart "me", "another creature" and "a thing". It does this in a full physics engine with realistic faults, and it learns faster when it's curious. In the afternoon, two joined worms discovered by themselves a way of coordinating that I hadn't thought of, watching the partner's rhythm, and it beat my hand-written rule, also in the full physics engine. A worm in real 3D with gravity discovered an inchworm-style crawl by itself, and on a realistic body it learned a 3D crawl that beats a tuned wave. Overnight, fair tests confirmed the coordination result, but on standard outside benchmarks with fast, swimming bodies the learner clearly lost to a simple tuned wave.

Overnight, worms needed each other for the first time: a third worm crossed a gap only over a bridge made of two others holding stiff, with more worms helping more (19% across two, 48% across three), though our learner hasn't yet learned the crossing itself, and the joined-pair coordination now holds up even when 40% of motor commands fail.

Today, 19 December, worms with different bodies learned to lift a tray together that none could lift alone, four and six at a time, from one shared score. Their simple learned laws clearly beat blind trial and error, and stay ahead of a smarter step-by-step search, modestly with four or six worms, and clearly with eight in an early test. Pushing tasks turned out not to need teamwork at all.

None of the individual abilities is new to science. What's ours is that one cheap, laptop-sized learning method does all of them, with knowledge you can read.

## Part 1: overnight, the key-and-door world

In a small world of keys and doors that I made myself, the learner invented a hidden concept by itself: a counter for how many keys it holds. A curious "scientist" agent saved experience but wasn't more accurate than broad exploration.

You then asked whether we were stuck on a toy, and pushed us to recognised benchmarks. That was the right call.

## Part 2: recognised benchmarks

**ARC puzzles.** Our first solver got 14% of the practice puzzles but only 2% of the official evaluation set. That's weak.

**ARC-AGI-3**, the new interactive game benchmark and a real open challenge. On 17 games it had never seen, our best agent cleared about 0.41 levels per game, against 0.21 for random play. Its efficiency score against humans is close to zero, as it is for almost every AI system today. We paused this track when a planned check failed.

**BabyAI**, a widely used grid world with keys, doors and boxes. This is where the law learner shone:
- After random play with four colours, it wrote rules such as "a key opens the door of its own colour" and "what you pick up is what you carry". On never-seen colours, its predictions were 95–100% correct. A tree and a neural network given the same inputs got 69–84%.
- Frozen and tested on five other levels it had never seen, it was near-perfect on four. It was weaker on one, KeyCorridor, because training never showed it an unlocked door. About 2,000 steps in the new level fixed that.
- It does the same from **raw pixels**: it found the objects in the image without labels, then learned the same transferable laws.
- A standard reinforcement learning method, PPO, also transfers to the new colours (0.83) but needs about 25 times more experience.
- The honest limits: this isn't a benchmark win. Our complete agent solves only about 38% of the new-colour levels from pixels. And the test with never-seen colours is a split I designed.

**Fighting coincidences.** The learner sometimes believes a coincidence, such as "keys open doors when the door is next to a wall". An agent that deliberately tests its weakest beliefs fixed about half of those cases, where the same amount of ordinary play fixed none. The remaining failures stay unexplained.

## Part 3: today, the worm

You asked to bring this into the physical world with ₹10,000 and a laptop. We chose a worm made of a few segments with small motors and coloured stickers, and simulated it before buying anything.

What the simulated worm does by itself, with no labels, and without knowing which motor does what:
1. **Discovers its body.** From about 100 random wriggles it finds which stickers are joined, which two are the ends, and which motor bends which joint. It got this right in 20 of 20 worms, and 6 of 6 in the full physics engine, MuJoCo.
2. **Invents a way to crawl.** In the physics engine, its own crawl went 10.9 body lengths in 200 moves, against 6.5 for a wave I designed by hand.
3. **Learns to steer.** From the same practice it learns to curve left and right, and reached 21 of 24 random targets, against 2 of 24 without steering.
4. **Survives rewiring.** Its knowledge is stored about its body, not its motors, so after the wires were swapped it recovered with 20 times less practice.
5. **Handles real-world messiness:** a shaky camera (looking several times and averaging), motors that ignore one command in five, and a short delay.
6. **Notices a dead motor** from its own surprise, correct in 12 of 12 tests. After a better body law, it relearned a new crawl that reached 99% of its old distance. My hand-designed crawl manages a quarter of that on the damaged body. Quick fixes without relearning recovered only 20–50%.
7. **Tells "me", "another creature" and "a thing" apart:** about 98% of stickers labelled correctly, also in the physics engine with camera noise. It notices when the other creature responds to it, and can then learn to steer that other creature through its own actions, though only a little better than simply doing its own crawl and letting the other copy it.
8. **Curiosity helps.** Here curiosity means trying the move it has tried least in its current pose, which is novelty-seeking more than deep curiosity. In the physics engine, on 10 fresh worms, curious practice learned a better crawl than random practice on 9 of 10 worms, about 1.3 times better at 1,000 practice moves.
9. **Two worms joined end to end** learned to move together without any coordination rule: 57% better than each running its solo crawl, with curious practice. A "my half plus your half" way of thinking worked better still. But this is coordination without communication, not yet useful teamwork: the joined pair is no faster for its length than a single worm. This was in the simpler physics; the afternoon section below improves on it and checks it in the full physics engine.

What failed with the worms: pushing a heavy block together. The contact physics was chaotic, and the two worms mostly got in each other's way.

## What this means for building it

The simulations produced a concrete shopping and testing list, in worm/HARDWARE.md:
- about ₹3,000 per worm;
- small wheels under each segment, because the worm needs sideways sliding at least 5 times harder than forward sliding;
- a phone camera tracking bright stickers to within about 2–3 millimetres;
- about 15 minutes of motor time to learn.

The first three bench tests are camera jitter, servo repeatability, and whether the real worm discovers its own body.

For your long-term vision, many organisms that hang onto each other, form shapes and help each other in ways we can't imagine, add magnets at the head and tail of each worm, so they can later choose to attach and let go.

## This afternoon: can the organisms find the right way of thinking about each other?

With two joined worms, the right "law" matters a lot. A middle-sized law, "my own half, plus just the one joint of my partner that touches me", learned with far less practice than a big one. Four findings:
- **Choosing between laws by prediction picked the wrong one.** Choosing by a short test drive, keeping whichever law actually crawls best, picked the right one in 15 of 16 cases. That echoes a known research point: judge a model by what it lets you do.
- **But I had written the candidate laws myself.** When the worms had to build their law step by step, they found the right ingredient in only 5 of 8 pairs and fell short of the pass bar.
- **A correction:** on fresh worm pairs, even my hand-written law didn't beat simply letting each worm keep its solo crawl, at 5,000 practice moves.
- **Then a success, late in the afternoon.** The search had been getting stuck because it started from nothing. When each worm instead started from what it already knew alone, how its own three joints work together, and only searched for what to add about its partner, it discovered a coordination law by itself. With 20,000 practice moves the joined pair travelled 21 segments, against 15 with my hand-written law and 10 with solo crawling. It beat my law in 7 of 8 pairs and solo crawling in all 8, and the result held on a second set of 8 fresh pairs (21 against 15 and 8). The law it found wasn't mine. Instead of "my partner's nearest joint", it mostly paid attention to how its partner's two outer joints were bent together, roughly the partner's rhythm. That's an idea I hadn't thought of. Then I checked it in the full physics engine (MuJoCo), with 5,000 practice moves on 8 new pairs: the discovered law travelled 12.9 segments, against 8.0 for my hand-written law and 3.1 for ignoring the partner, beating mine in 7 of 8 pairs and ignoring the partner in all 8. Caveats: joint angles read directly; the starting point "my own joints work together" was given rather than carried over from an actual solo learning run; and the gain is biggest with lots of practice. With 5,000 moves it was 12–14 segments against about 9 for solo crawling; with 20,000, 21 against 8–10.
- **What held up best overall:** letting the worms *try* candidate laws in short test drives and keep the one that crawls best. The specific winning law varies from pair to pair. One law I briefly thought was best, predicting how the partner's rhythm will change, didn't hold up on a second set of pairs, so I withdrew it.

You can watch one pair crawl three ways (random moves, ignoring the partner, and the discovered law) on the animated page I made: https://claude.ai/artifact/CjoCjJMFCdcTC8BrNKFwRD. It's private to you unless you share it.

**Chains of three worms didn't work yet.** Carrying the pair's knowledge over, training two first and then adding the third (your step-by-step idea), predicting the neighbours' next moves, and letting each worm pick its own neighbour law by test drive all did worse than, or only as well as, each worm attending to its own joints. The middle worm, with a partner on each side, is where it breaks.

**Crossing a gap.** Once each worm could steer, two joined worms crossed a gap three-quarters of a worm long in 8 of 8 tries; a single worm never did. But be careful with what that means: in this simple physics, a longer body simply bridges a wider gap. Joining is one way to get a longer body, and I decided when they joined and how they took turns.

**Discovering joining by themselves.** Then two separate worms travelled towards the gap, with an "attach" action available only when the front worm's tail and the back worm's head touched. Nobody told them attaching helps. The rule: when a worm notices it has stopped making progress (surprise), it tries something it has never tried there. It attached in only 3 of 8 runs, but every time it did, the pair crossed. In the other runs the two worms didn't meet nose to tail, partly because my simple physics barely handles worms bumping into each other. So this is a fail on the pass bar, with an encouraging hint.

I then repeated this in the full physics engine, MuJoCo, where worms properly bump into each other. (Adding collisions was a change I made after the first attempt failed.) The attach action was a magnet-like ball joint. Joined from the very start, two worms crossed the gap in 8 of 8 runs; never joined, 0 of 8. So joining itself solves the gap. But every rule I tried for *deciding* to join by themselves failed. "Attach whenever you touch" looked good at first, 7 of 8, but on fresh worm pairs it managed only 3 of 8, so that first result didn't hold up. "Attach only when stuck" managed 2 of 8. A goal-directed curiosity, which remembers that attaching was possible earlier and tries to get back there when stuck, managed 1 of 8. Remember too that the gap here is lost grip, with no gravity, so a longer joined body bridges it almost for free. So: joining up lets two simple organisms do something neither can do alone. But the smarter decision of *when* to join isn't solved, and I designed the attach action itself.

## Late afternoon and evening: first steps into real 3D

Until then everything was flat. Then I built a MuJoCo worm with gravity, a real floor, passive wheels, and joints that bend up-down as well as sideways.
- Allowed only up-down bending, the worm discovered by itself an inchworm-like crawl that lifts parts of its body off the floor.
- In the evening I found a flaw in this first 3D model: its round segments kept rolling onto their sides, which real wheels wouldn't allow. With flat, wide segments it stays upright, and some afternoon conclusions changed. On the realistic body, learning all four joints at once works well: 11.5 segments, about 28% better than a wave tuned with the same practice. The step-by-step curriculum that seemed to help in the afternoon actually hurt on this body, so I've withdrawn that claim.
- On the flat body, the worm can read its own 3D posture from camera stickers alone, 99.7–100% correct, and it worked out by itself which joints bend up-down and which sideways. Crawling with that sticker-read posture works less well, about 70% of reading the joints directly, once the worm learns what its moves actually do rather than assuming it.
- Climbing a small step failed completely, even for 400 hand-made wave patterns and stronger motors. That's a limit of this body, which has no grip to push itself up an edge, not of the learner.

## Evening: fair tests and outside benchmarks

You let the work continue overnight, so a fresh Director reviewed everything and pushed for fairer tests and for tasks built by other people.

**The headline held up.** On 8 more fresh worm pairs in the full physics engine, the coordination law the worms discovered again beat ignoring the partner (8 of 8) and my hand-written law (7 of 8). That's 16 of 16 and 14 of 16 overall. The strongest fair rival was a single wave tuned centrally for the whole pair with the same practice; the worms' own discovered coordination beat it in 13 of 16 pairs, by about a third.

**The 3D worm, judged fairly.** Against waves tuned with the same practice instead of one I wrote by hand, the learner's lead shrank, to about 16% on the first (rolling) body and 28% on the realistic flat one. No pattern at all could climb the small step.

**Outside benchmarks: an honest loss.** On Swimmer, a standard simulated swimming robot used across the field, my learner reached 21, against 71 for a simple sine wave tuned with the same practice. On a nine-segment swimmer shared by four agents, it did no better than random. The reason is clear and important: the learner judges the situation by posture alone. That works for our crawling worms, which settle after every move, but not for swimmers, where momentum carries over. Letting the learner choose for itself what to watch roughly doubled its Swimmer score, to 44, which is real evidence that it can discover its own state variables. But it's still half the tuned wave. Even handing it a ready-made rhythm variable didn't help, so the planner itself is the limit on fast, rhythmic tasks.

**What this means:** the method is good at discovering laws for slow, step-by-step bodies like our worms, and it can discover coordination between two of them. It isn't yet a general learner for fast, dynamic movement. That's the biggest gap to close.

## The night of 18–19 December: worms that need each other

Before you slept you set one goal: a task that only two or more worms can do, ideally a bridge. Here is what happened, in order.

**First, the joined-pair result got much stronger.** It used to collapse when 40% of motor commands silently failed. I found that the problem was in learning, not in moving: a law learned from cleaner practice worked fine even with heavy failures. The fix is simple and natural: the worm can see when a joint didn't actually move, so it ignores those practice moves. With that, the discovered coordination beat the tuned wave on 7 of 8 pairs at 40% failure (it used to be 1 of 8). At the normal failure rate it jumped from about 13 to about 16 segments, and beat both ignoring the partner and my hand-written rule on all 8 pairs. So the main result now passes every tough condition we tried.

**Second, a pair of joined worms in 3D did not beat a tuned wave.** Their discovered coordination still doubled the distance compared with ignoring the partner, but a rhythm tuned centrally for the whole pair won clearly. The main result holds in the flat world, not yet in 3D.

**Third, the bridge.** I built a world with two raised platforms and a 30 cm gap, and gave the worms sticky feet they switch on and off themselves. Plain crawling never crosses the gap, and a longer body doesn't help. Getting the physics right took many fixes:
- The Director caught that the sticky feet were grabbing the other worm too.
- The crossing worm couldn't climb even a 2 cm edge.
- It caught its nose on cracks between segments.
- It kept veering sideways off a bridge only one worm wide.

**The result: a bridge made of worms works.** Two worms lie side by side across the gap, and a third crawls across on their backs. Over 96 tries from varied starting positions:
- across two stiff worms: 20% got across;
- across one worm: 1%;
- with no bridge: 0%;
- with two limp worms: 0%.

A fresh replication with completely new crawling patterns gave the same picture: 19% across two worms, 0% across one, 0% with none. So crossing really needs two worms, and they must hold their bodies stiff.

**More worms, more capability.** In the last experiment of the night, I widened the bridge. With 0 or 1 worm, nobody crossed; with 2, 19% crossed; with 3, 48%, confirmed at 41% on a second set of crawling patterns; with 4, 44%. So capability climbs steeply as helpers join, then levels off once the bridge is wide enough for the crawler's side-to-side wobble. That's the first direct evidence for your intuition that more organisms multiply what's possible, with an honest ceiling. Surprisingly, their sticky feet didn't matter, only their stiffness.

**The honest limits.**
- I placed the bridge worms; they didn't crawl into place themselves.
- The crossing worm used a movement pattern found by search, not one it learned.
- My learner tried five times to learn the crossing itself, and never got across: 0 of 320 tries. It learns to crawl, but not to keep straight on a narrow beam. The Director traced part of this to how the learner planned. Even after I fixed that, the crawl it learns turns steadily to one side and drifts off the bridge.

So the morning claim is: in simulation, one worm can cross a gap only over a bridge made of two other worms holding stiff, and our learner hasn't yet learned to do it by itself.

**A note on the Director.** You asked for it to audit, predict and keep your vision in view. It caught two real flaws tonight: the sticky feet grabbing the wrong worm, and my wrong conclusion about the fall penalty. Its predictions were right about 5 times in 8.

## Today, 19 December: real-world teamwork challenges

You approved four goals for the day: push a heavy log, lift a spoon together (and drag it), carry an object together, and sweep the floor. Each had to pass a "gate" first: a check that one worm alone really can't do it. The other laptop repeated the morning's tests on fresh worlds and caught several of my mistakes, then went offline at lunchtime, so the afternoon results are from this Mac only.

**Pushing jobs failed the gate, and that taught us something.** The heavy log, dragging the spoon, carrying a beam on their backs, and sweeping with a broom bar can all be done by one well-placed worm, just more slowly. Even after I made grip depend on weight, like real friction, one worm could still push. Sweeping looked promising: pushing one end of the bar swings it round, while two worms at the ends sweep straight. But one worm pushing the middle swept straight on its own. So pushing doesn't need teamwork.

**Lifting jobs pass the gate.** Lifting needs several contact points at once, so the shape of the job forces teamwork:
- One worm only tilts the spoon; two lift it level.
- Two worms only tip a round tray; three lift it level.
- With four worms, three tip it; four lift it.
- With six worms, five tip it; six lift it.

**The worms learned to lift together, from a shared result only.** Nobody tells a worm whether its own part went well. All they get is one shared score: how high and how level the tray is. Each worm learns its own simple laws from 200 shared practice tries: how its sideways swing lines it up with the rim, and which grip and bend raise the edge. Then the group picks the combination its laws predict is best, and test-drives the top few for real. I made the worms different on purpose. Some have their lifting joint mounted upside down, so they must bend the opposite way, and one is weaker. Here's how often they lifted the tray level, on layouts they never practised. Each count is over several separate practice worlds, with four test layouts each:
- **Four worms:** the laws made 54 level lifts out of 64. Blind trial and error made 1 out of 32. A smarter search, changing one worm's move at a time and keeping whatever really helps, made 38 out of 64.
- **Six worms:** the laws made 31 out of 64. Blind trial and error made 9. The smarter search made 18 out of 64, though on half of the training runs it tied the laws.
- Swap two worms' laws, or give them all one shared law, and the lift fails almost every time. That shows the job needs each worm's own law, though with upside-down joints it would fail by design.

Three honest limits apply to all of these numbers. I placed the worms on the tray; they didn't crawl there. "Level lift" means level a moment after lifting, not a lasting hold. And results swing a lot from one practice world to the next. With six worms, groups of four worlds scored anywhere from 10 out of 16 down to 3. The learned laws also aim each worm sideways per layout while the searches don't, but switching aiming off changed nothing.

**The honest lesson.** Learned laws pay off most when the right team plan is a needle in a haystack. With six worms there are about a trillion move combinations, and step-by-step search gets lost. With fewer choices, search catches up. When I limited each of the four worms to 5 moves, blind guessing jumped from 1 in 32 to 12 in 16, while the laws got 16 in 16. That was one quick test on 4 worlds. In carrying the spoon, search actually beat the laws, 14 to 10 out of 16. There every extra centimetre counts, and there are only 576 pairs of crawl rhythms. My morning claim that "laws beat search" was too strong. It was really "laws beat blind search". A sensible search is fairly close behind: the laws lead it by about 40 percent with four worms and about 70 percent with six. That's a real but modest edge. Then, late in the afternoon, I tried eight worms on a bigger tray. There, seven worms can already lift it, so it's not a strict all-hands job. The learned laws made 16 level lifts out of 32. The smarter search and blind guessing both made none: neither ever got every edge off the floor. So the bigger the team, the more learned laws matter, gently from four to six worms and sharply at eight.

**Learning in small groups, then working as a bigger team.** Four worms that practised only in pairs and threes, never all four together, made 69 level lifts out of 96 when finally put together. Practising only in pairs made 36. A third of those runs came from the other laptop on slightly older code. So the threes roughly double success, perhaps because they show a worm what lifting feels like when most of the load is already carried. Earlier I had claimed that practice groups must reach about two-thirds of the team. A check suggested by the Director, my independent reviewer, showed that was mixed up with the amount of practice, so I withdrew it.

**Carrying.** Two worms lifted the spoon level, then crawled together while holding it, one forwards and one backwards: about 8 cm, held level. I had to double the crawling time after a first survey found no rhythm pair could get far enough. Four worms couldn't carry the tray. Their lift is momentary: at normal joint strength they lose levelness partway through a short hold. With stronger joints they can hold it, but crawling pulls the grip apart. In a last test, I asked four strong-jointed worms to lift the tray and keep it level through a longer hold. Their learned laws managed it 9 times out of 16, and the smarter search 11. So for lasting lifts with four worms, a sensible search does as well as the laws. With six worms the picture flips: the laws managed a lasting level lift 10 times out of 16, and the smarter search only 2. Same pattern as before: the bigger the team, the more the learned laws matter. These were small tests, on 4 practice worlds each.

**What didn't happen.** The different roles were forced by the bodies: upside-down worms bend the other way. The weaker worm didn't take on any consistent special role, so there's no emergent division of labour yet. The worms were placed on the object, not crawling there themselves; that attempt was parked because box-shaped bodies jam against the object.

**The visual page**, now shortened, has looping 3D clips of all of this: the spoon, and teams of three, four, six and eight worms lifting the tray. Each team is shown next to the same plan with two worms' laws swapped, which tips the tray. There's also the two-worm carry. The link is at the end of this summary.

**About predictions.** Before each test I wrote down what I expected. Today I was right 39 times in 72, a little over half. My biggest misses were exactly the interesting results, like the smart search doing far better than I expected.

## About using open-weight models

You asked whether we could use existing open models, for example from Hugging Face. We already use open tools: the physics engine and the benchmarks. I kept the learner itself built from scratch, because a big pretrained model already knows so much from human data that we couldn't tell whether anything was discovered. Two safe uses: open vision models as the real worm's eyes, and open models as a fair comparison. I raised one option: letting a language model propose candidate laws for the worms to test. You asked why we'd need that, and the honest answer is that we don't. It would bring in human knowledge and blur what the worms discover themselves. The weakness it would patch, finding the right shape of law, has ordinary fixes within our own approach: better search, longer test drives, and curiosity aimed at the experiments that tell candidate laws apart. Decision: stay fully self-discovered.

## Honest place in the world

- **Prior work:** a robot discovering its own body was shown by Bongard and Lipson in 2006. Recovering from damage, telling self from others, and learned snake gaits all have earlier research too. Swarms that form shapes exist, such as Kilobots and M-Blocks, but there the shapes are designed by people.
- **What's ours:** one small learner covering all of these with readable laws; knowledge stored about the body, which makes re-wiring cheap; and the result that curiosity speeds up learning a body in a full physics engine.
- **What's not solved:** learning big bodies from little data. With 6 joints there are about 15,000 poses, and our learner needed 20,000 practice moves. Chains of three or more coordinating worms, real cooperation such as carrying things, combining skills into new ones, and open-ended goals that the organisms choose themselves are also unsolved.

## Recommended next steps

0. **After today's teamwork challenges.** (a) Give the worms a grip that holds, so a lift lasts and a group can carry the tray, not just lift it for a moment. (b) Let the worms crawl to the object and get into position themselves, instead of being placed there. (c) Always compare against a sensible step-by-step search, not just blind guessing; today showed how much that matters. (d) Look for real division of labour: tasks where worms with the same body still end up taking different roles. (e) Scale the lifting team to 8 to 10 worms, practising in small groups, where today's results suggest learned laws should matter most.
0b. **The bridge, continued.** (a) Fix the learner's planning so it can steer: let it plan across its sideways-offset states instead of holding them fixed. That's the diagnosed reason it couldn't cross. (b) Let the bridge worms act: crawl into the gap themselves and stiffen when a partner needs them, rewarded only by the partner's crossing. That turns the placed bridge into real teamwork. (c) A wider gap that needs three or four bridge worms.
1. Build one worm (about ₹3,000) and run the three bench tests.
2. In simulation: make the learner generalise across poses AND discover the shape of its own laws, so bigger bodies and groups don't need huge amounts of practice. Give the organisms a curiosity smart enough to decide *when* joining is worth it.
3. Continue in 3D on the realistic flat body: improve crawling from camera stickers alone, and redesign the body so it can grip and climb. Hanging, lifting, climbing and forming shapes all need this.
4. Add attach-and-release magnets, and let curiosity, not my goals, drive what the organisms try together.
5. Scale up step by step, as you suggested: pairs, then chains of 3, then 10, then 100, each learning only *local* laws about its neighbours, like the partner-rhythm law. The step from 2 to 3 is the current blocker; a sensible next try is for each worm to search for its own neighbour law by test drive, on top of its solo knowledge, which is what worked for pairs. Then measure which abilities grow with numbers, such as the widest gap crossed or the heaviest load moved. Your intuition that many organisms could be far more capable is plausible for tasks like bridging and carrying, as ant colonies show. But today also showed the risks: interference, and learning that explodes if each one tries to understand the whole group.

## A rough sense of time

Three worms coordinating reliably in simulation: probably days of iterations. Ten or more building on what smaller groups learned: weeks, and likely a new idea. Two real worms on a table showing the discovered coordination: a few weeks after the parts arrive. Hundreds of organisms forming shapes and helping each other: honestly, years of research; nobody has done it yet.

## The visual page

All of the videos, looping, with plain explanations: https://claude.ai/artifact/CjoCjJMFCdcTC8BrNKFwRD. It is private to you unless you share it.
