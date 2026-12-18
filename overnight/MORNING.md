# Morning checkpoint: 18 December, about 7:45 am

This is written to be listened to. The full details are in LOG.md.

## The short version

Overnight the work went through three phases.

First, we finished the key-and-door experiments. The agent learned to invent a hidden counter by itself, and curiosity turned out to be economical but not more accurate than broad exploration.

Second, at your push, we moved to recognised benchmarks. On the ARC puzzles, our first solver gets 14% of the practice puzzles but only 2% of the official evaluation set. On the new ARC-AGI-3 games, our best agent clears about 0.6 levels per game, against 0.3 for random play. That is real but small, and that track is paused.

Third, and this is the strongest result so far: on BabyAI, a widely used research benchmark, our law-discovering learner shows a clear advantage at learning rules that transfer to new situations.

## What exactly the BabyAI result is

The agent plays randomly for a few minutes, seeing only four colours. From that alone it writes down short, readable rules, such as "a key opens the door of its own colour" and "what you pick up is what you now carry".

Then we test it on colours it has never seen, and on five other levels it has never seen, without any retraining.

On those other levels, its predictions of what happens next are near-perfect on four of the five. A decision tree and a neural network, given exactly the same inputs, are clearly worse on every level.

When it has to make a real choice, namely which key to fetch for a door of a new colour, it picks correctly every time once it has had about 40,000 steps of play. The neural network stays at chance.

## What I had to correct, honestly

First, the early numbers looked too good. A fairness check showed that part of the advantage came from offering our learner the idea of "same colour", which the others did not have. Once all learners got the same inputs, the advantage shrank, but it stayed real. Our learner finds the law with about half the data the tree needs, and the neural network never finds it.

Second, this is not a benchmark win. Our agent does not yet solve whole BabyAI levels by itself, and the never-seen-colours test is a split I designed. Similar ideas exist in research, for example WorldCoder from 2024.

Third, on one level, KeyCorridor, it is weaker. The reason is simple: that level has ordinary doors, and in training it only ever saw locked ones. I am now measuring how quickly it picks up that new law from a little experience in the new level.

## Plan for the rest of the day, until 6 pm

1. Finish the quick-adaptation test.
2. Build a full agent that uses its learned laws to solve BabyAI levels with new colours, and compare the experience it needs against standard reinforcement learning, which is known to need far more.
3. Then return to ARC-AGI-3, using this rule learner as the agent's model of each game, with a strict stopping rule.
4. At 6 pm, a final summary, also written for listening.
