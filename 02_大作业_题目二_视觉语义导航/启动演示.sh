#!/usr/bin/env bash
set -e  # 关键命令失败时中止脚本
cd "$(dirname "$0")"  # 切换到脚本所在项目目录
source /opt/ros/humble/setup.bash  # 加载 ROS 2 Humble 环境
if [[ "${1:-}" != --stress ]]; then bash 准备模型.sh; fi  # 除压力测试外，先准备并校验模型
export GAZEBO_MODEL_PATH="$PWD/config/gazebo:${GAZEBO_MODEL_PATH:-}"  # 让仿真器优先找到项目自带的模型
export ROS_DOMAIN_ID=93 ROS_LOCALHOST_ONLY=0 TURTLEBOT3_MODEL=waffle_pi GAZEBO_MASTER_URI=http://127.0.0.1:11493  # 指定 ROS 通信域、小车型号和本机仿真服务地址
export LIBGL_ALWAYS_SOFTWARE=1 GAZEBO_MODEL_DATABASE_URI="" GSETTINGS_BACKEND=memory OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=3  # 启用软件渲染，关闭在线模型库并限制计算线程
export FASTRTPS_DEFAULT_PROFILES_FILE="$PWD/config/peers.xml"  # 指定 ROS 2 底层通信的配置文件
run=$(mktemp -d /tmp/semantic_nav_XXXXXX)  # 每轮分配独立临时目录，避免混用结果
export XDG_CACHE_HOME="$run/cache" ROS_LOG_DIR="$run/log" MPLCONFIGDIR="$run/plots" YOLO_CONFIG_DIR="$run/yolo"  # 把缓存、日志和绘图配置写到本轮目录
mkdir -p "$run/cv" "$run/log" "$run/yolo"  # 预先创建依赖和日志文件夹
ln -s /usr/lib/python3/dist-packages/cv2*.so /usr/lib/python3/dist-packages/numpy "$run/cv/"  # 优先匹配系统 OpenCV 和 NumPy，避免图像桥接库版本冲突
export PYTHONPATH="$run/cv:$PYTHONPATH"  # 把项目依赖和兼容图像库加入模块查找路径
echo "本轮实测输出目录 $run"  # 告诉使用者在哪里能找到这次实验
setsid bash src/sim.sh "$run/world" >"$run/launch.log" 2>&1 & sim=$!  # 后台独立启动仿真，保存日志和进程号
cleanup(){  # 定义退出时的仿真清理步骤
    kill -INT -- "-$sim" 2>/dev/null || true  # 先通知本轮仿真进程组正常退出
    sleep 1  # 等待一秒再继续检查或清理
    kill -TERM -- "-$sim" 2>/dev/null || true  # 再请求本轮仍在运行的仿真进程终止
}  # 结束当前数据或函数定义
trap cleanup EXIT  # 脚本退出时自动执行清理
trap 'exit 130' INT TERM  # 收到中断或终止信号时退出并触发清理
for i in {1..60}; do  # 最多检查六十轮，等待摄像头启动
    if grep -qs 'Publishing camera info' "$run/world/sim.log"; then break; fi  # 从日志中看到相机就绪提示后结束等待
    sleep 1  # 等待一秒再继续检查或清理
done  # 结束轮询
grep -q 'Publishing camera info' "$run/world/sim.log" || { cat "$run/launch.log"; exit 1; }  # 仍未就绪时输出启动日志并停止
if [[ "$1" == "--stress" ]]; then  # 检查是否要求测试传感器故障
    python3 -u src/stress.py "$run/stress" "${2:-1}"  # 启动压力实验，可指定起始试验编号
    exit 0  # 当前模式已完成，不再进入普通导航
fi  # 结束前面的条件分支
if [[ "$1" == "--plus" ]]; then shift; python3 -u src/table_run.py "$run/data" "$@"; exit 0; fi  # 去掉增强模式开关，转交剩余参数给桌面任务入口
if [[ "${1:-}" == "--batch" ]]; then  # 检查是否要求基准版批量测试
    python3 -u src/run.py "$run/data"  # 批量执行预设任务，不打开显示窗口
elif [[ "${1:-}" == "--all" ]]; then  # 检查是否要逐项演示全部基准任务
    python3 -u src/run.py "$run/data" --show  # 执行预设任务并显示过程
elif [[ "${1:-}" == "--listen" ]]; then  # 检查是否从 ROS 话题接收中文指令
    python3 -u src/run.py "$run/data" --show --listen  # 显示过程并等待一条话题消息
else  # 其他情况使用单条指令
    python3 -u src/run.py "$run/data" --show --command "${1:-去找橙子展板}"  # 传入用户指令，未提供时使用默认橙子任务
fi  # 结束前面的条件分支
