#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
source /opt/ros/humble/setup.bash
if [[ -z "${DISPLAY:-}" && "${2:-}" != "--baseline" ]]; then
    if command -v xvfb-run >/dev/null; then
        exec xvfb-run -a bash "$0" "$@"
    fi
    echo "Gazebo Classic 相机需要可用显示服务。请在图形会话中运行，或安装 xvfb 和 xauth。" >&2
    exit 2
fi
export TURTLEBOT3_MODEL=waffle_pi ROS_DOMAIN_ID=97 ROS_LOCALHOST_ONLY=0
export FASTRTPS_DEFAULT_PROFILES_FILE="$PWD/config/peers.xml" GAZEBO_MASTER_URI=http://127.0.0.1:11497
export LIBGL_ALWAYS_SOFTWARE=1 GAZEBO_MODEL_DATABASE_URI="" GSETTINGS_BACKEND=memory OPENBLAS_NUM_THREADS=1
run=$(mktemp -d /tmp/park_run_XXXXXX)
echo "本轮结果保存在 $run"
export ROS_LOG_DIR="$run/log" XDG_CACHE_HOME="$run/cache"
mkdir -p "$run/lib" "$run/log" "$run/cache"
lib=$(python3 -c 'import py_trees,os;print(os.path.dirname(py_trees.__file__))')
ln -s "$lib" "$run/lib/py_trees"
export PYTHONNOUSERSITE=1 PYTHONPATH="$run/lib:$PYTHONPATH"
cp config/map.* "$run/"
pids=()
start() {
    local tag=$1
    shift
    setsid "$@" >"$run/$tag.log" 2>&1 &
    pids+=("$!")
}
cleanup() {
    for pid in "${pids[@]}"; do kill -INT -- "-$pid" 2>/dev/null || true; done
    sleep 2
    for pid in "${pids[@]}"; do kill -TERM -- "-$pid" 2>/dev/null || true; done
}
trap cleanup EXIT
trap 'exit 130' INT TERM
if [[ "${1:-}" == "--headless" ]]; then
    tb="$(ros2 pkg prefix --share turtlebot3_gazebo)"
    export GAZEBO_MODEL_PATH="$HOME/.gazebo/models:$tb/models:${GAZEBO_MODEL_PATH:-}"
    export HOME="$run/home"
    mkdir -p "$HOME/.gazebo"
    start sim ros2 launch gazebo_ros gzserver.launch.py world:="$tb/worlds/turtlebot3_world.world"
    start state ros2 launch turtlebot3_gazebo robot_state_publisher.launch.py use_sim_time:=True
    timeout 45 ros2 run gazebo_ros spawn_entity.py -entity waffle_pi -file "$tb/models/turtlebot3_waffle_pi/model.sdf" -x -2 -y -.5 -z .01
else
    start sim ros2 launch turtlebot3_gazebo turtlebot3_world.launch.py
fi
start nav ros2 launch nav2_bringup bringup_launch.py use_composition:=False use_sim_time:=True map:="$run/map.yaml"
for i in {1..75}; do
    if grep -q 'Advertise odometry' "$run/sim.log" && grep -q 'Managed nodes are active' "$run/nav.log"; then break; fi
    sleep 1
done
ros2 run gazebo_ros spawn_entity.py -entity station -file "$PWD/config/station.sdf" -x -.9 -y -.55 -z .28
ros2 run gazebo_ros spawn_entity.py -entity distractor -file "$PWD/config/distractor.sdf" -x -.95 -y -.27 -z .22
timeout 35 bash src/reset.sh
for i in {1..45}; do
    if grep -q 'lifecycle_manager_navigation.*Managed nodes are active' "$run/nav.log"; then break; fi
    sleep 1
done
grep -q 'lifecycle_manager_navigation.*Managed nodes are active' "$run/nav.log" || { tail -20 "$run/nav.log"; exit 1; }
if [[ "${2:-}" == "--baseline" ]]; then
    # 基线只向 Nav2 发目标，不启动行为树，避免两个客户端同时控制小车。
    timeout 360 python3 -u src/eval_park_patrol.py --config config/baseline.yaml --rounds 3 --out "$run/eval_baseline.md"
    test -s "$run/eval_baseline.md"
    exit 0
fi
start detector python3 src/detector_tracker.py station_detector
start tracker python3 src/detector_tracker.py station_tracker
start evidence python3 src/evidence.py "$run/evidence"
timeout 25 ros2 topic echo /camera/image_raw --once --qos-reliability best_effort --field height >"$run/camera_height.txt" || {
    echo "未收到仿真相机图像，已停止巡检。检查显示服务与 sim.log。" >&2
    exit 3
}
sleep 3
timeout 260 ros2 launch "$PWD/src/patrol.launch.py" controller:=src/bt_park.py output:="$run/mission"
test -s "$run/mission/goals.csv"
cat "$run/mission/goals.csv"
python3 - "$run" <<'PYTEST'
import json, csv, sys
from pathlib import Path
root = Path(sys.argv[1])
with (root/"mission/goals.csv").open() as f:
    goals = list(csv.DictReader(f))
last = json.loads((root/"mission/events.jsonl").read_text().splitlines()[-1])
with (root/"evidence/index.csv").open() as f:
    images = list(csv.DictReader(f))
if len(goals)!=3 or any(r["result"]!="arrived" for r in goals) or last["event"]!="DONE" or last["reports"]!=1 or len(images)!=1 or images[0]["status"]!="saved" or not (root/"evidence"/images[0]["image"]).is_file():
    raise SystemExit("未满足演示目标，请核对航点、上报及图像归档。")
print("巡检通过：三点到达，上报一次，图像已归档。")
PYTEST
