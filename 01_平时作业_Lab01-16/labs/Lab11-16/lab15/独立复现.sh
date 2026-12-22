#!/usr/bin/env bash
# 在一次性目录运行提交副本，保留本次真实日志，不改原有结果。
set -eo pipefail
cd "$(dirname "$0")/.."
start=$(date +%s)
box=$(mktemp -d /tmp/lab15_test_XXXXXX)
echo "测试目录 $box"
exec > >(tee "$box/复现日志.txt") 2>&1
date -Iseconds
echo "请根据实际机器和操作者另行确认是否属于异机复现。"
test -f /opt/ros/humble/setup.bash || { echo "请安装 ROS 2 Humble"; exit 1; }
if ss -ltnH | grep -q ':11497 '; then echo 'Gazebo 端口已占用，请勿同时运行两份。'; exit 1; fi
mkdir -p "$box/project" "$box/home/.gazebo/models" "$box/lib"
cp -r src config 一键演示.sh "$box/project/"
cp -r "$(python3 -c 'import pathlib,py_trees;print(pathlib.Path(py_trees.__file__).parent)')" "$box/lib/"
# 优先从一起提交的基础场景中取地面和光源，避免依赖旧电脑缓存。
for m in ground_plane sun; do
    model="../../../02_大作业_题目二_视觉语义导航/config/gazebo/$m"
    if [[ ! -f "$model/model.sdf" ]]; then model="$HOME/.gazebo/models/$m"; fi
    test -f "$model/model.sdf" || { echo "缺少场景模型 $m，保留提交目录结构或安装对应模型。"; exit 1; }
    cp -r "$model" "$box/home/.gazebo/models/"
done
cd "$box/project"
export XAUTHORITY="${XAUTHORITY:-$HOME/.Xauthority}"
env -i PATH=/usr/bin:/bin LANG=C.UTF-8 USER="$USER" HOME="$box/home" DISPLAY="${DISPLAY:-}" XAUTHORITY="$XAUTHORITY" PYTHONNOUSERSITE=1 PYTHONPATH="$box/lib" timeout -k 15s 480s bash 一键演示.sh --headless | tee "$box/mission.log"
run=$(sed -n 's/^本轮结果保存在 //p' "$box/mission.log"|head -1)
test -s "$run/mission/goals.csv"
cp -r "$run/mission" "$run/evidence" "$box/"
echo "复现通过，含副本准备共 $(( $(date +%s)-start )) 秒。"
