"""离线筛选已经保留的最高目标分数。只统计固定轨迹上的首次连续命中，不模拟车辆新位置。"""
from pathlib import Path  # 用路径对象拼接目录和文件名
from itertools import groupby  # 用于把相邻的同类状态合并成段
from statistics import mean  # 计算平均值
import json  # 用 JSON 保存结构化结果
base=Path(__file__).resolve().parents[1]/'results'  # 从脚本位置找到结果目录
def lines(f):return [json.loads(l)for l in (base/f).read_text().splitlines()]  # 按行解析一份 JSON 记录
def first(trace,q,n):  # 在固定轨迹上寻找首次达到连续检测条件的时刻
    hits=0  # 初始没有连续命中
    for p in trace:  # 按采样顺序查看每条记录
        hits=hits+1 if p['confidence']>=q else 0  # 达到置信度要求就累加，否则重新计数
        if hits>=n:return p['t']  # 满足指定连续帧数后返回当前时间
    return None  # 整段都未命中则返回空值
def report():  # 整理离线分析各项结果
    commands=lines('extensions.jsonl')  # 加载扩展的中文指令测试
    assert len(commands)==len({c['text'] for c in commands})==60  # 确保六十条测试文本互不重复
    cases=[]  # 准备收集不同批次的轨迹
    for batch in ['','replay/','final/']:  # 遍历三个批次目录
        for r in lines(batch+'runs.jsonl'):  # 逐项读取本批导航摘要
            if not r['correct']:continue  # 仅保留原先成功的任务
            seq=json.loads((base/batch/f"{r['id']:02}/trace.json").read_text())  # 按编号加载该任务的帧序列
            cases.append((batch,r['expected'],r['id'],seq))  # 一并保存批次、类别、任务号和轨迹
    assert len(cases)==36  # 核对三批共三十六条成功轨迹
    out={'language':[], 'filters':[], 'delays':[], 'missing':[], 'before_motion':[]}  # 为各项统计准备分类列表
    for i in range(1,7):  # 依次处理六类句式
        g=[r for r in commands if r['form']==i]  # 筛出当前表达方式的指令
        out['language'].append([i,sum(r['truth']==r['pred']for r in g),[(r['word'],r['pred'])for r in g if r['truth']!=r['pred']]])  # 统计当前句式的分类表现
    for q in (.28,.50,.65,.70,.75,.80,.85,.90,.95):  # 从低到高测试九个置信度门槛
        for count in (1,3,5):  # 比较连续一帧、三帧和五帧
            rows=[(b,k,i,first(seq,q,count),first(seq,.28,3))for b,k,i,seq in cases]  # 对照试验设置与原始阈值下首次达标的时刻
            good=[r for r in rows if r[3] is not None]  # 只保留可在轨迹中找到达标时刻的样本
            out['filters'].append([q,count,len(good)]+[sum(k==x for b,k,i,t,a in good)for x in ['bus','dog','orange']]+[round(mean(t-a for b,k,i,t,a in good),4) if good else None])  # 汇总达标数量及各目标类别的分布
            if count==3:  # 单独查看原策略使用的三帧条件
                out['delays'].append([q]+[sum(b==x for b,k,i,t,a in good) for x in ('','replay/','final/')]+[sum(t-a>1 for b,k,i,t,a in good),round(max((t-a for b,k,i,t,a in good),default=0),3)])  # 比较各批次的命中情况和时延
    for b,k,i,seq in cases:  # 逐条检查成功任务的记录
        start_i=next(j for j,p in enumerate(seq) if p['state']=='APPROACH')  # 找到第一次进入接近阶段的位置
        out['before_motion'].append([b,k,i]+[first(seq[:start_i+1],q,3) is not None for q in (.28,.50,.65,.70,.75,.80,.85,.90,.95)])  # 只用开始接近之前和当帧的数据复算命中
        start=next(j for j,p in enumerate(seq) if p['state']=='APPROACH')  # 确定跟踪分析的起始帧
        gaps=[len(list(g)) for lost,g in groupby(seq[start:],lambda p:p['confidence']==0) if lost]  # 把连续失检的帧归为一段并统计长度
        out['missing'].append([b,k,i,len(seq)-start,sum(gaps),max(gaps,default=0)])  # 保存跟踪长度、失检总帧数及最长失检段
    return out  # 返回所有统计指标
if __name__=='__main__':print(json.dumps(report(),indent=2,ensure_ascii=False))  # 直接执行时以缩进格式显示结果
