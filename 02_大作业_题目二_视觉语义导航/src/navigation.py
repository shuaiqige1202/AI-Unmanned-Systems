"""ROS 2 视觉伺服。控制器只接收类别、仿真相机帧、激光和里程计。"""

import math, time, json, subprocess  # 引入角度运算、计时、数据编码和外部命令工具
from pathlib import Path  # 用路径对象拼接目录和文件名
import rclpy, cv2, numpy as np  # ROS 2 收消息，OpenCV 画框，NumPy 算距离
from rclpy.node import Node  # 引入 ROS 2 节点基类
from rclpy.qos import qos_profile_sensor_data  # 使用适合传感器数据的通信策略
from sensor_msgs.msg import Image, LaserScan  # 相机图像和激光扫描的消息类型
from nav_msgs.msg import Odometry  # 里程计消息提供位置和朝向
from geometry_msgs.msg import Twist  # 速度消息包含直线速度和转动速度
from std_msgs.msg import String  # 用字符串消息传递语义或状态
from cv_bridge import CvBridge  # 把 ROS 图像转成 OpenCV 数组
from ultralytics import YOLO  # 导入目标检测模型接口
from plus import Clearance, select  # 引入让行判断和候选框筛选


def angle(x):  # 把角度换算到正负 π 之间
    return math.atan2(math.sin(x), math.cos(x))  # 用正弦和余弦消除跨越整圈造成的角度跳变


