# 题目二　视觉语义导航增强版

[课程技术报告 PDF](课程技术报告.pdf) · [Word 源稿](课程技术报告.docx) · [演示视频](视觉语义导航演示.mp4) · [开题方案](开题方案.docx)

第六章报告桌面关系、停车让行和语音实验。仿真任务通过 ROS 2 运行。阅读报告和观看视频无需安装软件依赖。复现实验请先完成下方“依赖和移植”的安装步骤，再执行 `bash 导航控制台.sh`。可以从预设按钮选择目标，也可输入文字或点击“语音导航”说出目的地。首次运行需要联网获取 Qwen 权重，下载完成后会校验文件。

## 增强场景（与基准展厅分开）

Ubuntu 22.04 x86_64、Python 3.10 及下文 ROS 2 环境，另需 ffmpeg 和 PulseAudio（录音）。Vosk 0.3.45 安装在下方虚拟环境中，中文模型在 models/vosk-model-small-cn-0.22。仅供仿真，不接真实底盘。解压后在本目录执行，单次演示显示相机，批量实验写入终端提示的临时目录。

```bash
bash 增强演示.sh "去有水瓶的桌子旁"
bash 增强演示.sh "去放着橙子的桌子旁"
bash 增强演示.sh --voice config/voice/1.wav
bash 增强演示.sh --voice
bash 增强演示.sh --batch
python3 src/check_plus.py
python3 src/voice_test.py
```

无文件的 --voice 从默认麦克风收音五秒，不写入音频文件。桌面请求用增强场景，小狗和公交车类普通请求可用基准场景。现场麦克风未测试。语音编号 0–5 为同一 Piper 中文音色合成，完整转写见 results/plus/voice.jsonl。仅第 1 号音频贯通语音到停车，另外五条只测意图。逐字吻合 2/6，语境纠正后意图正确 5/6。第 2 号橙子请求误拒。未用真实说话人验证，不能据此报告真人识别率。

批量测试序号 1、2 是文字桌面任务，3 是合成水瓶录音，4、6、7 是横穿实验，5 是否定请求。批次含三个不同横移间隔，第四项开始后只找水瓶，因此正前方地面水瓶也可选。横穿方块通过 gz model 分步移动，控制器只用激光作出让行判断。单项指令不会触发横穿，复现让行请运行 --batch。检查新批次时把终端输出的 data 目录作为参数传给 src/check_plus.py。该检查以七条预设任务和固定摆放为准。

src/plus.py 实现语言约束、桌框关联和让行状态。config/tables 是使用图像生成工具制作的三张贴图。绿框是桌，橙框是关联物体。增强场景用检测阈值 0.18，基准场景仍为 0.28。桌面关系判据只对正视图做几何近似。方块过近时发送零速度，连续三次检测到通道恢复后重新搜索，不执行绕行。没有实车、三维支撑关系或任意未知环境测试。增强任务与基准结果不能合并计算。录音与轨迹见 results/plus，模型来源 https://alphacephei.com/vosk/models/vosk-model-small-cn-0.22.zip 。项目代码与报告编写使用 AI 辅助。

## 基准场景


说“去找小狗的照片”，仿真车先转向搜索，再依据目标框和激光反馈接近并停车。先看 [4 分 44 秒演示](视觉语义导航演示.mp4)，再看 [个人技术报告](课程技术报告.docx) 和 [开题方案](开题方案.docx)。视频使用实际仿真相机帧与轨迹同步回放，带中文字幕，无配音。轮间复位及部分模型等待时间已剪去，计时以日志为准。

## 最终版验收

最终实测见 [逐条结果](results/final/runs.jsonl) 和 [故障记录](results/final/stress/stress.jsonl)。15 条预设指令全部正确，12 次有目标任务全部通过位姿与停车检查，平均 10.728 秒，中位数 10.039 秒，另 3 条未误到达。最终版另拟新句 14/15，误拒“带路去看狗狗图片”。基准场景是固定候选方位的单目标展板导航，输入为文字，不含语音识别、任意关系推理和动态避障。

在本目录执行以下命令。第一行只需要 Python 标准库。三条语言测试命令依次运行原版新措辞、最终版回归和冻结后的另拟新句。

