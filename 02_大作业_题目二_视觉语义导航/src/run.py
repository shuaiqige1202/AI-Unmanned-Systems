"""评估入口。期望标签仅用于事后评分，不向导航控制器传递。"""

import argparse, math, subprocess, time, json  # 支持命令行参数、几何计算、外部命令、计时和数据记录
from pathlib import Path  # 用路径对象拼接目录和文件名
import cv2, rclpy  # OpenCV 处理画面，rclpy 连接 ROS 2
from std_msgs.msg import String  # 用字符串消息传递语义或状态
from live_view import publish  # 将相机帧与控制数据同步到桌面控制台
from navigation import Robot, angle  # 引入小车控制器和角度归一化函数
from intent import Parser  # 加载中文目标分类器


def truth():  # 查询 Gazebo 中的真实位姿，用于复位和评分
    return list(  # 把各个姿态分量汇集为列表
        map(  # 对每个分量进行同样的转换
            float,  # 把数字文本转换成浮点数
            subprocess.check_output(  # 执行命令并读取输出
                ["gz", "model", "-m", "waffle_pi", "-p"], text=True, timeout=5  # 查询仿真小车的位置和姿态，最多等五秒
            ).split(),  # 按空白字符拆开坐标与角度
        )  # 结束本次调用或分组
    )  # 结束本次调用或分组


def reset(robot):  # 把小车放回统一的实验起点
    robot.drive()  # 复位或退出之前先发停车指令
    subprocess.run(  # 调用外部程序并等待结束
        [  # 下面按顺序列出这一组参数或消息
            "gz",  # 调用 Gazebo 命令行工具
            "model",  # 选择操作仿真模型
            "-m",  # 下一项指定模型名称
            "waffle_pi",  # 指定实验用的 Waffle Pi 小车
            "-x",  # 设置横坐标
            "0",  # 将上一项指定的坐标或角度设为零
            "-y",  # 设置纵坐标
            "0",  # 将上一项指定的坐标或角度设为零
            "-z",  # 设置离地高度
            ".01",  # 放在地面上方一厘米
            "-R",  # 设置横滚角
            "0",  # 将上一项指定的坐标或角度设为零
            "-P",  # 设置俯仰角
            "0",  # 将上一项指定的坐标或角度设为零
            "-Y",  # 设置水平朝向角
            "0",  # 将上一项指定的坐标或角度设为零
        ],  # 列表作为一个参数传入
        check=True,  # 命令失败就报错，避免带着错误场景继续
    )  # 结束本次调用或分组
    robot.pump(0.8)  # 等仿真状态稳定并刷新传感器
    x, y, *_, yaw = truth()  # 从仿真读终点和朝向，忽略其余姿态量
    if math.hypot(x, y) > 0.07 or abs(angle(yaw)) > 0.08:  # 检查位置偏差是否超过七厘米或角度误差超过 0.08 弧度
        raise RuntimeError("起点重置失败")  # 复位不合格则停止本次实验


