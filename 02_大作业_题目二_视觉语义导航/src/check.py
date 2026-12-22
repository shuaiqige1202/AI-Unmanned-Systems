"""离线复核原始记录。只依赖 Python 标准库。"""

from pathlib import Path  # 用路径对象拼接目录和文件名
import statistics, math, json, sqlite3  # 载入统计、几何计算、记录和数据库工具


def read(name):  # 按文件名读取实验数据
    return [json.loads(s) for s in Path("results", name).read_text().splitlines()]  # 每行解析为一条独立记录


rows = read("runs.jsonl")  # 加载基准任务运行结果
extra = read("holdout.jsonl")  # 加载未使用原措辞的测试结果
print("新措辞", sum(r["truth"] == r["pred"] for r in extra), "/", len(extra))  # 比较预测和标准标签，统计正确条数
bearings = {"dog": 1.25, "orange": -1.25, "bus": 0.0}  # 列出基准场景中每个可达目标的方向
for r in rows:  # 依次核对各任务
    a = bearings.get(r["expected"])  # 根据标准答案查找参考角度
    if a is None:  # 没有对应展板时单独检查退出原因
        assert r["state"] == ("not_found" if r["expected"] == "bottle" else "rejected")  # 缺少水瓶应返回未找到，其他未知指令应拒绝
        continue  # 跳过本轮剩余操作，进入下一轮
    x, y = r["x"], r["y"]  # 取出终点坐标
    dist = math.hypot(x - 2 * math.cos(a), y - 2 * math.sin(a))  # 计算终点与预期展板中心的距离
    good = (  # 合并到达状态、距离、方向和位移条件
        r["state"] == "arrived"  # 检查是否报告到达
        and dist < 1.35  # 终点距板心小于 1.35 米
        and abs(math.remainder(r["yaw"] - a, 2 * math.pi)) < 0.46  # 核对最短朝向偏差是否小于 0.46 弧度
        and math.hypot(x, y) > 0.6  # 终点离起点超过 0.6 米，排除原地误报
    )  # 结束本次调用或分组
    assert r["correct"] == good  # 确保复算结论与保存的评分一致
    tr = json.loads(Path(f"results/{r['id']:02}/trace.json").read_text())  # 按任务号读取控制轨迹
    assert len(tr) >= 3 and all(  # 至少保留三条记录并逐条检查末三帧
        p["state"] == "STOP" and p["range_m"] <= 1.22 and p["v"] == 0 for p in tr[-3:]  # 检查最后三条停车记录的距离和线速度
    )  # 结束本次调用或分组
print("终点及停车记录复核通过")  # 前面的终点和停车条件全部通过
test = read("stress/stress.jsonl")  # 加载压力实验记录
for k in (3, 1):  # 分别统计三帧和单帧确认策略
    group = [r for r in test if not r["fault"] and r["confirm"] == k]  # 只选没有故障且确认次数相符的实验
    print(  # 分项输出结果供人工核对
        "确认次数",  # 标出使用的确认次数
        k,  # 输出当前帧数设置
        "到达",  # 标出到达数量
        sum(r["ok"] for r in group),  # 将成功的布尔值相加得到成功次数
        "/",  # 分隔成功数和总数
        len(group),  # 计算本组样本数
        "导航均值",  # 标注下一项为平均导航时间
        round(statistics.mean(r["nav_s"] for r in group), 3),  # 求当前组的平均导航秒数
    )  # 结束本次调用或分组
for r in test:  # 遍历压力测试
    if r["fault"]:  # 只显示故意中断输入的情况
        print(r["fault"], r["stop_s"], r["state"])  # 输出故障类型、停车延迟及最终状态
db = next(Path("results/telemetry").glob("*.db3"))  # 寻找 ROS 录制的数据库文件
with sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True) as con:  # 以只读方式打开，避免影响原记录
    print(  # 分项输出结果供人工核对
        "消息数",  # 标明统计的是话题消息条数
        con.execute(  # 执行数据库查询
            "SELECT name,count(*) FROM messages JOIN topics ON messages.topic_id=topics.id GROUP BY name"  # 把消息与话题名称对应起来，按话题统计数量
        ).fetchall(),  # 取出全部查询结果
    )  # 结束本次调用或分组
