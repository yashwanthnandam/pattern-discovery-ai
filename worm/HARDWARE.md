# Worm hardware readiness checklist (from today's simulations)

All prices are rough estimates for the Indian online market in Dec 2026. Check them before buying.

## What the simulations say the real worm needs
| Requirement | Number | Evidence |
|---|---|---|
| Sideways vs forward friction ratio | **≥ 5×, ideally 10×** (1.5× → it barely moves) | `ratio.py`: 0.1 / 3.8 / 6.2 / 13.4 body lengths at 1.5 / 3 / 5 / 10× |
| How to get it | **passive wheels under each segment** (snake-robot practice); tape scales are probably too weak | |
| Camera tracking jitter | ≤ 5% of a segment per frame, **with ~10 frames averaged per move** (≤ 2.5 mm on 5 cm segments); without averaging, body discovery fails at 5% | Round 47 |
| Servo failures | 20% silent failures are tolerated | Rounds 47, 52 |
| Command latency | 1 move of delay is tolerated if the learner shifts actions by one step | Round 52 |
| Servo time to learn | body plan: ~150 moves (**~1–2 min**); gait + steering: ~1,500 moves (**~13 min** at 2 moves/s) | Rounds 48–49 |
| Joints | v1: 3 joints (4 segments). Learning is tabular over postures, so more joints means much more practice. A dead joint in a 3-joint worm leaves almost no locomotion. | Round 52 |

## Parts for ONE worm (≈ ₹3,000) and a second (≈ ₹2,000 more)
| Part | Qty | Approx. ₹ |
|---|---|---|
| SG90 / MG90S micro servos (plus spares) | 3 + 2 | 600–1,000 |
| ESP32 dev board | 1 | 400 |
| PCA9685 16-channel servo driver (drives both worms) | 1 | 300 |
| 5V 5A supply, wires, connectors | 1 | 500 |
| Segments: ice-cream sticks / 3D-print / cardboard, hinges = servo horns | | 200 |
| Passive wheels (toy-car wheels or small bearings), 2 per segment | 8 | 200–300 |
| Bright coloured stickers (5 distinct colours) | | 50 |
| Phone stand (camera looks straight down) | 1 | 300 |
| **Total for one worm** | | **≈ ₹2,700–3,200** |

## Software path (all of it exists in this repo, except the first two)
1. Phone camera → laptop (e.g. an IP-camera app) → OpenCV colour-blob tracking → 5 marker positions per frame, averaged over ~10 frames.
2. Laptop → ESP32 over USB serial or Wi-Fi → command "motor k ±25°" → PCA9685.
3. `discover_body.py` → `gait.py` / `steer.py` → `damage.py` detection logic, unchanged (marker positions in, (motor, sign) out).

## First three bench tests (in this order; stop and fix if one fails)
1. **Tracking jitter:** worm still, record 300 frames; the std of each sticker's position must be ≤ 2.5 mm (≤ 0.8 mm after averaging 10).
2. **Servo repeatability:** command ±25° 50 times per servo; measure the angle spread and the failure rate (should be ≤ 20%).
3. **Body discovery on the real worm:** 150 random moves (~2 min). Do the links, ends and wiring all come out right? With scrambled wiring this is the first real result.
Then: **gait learning** (1,500 moves, ~13 min) against a hand-designed travelling wave on the same floor.

## Known limitations to expect
- A frozen joint breaks body discovery from scratch: the two segments across it look like one rigid piece (Round 52).
- Contact tasks (pushing blocks together) were chaotic in simulation; cooperation is not demonstrated (Round 50).
- Physics was simplified (viscous drag, planar); real friction is dry (Coulomb).
