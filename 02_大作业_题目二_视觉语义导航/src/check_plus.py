"""Replay checks. The controller never reads the reference headings below."""  # 这些方向只用来检查记录，不参与导航决策

from pathlib import Path  # 用路径对象拼接目录和文件名
import json, math, sys  # 导入记录解析、几何运算和参数工具

p = Path(sys.argv[1] if len(sys.argv) > 1 else "results/plus")  # 默认复核增强版记录，也允许指定结果目录
rows = list(map(json.loads, (p / "runs.jsonl").read_text().splitlines()))  # 逐行读取任务摘要并转为字典
assert len(rows) == 7  # 要求七项记录齐全
for i, (r, b) in enumerate(zip(rows, [1.25, -1.25, 1.25, 0, None, 0, 0]), 1):  # 将每项记录与独立的参考方位配对
    tr = json.loads((p / str(i) / "trace.json").read_text())  # 读取本轮完整控制轨迹
    assert r["id"] == i and r["pred"] == r["expected"]  # 核对序号以及预测标签和标准答案
    if b is None:  # 没有参考方向表示这是拒绝任务
        assert r["state"] == "rejected" and not tr  # 应拒绝且没有产生导航轨迹
        continue  # 跳过本轮剩余操作，进入下一轮
    assert (  # 下列验收条件不成立时立即报错
        r["state"] == "arrived"  # 检查是否报告到达
        and math.hypot(r["x"] - 2 * math.cos(b), r["y"] - 2 * math.sin(b)) < 1.35  # 验证终点在目标板心 1.35 米以内
    )  # 结束本次调用或分组
    assert (  # 下列验收条件不成立时立即报错
        abs(math.remainder(r["yaw"] - b, 2 * math.pi)) < 0.46  # 将角差归一到正负 π 内，核对终点朝向
        and math.hypot(r["x"], r["y"]) > 0.6  # 排除没有离开起点的情况
    )  # 结束本次调用或分组
    assert len(tr) >= 3 and all(  # 至少保留三条记录并逐条检查末三帧
        e["state"] == "STOP" and e["range_m"] <= 1.22 and e["v"] == 0 for e in tr[-3:]  # 末三帧要处于停车状态、达到距离条件且没有前进
    )  # 结束本次调用或分组
    if i in (1, 2, 3):  # 检查前三个桌面任务
        assert all(abs(e["yaw"] - b) < 0.46 for e in tr if e["v"] > 0)  # 小车前进期间应始终朝向指定桌子附近
    if i == 3:  # 第 3 项使用录音输入
        assert r["asr"]  # 语音测试必须保存非空的原始识别文本
    if i in (4, 6, 7):  # 检查三次不同速度的横穿实验
        indices = [j for j, e in enumerate(tr) if e["state"] == "YIELD"]  # 找出所有处在让行状态的轨迹序号
        assert (  # 下列验收条件不成立时立即报错
            len(r["crossing"]) == 9  # 核对九个横穿位置都已记录
            and indices  # 要求实际出现过让行状态
            and all(tr[j]["v"] == tr[j]["w"] == 0 for j in indices)  # 整个让行期内线速度和角速度都必须为零
        )  # 结束本次调用或分组
        assert any(e["v"] > 0 for e in tr[: indices[0]]) and any(  # 首次让行前应有前进行为，再检查让行后
            e["v"] > 0 for e in tr[indices[-1] + 1 :]  # 最后一次让行之后必须恢复前进
        )  # 结束本次调用或分组
        print(  # 分项输出结果供人工核对
            i,  # 显示实验序号
            "yield_frames",  # 标注下一项为让行帧数
            len(indices),  # 计算让行状态出现了多少帧
            "first_to_last_s",  # 标注首末让行帧之间的时间跨度
            round(tr[indices[-1]]["t"] - tr[indices[0]]["t"], 3),  # 用末帧时间减去首帧时间，单位秒
            "min_m",  # 标注下一项为最小距离
            min(e["nearest"] for e in tr if e["nearest"]),  # 从记录中取最小的非零有效距离
        )  # 结束本次调用或分组
print("7/7 recorded outcomes verified")  # 此前断言全部通过才会显示此行
