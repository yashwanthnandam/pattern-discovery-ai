#!/bin/zsh
# 3D results re-run on the realistic flat (non-rolling) body
cd /Users/yashwanth/Documents/projects/xyz/worm
export BODY=flat PEN=0.005
for cfg in "CURR=:MARKERS=0" "CURR=2:MARKERS=0" "CURR=2:MARKERS=1"; do
  IFS=: read c m <<< "$cfg"; echo "=== $c $m"
  env $c $m timeout 1200 ../.venv/bin/python mj3d_factored.py 2>&1 | grep -v -e resource_tracker -e warnings.warn | tail -4
done
echo "=== tuned wave (flat)"; timeout 1200 ../.venv/bin/python tuned_wave.py 2>&1 | grep -v -e resource_tracker -e warnings.warn | tail -2
