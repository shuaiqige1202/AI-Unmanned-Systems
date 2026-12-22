#!/usr/bin/env bash
set -e
gz model -m waffle_pi -x -2 -y -.5 -z .01 -Y 0
ros2 topic pub --once /initialpose geometry_msgs/msg/PoseWithCovarianceStamped "{header: {frame_id: map}, pose: {pose: {position: {x: -2.0, y: -0.5}, orientation: {w: 1.0}}}}" >/dev/null
sleep 1
