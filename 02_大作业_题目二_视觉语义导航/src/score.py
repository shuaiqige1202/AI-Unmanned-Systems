from pathlib import Path  # 用路径对象拼接目录和文件名
import json, sys, statistics  # 导入记录读取、命令行和统计工具

rows = [json.loads(s) for s in Path(sys.argv[1]).read_text().splitlines()]  # 从命令行指定的文件读取任务摘要
labelled = [r for r in rows if r["expected"] is not None]  # 只对有标准答案的任务评估语言理解
positive = [r for r in rows if r["correct"] is not None]  # 到达率只统计有到达评分的任务，包括失败项
if not positive:  # 没有可评分的到达样本就退出
    raise SystemExit("只对完整标注的批次汇总。")  # 说明当前输入不足以汇总指标
times = [r["total_s"] for r in positive]  # 取各个可评到达任务的总秒数
print(  # 分项输出结果供人工核对
    "理解正确",  # 标注下一项为理解正确数
    sum(r["prediction"] == r["expected"] for r in labelled),  # 逐条对比预测和标准答案并统计
    "/",  # 分隔成功数和总数
    len(labelled),  # 计算有标签的指令总数
)  # 结束本次调用或分组
print("到达正确", sum(r["correct"] for r in positive), "/", len(positive))  # 显示正确到达数和到达考核总数
print(  # 分项输出结果供人工核对
    "平均端到端秒数",  # 标注平均耗时的单位
    round(statistics.mean(times), 3),  # 计算算术平均值并保留三位小数
    "中位数",  # 标注下一项为中位数
    statistics.median(times),  # 排序后取中间值，降低极慢样本的影响
)  # 结束本次调用或分组
for name in ["bus", "dog", "orange"]:  # 逐类分析场景中存在的目标
    group = [r for r in positive if r["expected"] == name]  # 按标准类别筛选本组样本
    if group:  # 当前组有记录才计算平均值
        print(  # 分项输出结果供人工核对
            name,  # 输出目标类别名
            sum(r["correct"] for r in group),  # 统计本类别成功到达的次数
            len(group),  # 计算本组样本数
            round(statistics.mean(r["total_s"] for r in group), 3),  # 计算该类任务的平均总耗时
        )  # 结束本次调用或分组
