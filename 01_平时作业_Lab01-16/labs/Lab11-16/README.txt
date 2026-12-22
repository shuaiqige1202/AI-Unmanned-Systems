平时作业 · Lab 11–16 · 园区巡检
直接打开「技术报告.html」可以播放视频并查看指标。视频为 H.264、无声、中文字幕。完整解压后使用相对链接。

一键演示
在本机 Ubuntu 22.04 的本目录执行 bash 一键演示.sh。脚本使用 ROS 2 Humble、Gazebo Classic、TurtleBot3 Waffle Pi、Nav2、cv_bridge、vision_msgs、rosbag2_py、系统 OpenCV 和 py_trees 2.6.0。运行时采用独立 ROS 域 97 和 Gazebo 端口 11497，同一时刻只运行一份。无界面复跑使用 bash 一键演示.sh --headless，需提前具备 Gazebo 的 sun 和 ground_plane 模型。视觉阈值保存在 config/vision.yaml。程序会启动场景，添加色标，初始化定位，运行行为树并归档现场图片。结束后终端显示三条结果，临时目录 /tmp/park_run_随机串 中有本轮 mission、evidence 和启动日志。
本机用户版 NumPy 与 cv_bridge 存在兼容问题。脚本选用系统 Python 依赖，并单独加载 py_trees。配置在 config/patrol.yaml，修改坐标无需重新编译。FSM 的入口为 src/patrol_system.py，行为树入口为 src/bt_park.py，可更换一键演示脚本中的 controller 参数。
相机与决策由不同进程运行。station 是仿真色牌，检测消息的 score=1 仅表示满足颜色条件。图像主机和仿真时间戳可能存在偏差，录像右侧状态显示为接收时刻的快照。

回放与复算（在本目录打开终端）
source /opt/ros/humble/setup.bash
export PYTHONNOUSERSITE=1
gzip -dkf lab11/camera_bag/camera_bag_0.db3.gz
ros2 bag info lab11/camera_bag
ROS_DOMAIN_ID=98 ros2 bag play lab11/camera_bag --clock
python3 src/evaluate_bag.py
python3 src/summary.py

evaluate_bag.py 直接读取 bag 和场景标注，无需同时启动播放器。复算会更新指标文件，处理时延随主机负载变化。summary.py 汇总 lab15 的六轮记录。原始目标和事件保存在每轮的 goals.csv 和 events.jsonl。重新采集、对照或注入故障时使用空白工作副本，避免已有目录冲突。
src/record_sequence.py 采集运动相机图像，需先生成 station 与 distractor。src/compare.sh 在已有仿真、定位、检测和跟踪节点下交替运行两种配置。src/fault_probe.py 启动隔离的检测器和跟踪器，回拨消息时间并暂停检测进程。src/relocalize_fault.py 在同一仿真中测试位置偏差。以上脚本都应在包根目录、与场景相同的 ROS 域中运行。src/recorder.py 从实时话题生成录像，最终演示另加中文解说字幕。

资料来源
课程仓库 https://gitee.com/kuangyucong/ai-unmanned-systems-course
延续课程的园区巡检案例。Lab 14 使用深化主线方向。Lab 9 的实拍标定在同级 Lab01-10/实验09 内。

Lab 15 新增复现实验
在本目录执行 bash 一键演示.sh --headless --baseline。脚本单独运行课程原版 src/eval_park_patrol.py，采用 config/baseline.yaml 三元组，和行为树使用相同的两点及返航点。三轮连续执行，系统时钟计时，报告位于终端提示的本次临时目录中。导航启动前须确保无人使用相同的 ROS 域和 Gazebo 端口。导航时延随主机负载及恢复行为而变。原始脚本来源为课程仓库 tools/eval_park_patrol.py，授权见上级课程许可证。
按上文解压相机记录并加载 ROS 环境后，python3 src/brightness.py 可在工作副本上重算六档亮度。原件需保留时，直接在仓库根目录运行 bash 复算指标.sh，它在临时目录重算并校验。亮度数据不代表真实场景改变照明后的结果。

Lab 16 使用说明
课堂可先播放 lab16/巡检实录.mp4（3 分 22 秒，中文字幕）。lab16/答辩彩排.mp4 是独立的 8 分 30 秒中文合成语音辅助讲解，包含上述完整录屏、设计取舍、两道预设问题和失败案例。语音由本地 Piper zh_CN-huayan-medium 合成，不含本人录音，模型没有打包。
实验材料按平时作业的园区巡检路线整理。课堂互评尚无实际记录。个人反思按本人提供的相机标定体会整理。

运行前检查
--headless 关闭 Gazebo 客户端窗口，仿真相机仍需可用的显示服务。无桌面时可安装 xvfb 和 xauth，脚本检测不到 DISPLAY 时将尝试使用 xvfb-run。测试环境使用 Ubuntu 图形会话，虚拟显示分支尚未实测。若相机未发布图像，脚本将在进入巡逻前中止。结束时同时核查上报、三个航点和图像文件。新环境应先用 ros2 pkg prefix 检查 nav2_bringup、turtlebot3_gazebo、gazebo_ros、nav2_simple_commander、cv_bridge、vision_msgs 与 rosbag2_py，再用 python3 -c 'import py_trees' 检查行为树依赖。
