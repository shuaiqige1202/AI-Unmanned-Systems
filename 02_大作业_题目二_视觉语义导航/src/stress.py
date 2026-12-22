"""模型输出固定为 dog。只改变确认次数，或在前进时切断一种输入。"""

import json, math, sys, time  # 引入结果编码、数学、参数和计时工具
from pathlib import Path  # 用路径对象拼接目录和文件名
import rclpy  # 导入 ROS 2 的 Python 接口
from run import reset, truth  # 复用基准实验的复位和终点测量方法
from navigation import Robot, angle  # 引入小车控制器和角度归一化函数


class Probe(Robot):  # 继承控制器，专门测试传感器中断
    fault = ""  # 初始不屏蔽任何传感器
    cut = 0  # 用零表示尚未开始中断

    def drop(self, name):  # 判断此刻是否应丢弃指定消息
        return self.fault == name and 0 < time.monotonic() - self.cut < 1.65  # 仅在选中的传感器中断后 1.65 秒内丢弃消息

    def image(self, m):  # 接收一帧相机消息
        if not self.drop("image"):  # 图像未被屏蔽才交给父类
            super().image(m)  # 复用正常的图像处理

    def odom(self, m):  # 处理小车自身的位置反馈
        if not self.drop("odom"):  # 里程计未被屏蔽才更新
            super().odom(m)  # 复用正常的位置处理

    def scan(self, m):  # 处理一轮激光测距
        if not self.drop("scan"):  # 雷达未被屏蔽才接收
            super().scan(m)  # 复用正常的雷达处理

    def drive(self, v=0.0, w=0.0):  # 控制前进和转向，省略参数时停车
        super().drive(v, w)  # 仍按原控制方法发出速度
        if self.fault and v > 0 and not self.cut:  # 故障实验中首次前进时启动中断
            self.cut = time.monotonic()  # 记录模拟故障开始时刻
        if (  # 检查是否在故障期间首次发出停车命令
            self.cut  # 已经触发过中断
            and not v  # 线速度必须为零
            and not w  # 角速度也必须为零
            and self.drop(self.fault)  # 停车指令出现在模拟中断期内
            and self.brake is None  # 只记录第一次停车
        ):  # 条件或参数已写完，下面执行缩进部分
            self.brake = round(time.monotonic() - self.cut, 3)  # 计算故障开始至发出零速度的时间，不等同于物理刹停时间


out = Path(sys.argv[1])  # 第一个参数指定结果目录
out.mkdir(exist_ok=False)  # 新建目录，已有同名目录则报错
rclpy.init()  # 初始化 ROS 2 通信
robot = Probe(json.load(open("config/tasks.json")))  # 用正常配置创建可模拟故障的小车
with (out / "stress.jsonl").open("w") as f:  # 写入压力测试的逐次结果
    for i, (confirm, fault) in enumerate(  # 逐次指定确认帧数和要中断的输入
        [(3, ""), (1, "")] * 3 + [(3, k) for k in ["image", "scan", "odom"]], 1  # 先对比三帧和一帧，再分别中断相机、雷达、里程计
    ):  # 条件或参数已写完，下面执行缩进部分
        if i < int(sys.argv[2] if len(sys.argv) > 2 else 1):  # 支持跳过指定编号之前的实验
            continue  # 跳过本轮剩余操作，进入下一轮
        robot.fault = ""  # 先关掉上一轮故障再复位
        robot.cut = 0  # 清除上一轮中断时间
        reset(robot)  # 每轮实验前返回起点
        robot.cfg["confirm"] = confirm  # 指定连续几帧命中才允许前进
        robot.fault = fault  # 选择本次要模拟中断的传感器
        robot.brake = None  # 清空上次的制动反应时间
        t = time.monotonic()  # 开始计时
        state = robot.navigate("dog")  # 固定为狗展板，隔离语言分类差异
        elapsed = round(time.monotonic() - t, 3)  # 计算导航秒数并保留三位小数
        x, y, *_, yaw = truth()  # 从仿真读终点和朝向，忽略其余姿态量
        ok = (  # 用下方标准评定本次任务
            state == "arrived"  # 要求控制器最终报告到达
            and math.hypot(x - 2 * math.cos(1.25), y - 2 * math.sin(1.25)) < 1.35  # 核对终点离狗展板的距离
            and abs(angle(yaw - 1.25)) < 0.46  # 核对车头是否朝向狗展板
            and math.hypot(x, y) > 0.6  # 终点离起点超过 0.6 米，排除原地误报
        )  # 结束本次调用或分组
        row = dict(  # 将本次数据整理为一条结构化记录
            trial=i,  # 保存试验序号
            confirm=confirm,  # 保存要求的连续确认帧数
            fault=fault,  # 记录中断的是哪一路输入
            stop_s=robot.brake,  # 记录发出停车指令的延迟
            nav_s=elapsed,  # 记录纯导航时长
            state=state,  # 记录控制器返回的最终状态
            ok=ok,  # 保存本次是否成功
            x=x,  # 记录终点横坐标，单位米
            y=y,  # 记录终点纵坐标，单位米
            yaw=yaw,  # 记录车头朝向，单位弧度
        )  # 结束本次调用或分组
        print(json.dumps(row), file=f, flush=True)  # 将结果写入文件并马上刷新
        print(row, flush=True)  # 同步显示本轮测试数据
        (out / f"trace{i}.json").write_text(json.dumps(robot.trace))  # 把完整轨迹按试验序号单独保存
robot.drive()  # 复位或退出之前先发停车指令
robot.destroy_node()  # 释放导航节点
rclpy.shutdown()  # 关闭 ROS 2 客户端