```bash
python3 src/audit.py
python3 src/holdout.py
python3 src/regression.py
python3 src/fresh.py
bash 启动演示.sh --batch
bash 启动演示.sh --stress
```

视频前 3 分 26 秒、时延图和下文原始数据表对应首轮版本。results/replay 是同版复跑，results/final 是更新后的完整批次。最终版增加词形归一化和否定、多目标检查。每次确认需要新的图像回调，连续停车还需要新的激光回调。results/before_alias.jsonl 记录补充巴士别名前的结果，复现时将 src/regression.py 中的导入改为 from intent_v2 import Parser。历史代码为 intent_v1.py 和 navigation_v1.py，默认入口只使用最终版。压力试验的两种确认次数各测三次，三种输入各屏蔽一次，最终九次在同一进程中完成。

## 在课程电脑上复现

解压到本地可写目录，进入含本文件的目录。在 Ubuntu 桌面终端中任选一行运行。默认使用本机 CPU，无须 API 密钥。只用于 Gazebo 仿真，请勿接入真实底盘。运行前确保 ROS 域 93 与本机 Gazebo 端口 11493 未被其他项目使用。

```bash
bash 启动演示.sh
bash 启动演示.sh "请到小狗展板前"
bash 启动演示.sh "请带我去水瓶展板"
bash 启动演示.sh --all
bash 启动演示.sh --stress
```

默认搜索橙子。启动脚本加载 ROS 2、生成展厅、启动 gzserver 并生成 Waffle Pi。首次启动要等待模型加载。看终端首行输出的 /tmp/semantic_nav_随机串 目录。普通运行会显示相机窗口，结束约 2.5 秒后自动关闭，data/ 下保存本轮 runs.jsonl、逐帧 JPG 和轨迹。--all 重置起点后跑 15 条指令。--stress 不弹窗，交替测试锁定次数并中断三种输入，输出到 stress/。按 Ctrl+C 可结束本轮仿真。原始实验数据保留在 results/，新运行不会覆盖它。

若需从话题下发，先运行 `bash 启动演示.sh --listen`，等终端显示等待消息后，在同目录第二终端执行下列命令。每次启动只接受一个任务。

```bash
source /opt/ros/humble/setup.bash
export ROS_DOMAIN_ID=93 FASTRTPS_DEFAULT_PROFILES_FILE="$PWD/config/peers.xml"
ros2 topic pub --once /semantic/command std_msgs/msg/String "{data: '请驶向巴士图片'}"
```

## 依赖和移植

