import json  # 用 JSON 保存结构化结果
from voice import recognize, normalize  # 按需加载语音识别和纠错函数
from plus import parse_goal  # 提取目标物体及桌面条件
from intent import Parser  # 加载中文目标分类器

parser = Parser()  # 创建语言解析器，后续任务复用
sentences = [  # 列出六段录音各自对应的原句
    "请到有水瓶的桌子旁",  # 带礼貌表达的水瓶桌指令
    "去有水瓶的桌子旁",  # 简短的水瓶桌指令
    "请带我去放着橙子的桌子旁",  # 测试能否听出橙子桌
    "去找小狗",  # 测试普通物体指令
    "不要去有水瓶的桌子旁",  # 测试语音中的否定表达
    "请到公交车展板前停车",  # 测试公交车展板和停车要求
]  # 结束此处的列表或筛选范围
goals = ["bottle@table", "bottle@table", "orange@table", "dog", "unknown", "bus"]  # 按录音顺序给出标准目标标签
for i, (s, t) in enumerate(zip(sentences, goals)):  # 把原句与目标配对，从零开始对应文件编号
    raw = recognize(f"config/voice/{i}.wav")  # 调用 Vosk 转写对应的测试录音
    pred = parse_goal(parser, normalize(raw))  # 先做同音词纠正，再提取导航目标
    print(  # 分项输出结果供人工核对
        json.dumps(  # 把结果转换成一行 JSON 文本
            dict(  # 组织一组有名称的字段
                id=i,  # 保存任务编号
                truth=s,  # 保存录音对应的标准原文
                raw=raw,  # 保存语音识别原始输出
                normalized=normalize(raw),  # 保存纠错后的文本以便比较
                goal=t,  # 记录人工指定的目标
                prediction=pred,  # 保存预测类别以便对照
                correct=t == pred,  # 只比较目标是否正确，不要求逐字相同
            ),  # 将计算结果作为当前字段或参数
            ensure_ascii=False,  # 保留可直接阅读的中文
        ),  # 将计算结果作为当前字段或参数
        flush=True,  # 立即把内容显示到终端
    )  # 结束本次调用或分组
