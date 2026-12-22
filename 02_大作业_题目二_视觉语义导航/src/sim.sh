#!/usr/bin/env bash
set -e  # 关键命令失败时中止脚本
run=$1  # 取得启动脚本分配的世界目录
python3 src/world.py "$run"  # 生成带图片展板的 Gazebo 场景
ros2 launch gazebo_ros gzserver.launch.py world:="$run/gallery.world" >"$run/sim.log" 2>&1 & pid=$!  # 后台启动仿真服务器，记下进程号以便清理
trap 'kill -INT "$pid" 2>/dev/null || true' EXIT  # 退出时通知本轮仿真服务器停止
ros2 run gazebo_ros spawn_entity.py -entity waffle_pi -file /opt/ros/humble/share/turtlebot3_gazebo/models/turtlebot3_waffle_pi/model.sdf -x 0 -y 0 -z .01  # 在起点生成 Waffle Pi 小车
wait "$pid"  # 等待仿真服务结束，保持场景运行
