# Good morning: what happened overnight (18–19 December)

This is written to be listened to. Details and every number are in LOG.md, rounds 125 to the end.

## The headline

Last night's goal was yours: a task that only two or more worms can do, ideally a bridge.

**A bridge made of worms works, in simulation.** Two raised platforms have a 30 cm gap between them. Two worms lie side by side across the gap and hold their bodies stiff. A third worm crawls across on their backs.

Over two separate test runs, each with 96 tries from varied starting positions:
- across two stiff worms, about one in five got across: 37 of 192;
- across a single worm, almost never: 1 of 192;
- with no bridge, never: 0 of 192;
- with the two bridge worms relaxed instead of stiff, never: 0 of 96.

So the crossing really needs two worms, and they have to hold firm. Their sticky feet turned out not to matter; their stiffness did.

**More worms help more.** With three worms in the bridge, 48% got across, almost one in two, and 41% on a second set of crawling patterns. With four it was 44%, so it levels off once the bridge is wide enough. That's the first real evidence for your idea that more organisms multiply what's possible.

You can watch it on your visual page. It's the last section, "A bridge made of worms", and the link is in the chat.

## What's honestly not done yet

1. **I placed the bridge worms myself.** They didn't crawl into the gap on their own.
2. **The crossing worm's movement was found by search, not learned.** My learner tried five versions overnight, and never got across: 0 of 320 tries. It learns to crawl, but it can't learn to keep straight on a narrow bridge. The Director found one reason: the way it planned couldn't represent "steer back to the middle now, so I don't fall later." I fixed that in the fifth version, and it still failed: the crawl it learns has a built-in turn to one side, and it drifts off the bridge. The next idea is to learn the steering correction as its own small law, separate from the crawl.

## Other results from the night

- **The joined-pair coordination got much stronger.** It used to break when 40% of motor commands failed. The fix: the worm ignores practice moves where it can see that its joint didn't actually move. Now it beats a tuned wave on 7 of 8 pairs even at 40% failure. At the normal failure rate it improved from about 13 to 16, and beat every baseline on all 8 pairs.
- **On the realistic 3D body,** a single worm learned a crawl that beats a fairly tuned wave by about a third, even from random starting positions.
- **What didn't work:** two joined worms in 3D lost to a tuned wave, and reading the body from camera stickers alone is still only about half as good.
- **The Director's new rules paid off.** It caught two real mistakes of mine overnight: sticky feet grabbing the wrong worm, and a wrong conclusion about why the learner failed. Its predictions were right 6 times out of 9.

## After your feedback this morning

You were right that the slot bridge isn't a real-world challenge. Two things are new:
- The page now shows the bridge as real 3D video from the physics engine, flaws included.
- CHALLENGES.md lists nine realistic tasks that only groups can do, from a heavy log to a self-assembling bridge, a rescue and a hanging chain, with rules that stop me hand-fitting the world.

## Next, in order

1. Fix the learner's planning so it can learn to steer, and get it to learn the crossing itself.
2. Let the bridge worms act: crawl into the gap and stiffen only when a partner needs them, rewarded only by the partner getting across. That's real teamwork rather than a placed bridge.
3. A wider gap that needs three or four bridge worms.
