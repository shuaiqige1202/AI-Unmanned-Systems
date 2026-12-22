#!/usr/bin/env bash
set -eu
for round in 1 2 3; do
 for variant in full ablated; do
   bash src/reset.sh
   flags=()
   if [ "$variant" = ablated ]; then flags+=(--no-merge); fi
   python3 src/bt_park.py "lab15/${variant}_${round}" "${flags[@]}" --ros-args --params-file config/patrol.yaml
 done
done
