# 人工智能系统设计 · 无人系统平时作业

本目录收录 Lab 01–16。[逐项核查记录](验收说明.txt)列出了实测结果、实验方式和课堂待确认项。实验采用 ROS 2 Humble、Gazebo Classic 和 TurtleBot3 Waffle Pi。课程资料来自 [AI Unmanned Systems Course](https://gitee.com/kuangyucong/ai-unmanned-systems-course)，保留[原课程许可](labs/课程许可证.txt)。代码整理和仿真测试使用了 AI 辅助。

下载并解压后，用浏览器打开 [Lab 01–10 实验报告](labs/Lab01-10/实验报告.html) 和 [Lab 11–16 园区巡检报告](labs/Lab11-16/技术报告.html)。GitHub 网页可直接浏览下表中的源码、图片和数据。

| 单元 | 主题与主要证据 |
|---|---|
| [01](labs/Lab01-10/实验01) | 环境编译、Gazebo 与 RViz、话题列表 |
| [02](labs/Lab01-10/实验02) | 发布订阅、加法服务、[动作反馈与成功状态](labs/Lab01-10/实验02/动作反馈.png) |
| [03](labs/Lab01-10/实验03) | 键盘遥控录像与 TF 树 |
| [04](labs/Lab01-10/实验04) | TF 广播与监听、三圈里程计漂移、滤波对比 |
| [05](labs/Lab01-10/实验05) | 原地图、三圈在线建图和[双圈对照](labs/Lab01-10/实验05/双圈/overlap.png) |
| [06](labs/Lab01-10/实验06) | AMCL 五点误差、粒子上限对照、重定位 |
| [07](labs/Lab01-10/实验07) | 四个航点、巡航录像、命令行导航反馈、[RViz 到达画面](labs/Lab01-10/实验07/RViz/success.png) |
| [08](labs/Lab01-10/实验08) | 两套速度参数、六轮数据和[结果表](labs/Lab01-10/实验08/汇总.csv) |
| [09](labs/Lab01-10/实验09) | HSV 分割、[实时标定](labs/Lab01-10/实验09/实时标定/live.yaml) 40 组，RMS 0.8426 px；另有[实拍标定](labs/Lab01-10/实验09/实拍相机.yaml)，11 个视角，RMS 1.498 px，另附 [ROS 回放限制](labs/Lab01-10/实验09/ROS/说明.txt) |
| [10](labs/Lab01-10/实验10) | YOLOv8n、YOLOv8s 与三个阈值的结果 |
| [11](labs/Lab11-16/lab11) | 30 秒 ROS 图像记录、跟踪编号、误检治理及复测 |
| [12](labs/Lab11-16/lab12) | 巡检状态机、上报截图、[配置](labs/Lab11-16/config/patrol.yaml) |
| [13](labs/Lab11-16/lab13) | M1 开题、[行为树](labs/Lab11-16/src/bt_park.py)、结构图及录屏 |
| [14](labs/Lab11-16/lab14) | M2 巡检闭环、图像归档、架构图及[演示录像](labs/Lab11-16/lab16/巡检实录.mp4) |
| [15](labs/Lab11-16/lab15) | M3 三组配对测试、三类故障和[复现步骤与证据](labs/Lab11-16/lab15/README.md) |
| [16](labs/Lab11-16/lab16) | [答辩彩排](labs/Lab11-16/lab16/答辩彩排.mp4)、[个人反思](labs/Lab11-16/lab16/个人反思.txt) |

## 运行与核查

- [Lab 01–10 操作说明](labs/Lab01-10/复现实验.txt) 和 [Lab 11–16 操作说明](labs/Lab11-16/README.txt) 包含分项命令。复跑建议使用副本，部分脚本会重新写入结果。
- 在课程机运行 `bash labs/Lab11-16/一键演示.sh --headless` 可在无 Gazebo 客户端窗口的条件下复跑巡检。限仿真环境。
- 实拍标定使用 11 张照片的 594 个角点。为保护浏览器地址，仓库省略第 4、10 张原图及对应标注图，保留所有实测角点。进入 Lab 09 后用 `PYTHONNOUSERSITE=1 python3 calibrate.py --use-recorded` 复算。
- 要回放 Lab 11，先在 Lab11-16 目录执行 `gzip -dk lab11/camera_bag/camera_bag_0.db3.gz`。保留 gzip 压缩文件即可在普通 Git 仓库中传输。
- 在平时作业目录执行 `PYTHONNOUSERSITE=1 python3 verify.py` 检查材料。需要 Python 3.10、NumPy、PyYAML、OpenCV、FFmpeg、Poppler。



实验结果与课堂验收分开记录。教师确认、现场答辩、同伴互评不由程序代填。

## 复算与课堂演示

在已安装课程依赖的 Ubuntu 22.04 与 ROS 2 Humble 环境中，于平时作业目录执行 `bash 复算指标.sh`。脚本先运行离线检查，再把相机记录和分析程序复制到临时目录，解压 142 帧数据，重新执行检测和跟踪，比较逐帧结果，并从六轮日志重新统计航点耗时与样本标准差。CPU 处理时间随机器变化，不作为匹配条件。补充依赖包括 matplotlib、cv_bridge、vision_msgs 和 rosbag2_py。实际仿真另见 [启动说明](labs/Lab11-16/README.txt)。

[课程评分标准](https://gitee.com/kuangyucong/ai-unmanned-systems-course/blob/master/grading/评分标准.md)中的 M1 要求教师确认量化指标。M2 的巡逻、识别和上报见[巡检实录](labs/Lab11-16/lab16/巡检实录.mp4)，扩展的记录见[现场归档](labs/Lab11-16/lab14/evidence)。课程仓库不提供个人成绩证明。

Lab 15 另含[纯导航基线](labs/Lab11-16/lab15/eval_baseline.md)、[恢复过程](labs/Lab11-16/lab15/基线恢复日志.txt)和[亮度评测](labs/Lab11-16/lab15/亮度评测.csv)。Lab 16 保留 3 分 22 秒原始演示和独立的 8 分 30 秒合成语音彩排。