def main():  # 组织本次实验的执行流程
    ap = argparse.ArgumentParser()  # 创建命令行参数解析器
    ap.add_argument("out", type=Path)  # 必填参数是输出路径
    ap.add_argument("--command")  # 允许指定一条中文指令
    ap.add_argument("--show", action="store_true")  # 加此开关才显示画面
    ap.add_argument("--listen", action="store_true")  # 加此开关就从 ROS 话题等待指令
    a = ap.parse_args()  # 将命令行输入转为程序参数
    a.out.mkdir(parents=True, exist_ok=False)  # 创建新实验目录，防止覆盖旧结果
    cfg = json.load(open("config/tasks.json"))  # 读取目标、搜索方向和停车参数
    rclpy.init()  # 初始化 ROS 2 通信
    robot = Robot(cfg)  # 根据任务配置创建导航节点
    parser = Parser()  # 创建语言解析器，后续任务复用
    queue = []  # 暂存从话题收到的文本
    robot.create_subscription(  # 注册一个 ROS 消息订阅
        String, "/semantic/command", lambda m: queue.append(m.data), 5  # 收到中文命令时把文字加入队列，队列深度为五
    )  # 结束本次调用或分组
    goal = robot.create_publisher(String, "/semantic/goal", 10)  # 创建用于广播解析结果的目标话题
    tasks = cfg["test"] + cfg["extra"]  # 合并常规样本和额外测试样本
    if a.command:  # 如果用户给了自选指令
        tasks = [[a.command, None]]  # 只运行该句，不设置标准答案
    if a.listen:  # 检查是否启用了话题接收模式
        print("等待 /semantic/command", flush=True)  # 提醒用户当前在等待指令
        while not queue:  # 没有指令时继续处理消息
            rclpy.spin_once(robot, timeout_sec=0.2)  # 每轮最多等待 0.2 秒
        tasks = [[queue[0], None]]  # 只取收到的第一条命令
    with (a.out / "runs.jsonl").open("w", buffering=1) as stream:  # 每行保存一次实验，按行刷新
        for i, (text, expected) in enumerate(tasks, 1):  # 逐项取出指令和标准标签，并从一编号
            reset(robot)  # 每轮实验前返回起点
            folder = a.out / f"{i:02d}"  # 用两位任务编号区分结果文件夹
            folder.mkdir()  # 创建保存图像和轨迹的目录
            start = time.monotonic()  # 用不受系统校时影响的时钟开始计时
            pred = parser.parse(text)  # 将中文目标转成检测器使用的类别名
            parse = time.monotonic() - start  # 记录单次语言理解耗时
            goal.publish(String(data=pred))  # 把预测标签发布给其他节点观察
            print(i, text, pred, flush=True)  # 立即显示任务编号、原句和预测结果

            def record(frame, row):  # 每次控制更新后处理画面和状态
                if a.show and not publish(frame, row):  # 只在显示模式下绘制信息栏
                    panel = frame.copy()  # 复制画面，避免信息栏盖住保存的原图
                    cv2.rectangle(panel, (0, 420), (640, 480), (42, 37, 25), -1)  # 在画面底部填充深色背景
                    cv2.putText(  # 在图像上叠加文字
                        panel,  # 选择要添加文字的显示画面
                        f"Qwen: {pred}   YOLOv8: {row['confidence']:.2f}   {row['state']}",  # 第一行显示分类、检测置信度和控制状态
                        (12, 444),  # 第一行文字起始像素位置
                        0,  # 选择 OpenCV 内置的 Hershey Simplex 字体
                        0.62,  # 设置第一行字体缩放比例
                        (220, 245, 247),  # 指定第一行文字的蓝绿红分量
                        1,  # 文字笔画宽一像素
                        cv2.LINE_AA,  # 平滑文字边缘
                    )  # 结束本次调用或分组
                    cv2.putText(  # 在图像上叠加文字
                        panel,  # 选择要添加文字的显示画面
                        f"Range: {row['range_m']} m   v={row['v']} m/s   w={row['w']} rad/s",  # 第二行显示距离、线速度和角速度
                        (12, 470),  # 第二行文字的起始位置
                        0,  # 选择 OpenCV 内置的 Hershey Simplex 字体
                        0.55,  # 设定文字大小
                        (129, 220, 227),  # 设置第二行文字颜色
                        1,  # 文字笔画宽一像素
                        cv2.LINE_AA,  # 平滑文字边缘
                    )  # 结束本次调用或分组
                    cv2.imshow("ROS 2 | Visual Semantic Navigation", panel)  # 刷新基准版导航窗口
                    cv2.waitKey(1)  # 短暂处理窗口事件，使画面刷新
                cv2.imwrite(  # 将当前图像写到磁盘
                    str(folder / f"{len(robot.trace):04d}.jpg"),  # 以四位序号命名，方便按时间排序
                    frame,  # 传入当前相机画面
                    [cv2.IMWRITE_JPEG_QUALITY, 84],  # 设置 JPEG 保存质量为 84
                )  # 结束本次调用或分组

            robot.draw = record  # 指定每帧画面处理函数
            status = robot.navigate(pred)  # 将预测类别传给控制器并等待任务结束
            elapsed = time.monotonic() - start  # 计算从计时起点到当前的秒数
            x, y, *_, yaw = truth()  # 从仿真读终点和朝向，忽略其余姿态量
            bearings = {"bus": 0.0, "dog": 1.25, "orange": -1.25}  # 仅为事后评分列出各展板的参考角度
            dist = None  # 尚未计算到板心的距离
            correct = None  # 默认不打分，避免把无答案任务判成失败
            if expected in bearings:  # 只有场景中存在的类别才进行到达评分
                b = bearings[expected]  # 取标准答案对应的方向
                dist = math.hypot(x - 2 * math.cos(b), y - 2 * math.sin(b))  # 用终点和展板中心坐标计算直线距离
                correct = bool(  # 下方条件必须全部满足才算成功
                    status == "arrived"  # 首先要求控制器报告到达
                    and dist < 1.35  # 终点距板心小于 1.35 米
                    and abs(angle(yaw - b)) < 0.46  # 朝向偏差小于 0.46 弧度
                    and math.hypot(x, y) > 0.6  # 终点离起点超过 0.6 米，排除原地误报
                )  # 结束本次调用或分组
            result = dict(  # 汇总一轮基准实验的结果
                id=i,  # 保存任务编号
                command=text,  # 保存输入的完整中文句子
                expected=expected,  # 记录人工预设的正确答案
                prediction=pred,  # 保存预测类别以便对照
                parse_s=round(parse, 3),  # 记录语言理解用时，单位秒
                total_s=round(elapsed, 3),  # 记录解析加导航的总时间
                state=status,  # 保存任务的终止状态
                x=x,  # 记录终点横坐标，单位米
                y=y,  # 记录终点纵坐标，单位米
                yaw=yaw,  # 记录车头朝向，单位弧度
                distance_m=dist,  # 保存到目标板心的直线距离
                correct=correct,  # 记录到达评分结果
            )  # 结束本次调用或分组
            stream.write(json.dumps(result, ensure_ascii=False) + "\n")  # 把当前任务作为一行 JSON 写出
            print(result, flush=True)  # 让终端立即显示本轮结果
            (folder / "trace.json").write_text(json.dumps(robot.trace))  # 保存本轮每个控制周期的轨迹
            if robot.trace:  # 有实际轨迹才保存最后画面
                (folder / "final.jpg").write_bytes(  # 单独复制最后一帧便于查看
                    (folder / f"{len(robot.trace):04d}.jpg").read_bytes()  # 读取与轨迹长度对应的末帧文件
                )  # 结束本次调用或分组
    if a.show:  # 只在显示模式下绘制信息栏
        cv2.waitKey(2500)  # 给观众留约 2.5 秒观察终点
        cv2.destroyAllWindows()  # 关闭 OpenCV 显示窗口
    robot.drive()  # 复位或退出之前先发停车指令
    robot.destroy_node()  # 释放导航节点
    rclpy.shutdown()  # 关闭 ROS 2 客户端


if __name__ == "__main__":  # 仅在直接运行脚本时执行下方入口
    main()  # 启动主流程
