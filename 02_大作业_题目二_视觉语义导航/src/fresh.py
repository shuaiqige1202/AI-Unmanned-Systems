"""最终代码冻结后的新句单次评估，标签在推理前给定。"""
from intent import Parser  # 加载中文目标分类器
import json  # 用 JSON 保存结构化结果

cases = [  # 准备未参与调参的新句和答案
    ("请领我去看公交车海报","bus"), ("我选公共汽车那一幅","bus"), ("开到巴士照片跟前","bus"),  # 用三种说法测试公交车
    ("带路去看狗狗图片","dog"), ("去画着小狗的地方","dog"), ("请停在犬类图片前面","dog"),  # 测试狗狗、小狗和犬类的表达
    ("去橙子图片那里看看","orange"), ("请到橘子海报前停下","orange"), ("想看橙子展板","orange"),  # 比较橙子与橘子的不同说法
    ("朝矿泉水瓶展板走","bottle"), ("带我去看瓶装水","bottle"), ("水瓶照片在哪儿","bottle"),  # 测试瓶装水、矿泉水瓶等表达
    ("去找一把椅子","unknown"), ("别去狗狗展板","unknown"), ("先找公交车再找橙子","unknown")  # 测试未支持物体、否定与多目标的拒绝能力
]  # 结束此处的列表或筛选范围
if __name__ == "__main__":  # 仅在直接运行脚本时执行下方入口
    parser=Parser()  # 初始化语言解析器
    for text,truth in cases:  # 依次读取指令和预设答案
        print(json.dumps(dict(text=text,truth=truth,pred=parser.parse(text)),ensure_ascii=False),flush=True)  # 输出原句、标准标签及真实预测