实测平台为 Ubuntu 22.04、x86_64、Python 3.10、ROS 2 Humble、Gazebo Classic 11。需要图形桌面和可用的 OpenGL 软件渲染。课程机已具备环境。其他机器先按[课程仓库](https://gitee.com/kuangyucong/ai-unmanned-systems-course)完成 Humble 桌面环境配置，再补齐依赖。本地包提供 YOLO 权重、三张纹理图、地面和太阳模型。如缺失语言模型，启动脚本会从 Qwen 官方仓库下载约 469 MiB 的 GGUF 并校验哈希。提交目录不重复存放该权重。安装依赖可能需要联网。

```bash
sudo apt install ros-humble-gazebo-ros-pkgs ros-humble-turtlebot3-gazebo ros-humble-cv-bridge ros-humble-ros2bag ros-humble-rosbag2-storage-default-plugins python3-opencv python3-numpy python3-pip python3-venv python3-tk python3-pil.imagetk curl ffmpeg cmake build-essential
python3 -m venv --system-site-packages .venv
source .venv/bin/activate
python3 -m pip install "numpy<2" "opencv-python<4.12" ultralytics==8.4.178 torch==2.14.1 torchvision==0.29.1 pillow jinja2 typing-extensions vosk==0.3.45 llama-cpp-python==0.3.16
bash 准备模型.sh
bash 启动演示.sh "去找小狗的照片"
```

脚本优先使用系统 cv2、numpy 以兼容 cv_bridge。每次新开终端后请在大作业目录执行 `source .venv/bin/activate`。若等不到相机，查看临时目录的 launch.log 与 world/sim.log，检查 Gazebo 端口、模型路径和显示环境。未在另一台全新机器验证安装。

## 原始批次与视频数据复核

```bash
python3 src/score.py results/runs.jsonl
python3 src/check.py
python3 src/holdout.py
```

前两行只需要 Python 标准库。第三行需先运行 bash 准备模型.sh。第一行也可替换成新批次 data/runs.jsonl 路径。自定义指令没有人工预期标签，不参与评分。第三行重跑原版语言模型。将 holdout.py 换成 intent.py 或 baseline.py 可重跑调试集与初版对照。

|样本|实测|口径|
|---|---|---|
|新措辞|13/15，86.7%|逐条比较 truth 与 pred，仅测理解|
|调试集|15/15|含三条边界输入，与新措辞分开|
|正确到达|12/12|每类 4 次，固定布局及起点|
|端到端时延|均值 12.358 秒，中位数 10.6345 秒|从解析开始计至导航返回，保留第 09 次长耗时|
|缺席和不支持的目标|0/3 误到达|水瓶搜索无果，自行车和先别动均拒识|

导航成功须到达状态、车距正确展板中心小于 1.35 米、航向偏差小于 0.46 弧度并离起点超过 0.60 米。Gazebo 真值只用于起点检查和事后评分。候选方向按相同顺序搜索。照片目标、无障碍布局和固定起点限制了外推能力。未实现任意房间建图、复杂空间关系推理或 Nav2 全局避障。

## 文件与接口

- src/world.py 和 sim.sh 生成展板碰撞体和材质，启动课程同款 Waffle Pi。config/tasks.json 集中设置搜索角度（弧度）、检测阈值、停车距离（米）、锁定次数和标注指令。
- src/intent.py 负责中文归一化、少样本提示和约束解码。src/baseline.py 是英文标签初版。src/holdout.py 保留新措辞测试。
- src/navigation.py 订阅 /camera/image_raw、/scan、/odom，按类别筛框并发布 /cmd_vel 和 /semantic/status。状态消息为 JSON，含时间、状态、置信度、位姿、距离及速度。src/run.py 组织任务，发布 /semantic/goal 并记录真值。
- results/01 至 15 提供 trace.json 和有画面任务的 final.jpg。拒识时轨迹为空。src/stress.py 对应 results/stress，试次 8、9 在首批进程中断后用 --stress 8 补跑。对照试验固定目标为 dog，时间不含语言推理。
- results/telemetry 是对照期间约 24 秒的 ROS 2 片段，含状态、里程计和激光，不含相机及速度指令。回放可检查状态变化，不能据此重新运行图像检测。可在另一终端设置同一 ROS 域后运行 ros2 topic echo /semantic/status。
- docs/ 含架构图与 DOT 源码、时延图、停车帧。

```bash
source /opt/ros/humble/setup.bash
export ROS_DOMAIN_ID=94
ros2 bag info results/telemetry
ros2 bag play results/telemetry
```

## 课程与素材来源

沿用课程 Lab 10、12、14 方向 B 的 ROS 2 话题和仿真平台，使用独立 Python 节点扩展。模型和素材的授权以各上游项目为准。

- [Qwen2.5-0.5B-Instruct GGUF](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF) 采用 Q4_K_M。[llama-cpp-python](https://github.com/abetlen/llama-cpp-python) 本地推理。
- [Ultralytics YOLOv8n](https://github.com/ultralytics/ultralytics) 使用课程实验权重，公交车来自其 assets/bus.jpg。[狗照片](https://raw.githubusercontent.com/pytorch/hub/master/images/dog.jpg) 与 [水果照片](https://raw.githubusercontent.com/opencv/opencv/4.x/samples/data/fruits.jpg) 作为展板材质。
- [TurtleBot3 仿真模型](https://github.com/ROBOTIS-GIT/turtlebot3_simulations) 由 ROS 包提供。[Gazebo 基础模型](https://github.com/osrf/gazebo_models) 取自本机模型缓存。

## 结果复核

在大作业目录运行 `python3 src/audit.py` 和 `python3 src/check_plus.py`，分别复核基础实验和增强实验。运行 `python3 src/analysis30.py` 复算阶段耗时。增强任务保存逐步轨迹，完整的逐帧图像可通过批量实验重新生成。报告附录列出各批次的原始记录。