class Robot(Node):  # 让小车控制器具备收发 ROS 消息的能力
    def __init__(self, cfg):  # 创建对象时传入导航配置
        super().__init__("semantic_navigator")  # 注册导航节点名称
        self.cfg = cfg  # 保存阈值和搜索角度，供循环读取
        self.guard = Clearance()  # 创建记住障碍状态的让行器
        self.nearest = math.inf  # 还没有最近障碍距离，用无穷大占位
        self.bridge = CvBridge()  # 建立相机消息转换器
        self.model = YOLO("models/yolov8n.pt")  # 加载本地 YOLOv8n 权重，负责识别物体
        self.model(np.zeros((480, 640, 3), np.uint8), verbose=False)  # 用一张黑图预热，减少首次检测的额外开销
        self.frame = None  # 等待第一张相机图像
        self.yaw = None  # 等待里程计给出初始朝向
        self.distance = math.inf  # 尚无可靠的前向距离
        self.xy = (0, 0)  # 初始化平面位置，随后由里程计更新
        self.stamps = {}  # 分开记录每种传感器最近一次更新的时刻
        self.vel = self.create_publisher(Twist, "/cmd_vel", 10)  # 创建底盘速度发布器，队列深度为 10
        self.events = self.create_publisher(String, "/semantic/status", 10)  # 发布每一轮的导航状态，便于监控
        self.create_subscription(  # 注册传感器回调
            Image, "/camera/image_raw", self.image, qos_profile_sensor_data  # 收到原始相机图像时调用 image
        )  # 结束本次调用或分组
        self.create_subscription(LaserScan, "/scan", self.scan, qos_profile_sensor_data)  # 每次收到雷达扫描就运行 scan
        self.create_subscription(Odometry, "/odom", self.odom, qos_profile_sensor_data)  # 每次收到里程计数据就运行 odom
        self.trace = []  # 清空轨迹，准备保存新记录
        self.draw = None  # 默认不显示画面，由外部指定记录函数

    def image(self, m):  # 接收一帧相机消息
        self.frame = self.bridge.imgmsg_to_cv2(m, "bgr8")  # 转换成每通道八位的蓝绿红图像
        self.stamps["image"] = time.monotonic()  # 记录图像到达时刻，供后面检查是否为新帧

    def scan(self, m):  # 处理一轮激光测距
        angles = m.angle_min + np.arange(len(m.ranges)) * m.angle_increment  # 起始角加上索引乘角度间隔，得到每束激光方向
        ranges = np.asarray(m.ranges)  # 把距离列表转为数组，便于批量筛选
        valid = ranges[  # 筛出用来决定停车的正前方数据
            (np.cos(angles) > math.cos(0.10))  # 只看车头左右各约 5.7 度的窄区
            & (ranges > m.range_min)  # 过滤小于或等于量程下限的读数
            & np.isfinite(ranges)  # 排除无穷大和非数值读数
        ]  # 结束此处的列表或筛选范围
        cone = ranges[  # 另外取较宽区域检查突然闯入的障碍
            (np.cos(angles) > math.cos(0.35))  # 左右各约 20 度，覆盖更宽的前方区域
            & (ranges > m.range_min)  # 过滤小于或等于量程下限的读数
            & np.isfinite(ranges)  # 排除无穷大和非数值读数
        ]  # 结束此处的列表或筛选范围
        self.nearest = float(np.min(cone)) if len(cone) else math.inf  # 宽区取最小值，尽早发现近障碍；无读数时用无穷大
        if self.cfg.get("guard") and self.guard.update(self.nearest):  # 开启防护且判断通道被挡时立即制动
            self.drive()  # 雷达回调立刻发零速度，不等下一轮图像推理
        self.distance = float(np.median(valid)) if len(valid) else math.inf  # 窄区取中位数减少个别异常点影响，无有效数据时不据此前进
        self.stamps["scan"] = time.monotonic()  # 记录本轮雷达更新时间

    def odom(self, m):  # 处理小车自身的位置反馈
        p = m.pose.pose  # 从消息中取出位置与姿态
        self.xy = (p.position.x, p.position.y)  # 只保留地面上的两个坐标
        self.yaw = angle(2 * math.atan2(p.orientation.z, p.orientation.w))  # 按平面运动假设从四元数恢复朝向角
        self.stamps["odom"] = time.monotonic()  # 记录里程计的更新时间

    def pump(self, duration):  # 在指定时间内处理 ROS 消息
        end = time.monotonic() + duration  # 算出本轮接收消息的截止时刻
        while time.monotonic() < end:  # 在截止前重复处理回调
            rclpy.spin_once(self, timeout_sec=0.01)  # 每次最多等 0.01 秒接收一次事件

    def drive(self, v=0.0, w=0.0):  # 控制前进和转向，省略参数时停车
        m = Twist()  # 新建一条速度消息
        m.linear.x = float(v)  # 沿车头方向的速度，单位米每秒
        m.angular.z = float(w)  # 绕竖直轴的角速度，单位弧度每秒
        self.vel.publish(m)  # 把速度发给底盘执行

    def navigate(self, target, timeout=42):  # 执行一条导航任务，默认最多用 42 秒
        start = time.monotonic()  # 用不受系统校时影响的时钟开始计时
        self.trace = []  # 清空轨迹，准备保存新记录
        self.drive()  # 默认线速度和角速度均为零，要求停车
        self.pump(0.2)  # 先接收约 0.2 秒的传感器消息
        if target == "unknown":  # 检查指令是否无法确定目标
            return "rejected"  # 拒绝执行，避免误动
        index = 0  # 从预设的第一个方向开始搜索
        hits = 0  # 连续识别成功的帧数归零
        lost = 0  # 连续看不到目标的帧数归零
        locked = False  # 解除目标锁定，需要重新确认
        still = 0  # 重置停车距离的确认次数
        phase = "SEARCH"  # 进入转向搜索状态
        scanned = 0  # 当前方向已检查的帧数归零
        last_image = last_scan = None  # 分别记住处理过的图像和雷达时间
        try:  # 保护控制过程，确保退出时也能停车
            while time.monotonic() - start < timeout:  # 每轮检查是否超过导航时间上限
                self.pump(0.04)  # 先处理约 40 毫秒的传感器回调
                if (  # 传感器不全或超时时先停车
                    len(self.stamps) < 3  # 图像、雷达、里程计还没全部到齐
                    or time.monotonic() - min(self.stamps.values()) > 0.8  # 最旧的一路超过 0.8 秒未更新也要停车
                ):  # 条件或参数已写完，下面执行缩进部分
                    self.drive()  # 默认线速度和角速度均为零，要求停车
                    hits = still = 0  # 旧的命中和停车计数失效
                    continue  # 跳过本轮剩余操作，进入下一轮
                # 只对新图像推理，避免把重复读取同一帧计作连续命中。
                if self.stamps["image"] == last_image:  # 没有新图像时跳过重复推理
                    continue  # 跳过本轮剩余操作，进入下一轮
                last_image = self.stamps["image"]  # 记住本帧时间，下次据此去重
                if index >= len(self.cfg["headings"]):  # 所有预设方向都已检查
                    return "not_found"  # 报告搜索完毕仍未找到目标
                err = angle(self.cfg["headings"][index] - self.yaw)  # 计算当前搜索方向与车头之间的最短转角
                frame = self.frame.copy()  # 复制图像再画框，保留原始输入
                v = w = 0.0  # 每轮先把速度设为零，满足条件才运动
                score = 0.0  # 未检测到目标时分数为零
                offset = None  # 还不知道目标在图像中偏左还是偏右
                if self.guard.blocked:  # 雷达发现近障碍时，先处理让行，再考虑追踪目标
                    phase = "YIELD"  # 保持零速度等待，不主动绕路
                    hits = still = lost = 0  # 清除让行前的确认记录
                    locked = False  # 解除目标锁定，需要重新确认
                    scanned = 0  # 当前方向已检查的帧数归零
                elif not locked and abs(err) > 0.048:  # 未锁定且偏差超过约 2.75 度时先转向
                    phase = "SEARCH"  # 进入转向搜索状态
                    w = np.clip(2.8 * err, -0.80, 0.80)  # 偏差越大转得越快，上限为每秒 0.8 弧度
                else:  # 已转到搜索方向或锁定目标，开始看相机画面
                    r = self.model(  # 调用 YOLO 检测当前画面
                        frame, conf=self.cfg["threshold"], verbose=False, device="cpu"  # 使用配置的置信度阈值，在 CPU 上推理
                    )[0]  # 只取单张输入图像的检测结果
                    boxes = select(r, target)  # 按目标类别和桌面条件过滤检测框
                    if boxes:  # 有符合指令的候选时才继续
                        b, item, score = max(boxes, key=lambda pair: pair[2])  # 取分数最高的候选，拆出导航框、关联物和分数
                        if item is not None:  # 有配对物体时额外标出它
                            l, t, u, d = map(int, item.xyxy[0])  # 读取桌上物体框的左上角和右下角
                            cv2.rectangle(frame, (l, t), (u, d), (20, 170, 255), 2)  # 用橙色框标出桌上的物体
                        x, y, X, Y = map(int, b.xyxy[0])  # 取用于转向的目标框四个像素坐标
                        offset = ((x + X) / 2 - 320) / 320  # 画宽 640，中心是 320，正值代表目标偏右
                        cv2.rectangle(frame, (x, y), (X, Y), (40, 235, 190), 2)  # 画出导航目标框，桌面任务框住桌子
                        cv2.putText(  # 在图像上叠加文字
                            frame,  # 传入当前相机画面
                            f"{target}  {score:.2f}",  # 显示类别和两位小数的置信度
                            (x, max(20, y - 6)),  # 标签放在框上方，避免超出画面顶部
                            0,  # 选择 OpenCV 内置的 Hershey Simplex 字体
                            0.55,  # 设定文字大小
                            (40, 235, 190),  # 用蓝绿红三个分量指定文字颜色
                            2,  # 文字笔画宽两像素
                        )  # 结束本次调用或分组
                        hits += 1  # 新的一帧再次看到目标，累计一次
                        lost = 0  # 连续看不到目标的帧数归零
                        phase = "VERIFY"  # 核实检测结果，暂不直接前进
                        if hits >= self.cfg["confirm"]:  # 默认连续三帧确认，减少单帧误检引发的误动
                            locked = True  # 确认目标，允许后续接近
                        if locked:  # 只对已确认的目标控制前进
                            phase = "APPROACH"  # 进入靠近目标的状态
                            w = np.clip(-0.45 * offset, -0.23, 0.23)  # 目标偏右就向右转，限制纠偏速度以减小摆动
                            if self.distance <= self.cfg["stop_range"]:  # 比较雷达中位距离与停车阈值 1.22 米，留出相机仍能辨认目标的距离
                                if self.stamps["scan"] != last_scan:  # 一次雷达更新只能作为一次证据
                                    still += 1  # 累加一次有效的近距离确认
                                    last_scan = self.stamps["scan"]  # 记住已计数的雷达更新时间
                                w = 0.0  # 停车时也停止转向
                                phase = "STOP"  # 进入停车确认状态，等待足够多的新读数
                            elif math.isfinite(self.distance):  # 尚未到停车点且有有效距离时才前进
                                v = min(  # 为前进速度设置上限
                                    0.20,  # 最高速度每秒 0.20 米
                                    max(  # 避免给出过小的前进速度
                                        0.065,  # 前进时最低每秒 0.065 米
                                        0.6 * (self.distance - self.cfg["stop_range"]),  # 剩余距离乘 0.6，越接近停车点越慢
                                    ),  # 将计算结果作为当前字段或参数
                                )  # 把前进速度限制在每秒 0.065 至 0.20 米
                                still = 0  # 重置停车距离的确认次数
                            else:  # 雷达没有有效的前向距离，本轮禁止前进
                                still = 0  # 重置停车距离的确认次数
                                w = np.clip(1.4 * err, -0.25, 0.25)  # 没有有效距离时只缓慢转向，不前进
                    else:  # 没有符合指令的框，本轮不再前进
                        hits = 0  # 连续识别成功的帧数归零
                        lost += 1  # 连续失检次数增加一次
                        still = 0  # 重置停车距离的确认次数
                        phase = "VERIFY"  # 核实检测结果，暂不直接前进
                        if locked and lost >= 8:  # 曾经锁定但连续八帧看不到目标
                            return "lost"  # 报告跟踪丢失，退出导航
                    if not locked:  # 还没确认目标就继续计算搜索帧数
                        scanned += 1  # 在当前搜索方向累计一帧
                        if scanned >= 9:  # 看满九帧仍未锁定就换方向
                            index += 1  # 切换到下一个预设搜索方向
                            scanned = hits = lost = 0  # 换方向后重新统计，避免把两处的结果混在一起
                self.drive(v, w)  # 实际发出这一轮决定的前进和转向速度
                row = dict(  # 将本轮的传感器、状态和控制指令记在一起
                    t=round(time.monotonic() - start, 3),  # 记录导航开始后经过的秒数
                    state=phase,  # 保存当前控制阶段
                    nearest=(  # 记录宽扇区内最近的距离
                        round(self.nearest, 3) if math.isfinite(self.nearest) else None  # 有效值保留三位小数，无有效值记为空
                    ),  # 将计算结果作为当前字段或参数
                    target=target,  # 记录本次跟踪的语义目标
                    confidence=round(score, 3),  # 记录候选检测分数
                    x=round(self.xy[0], 3),  # 保存里程计横坐标，单位米
                    y=round(self.xy[1], 3),  # 保存里程计纵坐标，单位米
                    yaw=round(self.yaw, 3),  # 保存当前航向角，单位弧度
                    range_m=(  # 保存用于决定停车的前向距离
                        round(self.distance, 3)  # 距离保留到千分之一米
                        if math.isfinite(self.distance)  # 只有数值有限才写入距离
                        else None  # 无有效测距时写入空值
                    ),  # 将计算结果作为当前字段或参数
                    v=round(float(v), 3),  # 记录本轮发出的线速度
                    w=round(float(w), 3),  # 记录本轮发出的角速度
                )  # 结束本次调用或分组
                self.trace.append(row)  # 将当前状态加入完整轨迹
                self.events.publish(String(data=json.dumps(row)))  # 把记录编码成 JSON 发到状态话题
                if self.draw:  # 检查外部是否提供了画面处理函数
                    self.draw(frame, row)  # 把画面和状态交给演示或记录程序
                if still >= 3:  # 至少三次新的雷达读数确认，降低单次测距波动造成的误停
                    return "arrived"  # 控制器报告到达，最终正确性另行评分
            return "timeout"  # 在规定时间内未完成任务
        finally:  # 无论返回还是报错，都执行最后的停车操作
            self.drive()  # 默认线速度和角速度均为零，要求停车
            self.pump(0.25)  # 继续处理消息约四分之一秒后再发一次停车指令
            self.drive()  # 默认线速度和角速度均为零，要求停车
