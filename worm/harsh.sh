#!/bin/zsh
# Headline under harsher physics: seeds 620-627; discovered vs own vs hand (mj_law) and tuned central wave (mj_pair_wave)
cd /Users/yashwanth/Documents/projects/xyz/worm
for cfg in DRAG=0.15 DRAG=0.6 FAIL=0.4 RATIO=5; do
  echo "=== $cfg"
  env $cfg S0=620 BUDGET=5000 timeout 1500 ../.venv/bin/python mj_law.py 2>&1 | grep -v -e WARN -e resource_tracker -e warnings.warn -e "^ *$" | tail -6
  env $cfg S0S=620 timeout 1500 ../.venv/bin/python mj_pair_wave.py 2>&1 | grep -v -e WARN -e resource_tracker -e warnings.warn | tail -1
done
