# Lab 15　园区巡检系统评估与复现

[技术报告与图表](../技术报告.html) · [配对实验](分组结果.csv) · [时间戳及检测中断](faults/windows.csv) · [定位偏差恢复](faults/重定位.csv)

## 在课程电脑复现

使用 Ubuntu 22.04、ROS 2 Humble、Gazebo Classic 11 和图形会话。保留两个作业目录的相对位置，以便从题目二的 config/gazebo 读取地面和光源。若仅复制平时作业，请预先在 ~/.gazebo/models 下安装 ground_plane 和 sun。仿真使用 ROS 域 97 和端口 11497，同一时间仅开一份。以下命令均从平时作业目录执行。

1. 核对课程环境。缺少包时先按[环境说明](../README.txt)配置。需要 Python 3.10、系统 OpenCV、NumPy、PyYAML、matplotlib、FFmpeg、Poppler 和 py_trees 2.6.0。没有图形会话时需要额外安装 xvfb 和 xauth，本文测试使用图形会话。
```bash
source /opt/ros/humble/setup.bash
for pkg in nav2_bringup nav2_simple_commander turtlebot3_gazebo gazebo_ros cv_bridge vision_msgs rosbag2_py; do ros2 pkg prefix "$pkg" || break; done
python3 -c 'import py_trees'
```
2. 重算相机记录、亮度与六轮消融数据。脚本使用临时副本，不修改留存样本。应输出“两组均到达 9/9”，日志中分别记作 full 9 arrived 与 ablated 9 arrived。两组上报数应为 3 与 17。
```bash
bash 复算指标.sh
```
3. 新开一轮仿真，核对两处巡逻点和返航点。程序自动创建临时目录和独立 HOME，只复制源码、配置和必要依赖，不把旧的任务结果送入控制器。运行结束后检查打印的目录下 mission/goals.csv、mission/events.jsonl 与 evidence/index.csv。三条结果均须为 arrived，最后事件须为 DONE，且恰好上报一次、归档一张可读图像。
```bash
bash labs/Lab11-16/lab15/独立复现.sh
```

## 2026 年 12 月 22 日提交副本测试

|环境|三段仿真耗时（秒）|到达|上报 / 合并|时间戳过滤|墙钟用时|
|---|---|---|---|---|---|
|[本机隔离目录](提交副本复现/第一轮/运行摘要.txt)，使用已有场景缓存|4.6、7.9、9.0|3/3|1 / 5|45|41 秒|
|[完整副本](提交副本复现/第二轮/运行摘要.txt)，空 HOME，从提交目录加载场景|4.5、7.6、8.9|3/3|1 / 5|0|41 秒|

墙钟用时从启动独立脚本至结果归档，包含准备工作副本、启动仿真和退出清理，不包含安装系统依赖。两轮结果均在同一台电脑测得，未由另一位同学计时。第一轮有 45 条消息因时间偏差超出允许范围被过滤，未计为有效检测。两轮均成功保存一张图像。各轮目录保留原始事件、航点、归档索引和图片。

[指标复算](提交副本复现/复算输出.txt)单独用时 11.55 秒。开启空间合并时三段耗时之和为 25.03 ± 2.25 秒，关闭时为 38.33 ± 2.45 秒（每组三轮，均值 ± 样本标准差）。新增复现轮次未混入该统计。
