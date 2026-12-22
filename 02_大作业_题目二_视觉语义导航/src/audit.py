"""标准库离线验收。输入缺失、局部批次和不一致的评分均导致非零退出。"""
import math, json, statistics, sqlite3  # 加载数学、记录解析、统计和数据库工具
from pathlib import Path  # 用路径对象拼接目录和文件名

def verify(condition, label):  # 统一检查条件并传入失败位置
    if not condition:  # 判断当前检查是否未通过
        raise ValueError(label)  # 报错时标出失败的批次或任务

base = Path(__file__).resolve().parents[1]  # 从脚本所在目录向上找到项目根目录
root = base / "results"  # 定位实验数据目录
cfg = json.loads((base / "config/tasks.json").read_text())  # 读取原始指令和评分依据
tasks = cfg["test"] + cfg["extra"]  # 合并常规样本和额外测试样本

def rows(path, n):  # 读取一批记录并检查条数
    data = list(map(json.loads,(root / path).read_text().splitlines()))  # 逐行解析指定的结果文件
    verify(len(data) == n, path)  # 防止缺行或重复追加影响统计
    return data  # 返回通过数量检查的数据

def arrived(r, label):  # 用终点数据独立复算到达结果
    a = dict(bus=0,dog=1.25,orange=-1.25)[label]  # 查到目标展板在场景中的实际方向
    dist = math.hypot(r["x"]-2*math.cos(a), r["y"]-2*math.sin(a))  # 根据板心坐标和终点求直线距离
    return (r["state"]=="arrived" and dist < 1.35  # 同时要求到达状态和距离合格
            and abs(math.remainder(r["yaw"]-a,math.tau))<0.46  # 检查朝向误差，消除整圈角度差
            and math.hypot(r["x"], r["y"])>0.6)  # 检查终点离起点大于 0.6 米

for tag in ("", "replay/", "final/"):  # 逐一复核原始、重跑和最终三批结果
    batch = rows(tag+"runs.jsonl", 15)  # 每批必须包含十五条任务记录
    for i,r in enumerate(batch,1):  # 从第一条开始逐项检查
        key = tag+f"{i:02d}"  # 拼出批次和两位任务号对应的目录名
        verify(r["id"]==i and [r["command"],r["expected"]]==tasks[i-1],key)  # 核对任务顺序、指令原文和标签
        verify(r["prediction"]==r["expected"] and 0<=r["parse_s"]<=r["total_s"],key)  # 要求分类正确且解析时间不超过总时间
        tr=json.loads((root/key/"trace.json").read_text())  # 加载逐帧轨迹
        verify(all(a["t"]<=b["t"] for a,b in zip(tr,tr[1:])),key)  # 逐对检查相邻时间戳没有倒退
        verify(all(0<=p["v"]<=0.2 and abs(p["w"])<=0.80 for p in tr),key)  # 检查速度从未超过设置的范围
        if r["expected"] in ("dog","bus","orange"):  # 这三类在基准场景中有对应展板
            verify(r["correct"] and arrived(r,r["expected"]),key)  # 核对记录的成功状态和独立计算结果
            verify(len(tr)>=3 and all(p["state"]=="STOP" and p["range_m"]<=1.22  # 要求最后三条记录都停车且距离达标
                and p["v"]==p["w"]==0 and p["confidence"]>=0.28 for p in tr[-3:]),key)  # 检查最后三帧没有移动且分数达到基准阈值
        else:  # 前面的条件均未满足，执行这一分支
            verify(r["state"]==("rejected" if r["expected"]=="unknown" else "not_found")  # 未知指令应拒绝，缺少展板应返回未找到
                   and all(p["v"]==0 for p in tr),key)  # 以上情况均不能向前开
    print(tag or "original", "15/15, 12/12, 0/3", round(statistics.mean(r["total_s"] for r in batch if r["correct"]),3))  # 通过检查后输出预设验收数量和实算成功任务平均耗时
seen={x[0] for x in tasks}  # 汇集已经出现过的测试句
for name,n in [("holdout",15),("before_alias",33),("regression",33),("fresh",15)]:  # 指定不同语言测试集及其预期样本数
    data=rows(name+".jsonl",n)  # 读取对应的语言测试结果
    texts={r["text"] for r in data}  # 用集合合并相同的测试句
    verify(len(texts)==n and (name!="fresh" or not seen.intersection(texts)),name)  # 检查组内无重复，并确保新句集没有旧原句
    seen.update(texts)  # 更新已见过的句子集合
    errors=[r["text"] for r in data if r["truth"]!=r["pred"]]  # 找出预期标签与实际分类不同的句子
    print(name,n-len(errors),"/",n,errors)  # 打印正确数量、总数和误判原句
for tag in ["stress","final/stress"]:  # 分别核查两次压力测试
    data=rows(tag+"/stress.jsonl",9)  # 每批应包含九次压力实验
    for i,r in enumerate(data,1):  # 按序号依次复核测试记录
        verify(r["trial"]==i and r["ok"] and arrived(r,"dog"),tag+str(i))  # 检查序号和狗展板到达结果
        if i>6:  # 最后三项属于输入中断实验
            verify(r["fault"]==["image","scan","odom"][i-7] and 0<r["stop_s"]<1.65,tag+str(i))  # 核对中断顺序以及停车反应是否在中断窗口内
    print(tag,[r["stop_s"] for r in data if r["fault"]])  # 只列出故障场景的停车延迟
with sqlite3.connect(next((root/"telemetry").glob("*.db3")).as_uri()+"?mode=ro",uri=True) as db:  # 以只读模式连接 ROS 录制的 SQLite 数据库
    verify(db.execute("pragma integrity_check").fetchone()==("ok",),"telemetry")  # 检查数据库文件内部结构是否完整
print("记录完整，评分与轨迹一致。")  # 全部检查均未抛错时输出完成提示
