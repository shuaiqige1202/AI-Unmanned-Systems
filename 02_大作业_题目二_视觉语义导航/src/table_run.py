import json, math, sys, subprocess, time, threading  # 数据读写、几何计算、命令行、计时与并发工具
from pathlib import Path  # 用路径对象拼接目录和文件名
import cv2, rclpy  # OpenCV 处理画面，rclpy 连接 ROS 2
from live_view import publish  # 将相机帧与控制数据同步到桌面控制台
from navigation import Robot, angle  # 引入小车控制器和角度归一化函数
from run import reset, truth, Parser  # 引入复位、读取仿真真值和语言解析工具
from plus import parse_goal  # 提取目标物体及桌面条件


def move(y):  # 改变仿真障碍物的横向位置，单位米
    subprocess.run(  # 调用外部程序并等待结束
        ["gz", "model", "-m", "crossing", "-x", ".82", "-y", str(y), "-z", ".22"],  # 固定障碍物的前后位置和高度，只改横向坐标
        check=True,  # 命令失败就报错，避免带着错误场景继续
        timeout=4,  # 最多等待四秒
    )  # 结束本次调用或分组


def main():  # 组织本次实验的执行流程
    out = Path(sys.argv[1])  # 第一个参数指定结果目录
    out.mkdir()  # 新建输出目录，避免覆盖旧实验
    cfg = json.load(open("config/tasks.json"))  # 读取目标、搜索方向和停车参数
    cfg.update(guard=True, threshold=0.18)  # 增强版开启让行，检测置信度门槛设为 0.18
    rclpy.init()  # 初始化 ROS 2 通信
    bot = Robot(cfg)  # 按配置创建小车并加载视觉模型
    parser = Parser()  # 创建语言解析器，后续任务复用
    tasks = [  # 每项依次为指令、标准标签和评分用方位
        ("去有水瓶的桌子旁", "bottle@table", 1.25),  # 水瓶必须在桌面上，1.25 弧度只用于评分
        ("去放着橙子的桌子旁", "orange@table", -1.25),  # 橙子桌在另一侧，检验能否区分目标
        ("去有水瓶的桌子旁", "bottle@table", 1.25),  # 第 3 项用录音替换这句预设文本，检验语音到停车的流程
        ("去水瓶展板", "bottle", 0),  # 只要求水瓶，允许选择地面水瓶展板
        ("不要去有水瓶的桌子旁", "unknown", None),  # 否定指令应被拒绝，无目标方向
    ]  # 结束此处的列表或筛选范围
    tasks.extend([tasks[3], tasks[3]])  # 重复第 4 项，比较三种横穿速度
    if len(sys.argv) > 2 and sys.argv[2] != "--batch":  # 单条演示时读取用户输入
        tasks = [(sys.argv[2], None, None)]  # 自定义指令没有标准答案，不自动判分
    for i, (text, expected, bearing) in enumerate(tasks, 1):  # 从 1 编号，拆出指令和评分依据
        move(-2)  # 先把障碍移到通道外
        reset(bot)  # 让小车从同一起点出发
        folder = out / str(i)  # 每项实验使用独立子目录
        folder.mkdir()  # 创建保存图像和轨迹的目录
        start = time.monotonic()  # 用不受系统校时影响的时钟开始计时
        raw = None  # 默认无语音识别原文
        if i == 3:  # 第 3 项使用录音输入
            from voice import recognize, normalize  # 按需加载语音识别和纠错函数

            raw = recognize("config/voice/1.wav")  # 将测试录音转成中文
            text = normalize(raw)  # 结合桌面语境纠正同音误识别
        pred = parse_goal(parser, text)  # 把中文变成控制器能读的目标，如 bottle@table
        elapsed = time.monotonic() - start  # 计算从计时起点到当前的秒数
        print(i, text, pred, flush=True)  # 立即显示任务编号、原句和预测结果
        events = []  # 保存横穿障碍物的位置变化

        def cross():  # 定义与导航同时执行的横穿过程
            for y in [-0.42, -0.25, -0.1, 0, 0.1, 0.25, 0.42, 0.7, 2]:  # 用九个离散位置模拟障碍横穿
                move(y)  # 把障碍移到当前位置
                events.append([round(time.monotonic() - start, 3), y])  # 记录相对时间和横向位置，便于复盘
                time.sleep({4: 0.26, 6: 0.10, 7: 0.42}[i])  # 每步间隔越短，模拟横穿越快

        worker = threading.Thread(target=cross)  # 准备后台线程，此时还没有启动

        def record(frame, row):  # 每次控制更新后处理画面和状态
            if i in (4, 6, 7) and row["v"] > 0 and worker.ident is None:  # 只在横穿实验首次前进时触发一次
                worker.start()  # 启动横穿，不阻塞小车控制循环
            cv2.imwrite(str(folder / f"{len(bot.trace):04}.jpg"), frame)  # 按轨迹序号保存当前帧，文件名补齐四位
            if "--batch" not in sys.argv and not publish(frame, row):  # 批量测试时跳过弹窗
                cv2.putText(  # 在图像上叠加文字
                    frame,  # 传入当前相机画面
                    f"{pred} {row['state']} {row['range_m']} m",  # 显示目标、控制状态和前向距离
                    (12, 455),  # 文字起点位于画面左下方
                    0,  # 选择 OpenCV 内置的 Hershey Simplex 字体
                    0.72,  # 设置文字缩放倍数
                    (0, 250, 220),  # 文字颜色按蓝、绿、红排列
                    2,  # 文字笔画宽两像素
                )  # 结束本次调用或分组
                cv2.imshow("Table navigation", frame)  # 显示增强版导航窗口
                cv2.waitKey(1)  # 短暂处理窗口事件，使画面刷新

        bot.draw = record  # 把记录函数交给控制器逐帧调用
        state = bot.navigate(pred)  # 只把预测目标交给小车，不传评分方位
        total = time.monotonic() - start  # 从输入处理到导航返回的总秒数，不含模型初始化
        if worker.ident:  # 检查横穿线程是否曾启动
            worker.join()  # 等待障碍移动结束，避免影响下一轮
        x, y, *_, yaw = truth()  # 从仿真读终点和朝向，忽略其余姿态量
        ok = None  # 缺少标准答案时保留未评分状态
        if expected:  # 只有预设任务才核对答案
            ok = pred == expected and (  # 语义标签和执行结果都要正确
                state == "rejected"  # 否定指令必须得到拒绝状态
                if bearing is None  # 没有参考方向时按拒绝任务评分
                else state == "arrived"  # 有目标时首先要报告到达
                and math.hypot(x - 2 * math.cos(bearing), y - 2 * math.sin(bearing))  # 按半径两米和参考角算出板心，再求终点到板心的直线距离
                < 1.35  # 验收要求板心距离小于 1.35 米，与雷达停车阈值不同
                and abs(angle(yaw - bearing)) < 0.46  # 车头朝向与参考方向相差小于约 26 度
                and math.hypot(x, y) > 0.6  # 终点离起点超过 0.6 米，排除原地误报
            )  # 结束本次调用或分组
        row = dict(  # 将本次数据整理为一条结构化记录
            id=i,  # 保存任务编号
            asr=raw,  # 保留纠错前的识别原文
            text=text,  # 保存送入解析器的文本
            pred=pred,  # 记录系统实际选择的目标
            expected=expected,  # 记录人工预设的正确答案
            state=state,  # 记录控制器返回的最终状态
            x=x,  # 记录终点横坐标，单位米
            y=y,  # 记录终点纵坐标，单位米
            yaw=yaw,  # 记录车头朝向，单位弧度
            correct=ok,  # 保存是否通过评分，未评分时为空
            parse_s=round(elapsed, 3),  # 解析耗时保留三位小数，录音任务包含识别时间
            total_s=round(total, 3),  # 总耗时以秒为单位，保留三位小数
            crossing=events,  # 保留障碍横穿的时间和位置
            yields=sum(r["state"] == "YIELD" for r in bot.trace),  # 数出停车让行的记录帧数，不等于障碍物个数
        )  # 结束本次调用或分组
        print(row)  # 在终端显示结果
        with open(out / "runs.jsonl", "a") as f:  # 追加写入，每个任务占一行
            print(json.dumps(row, ensure_ascii=False), file=f)  # 保存中文原文，便于直接阅读
        (folder / "trace.json").write_text(json.dumps(bot.trace))  # 另存每个控制周期的状态和速度
    bot.drive()  # 不给速度参数即发送零速度
    bot.destroy_node()  # 释放小车节点和通信资源
    rclpy.shutdown()  # 关闭 ROS 2 客户端


if __name__ == "__main__":  # 仅在直接运行脚本时执行下方入口
    main()  # 启动主流程
