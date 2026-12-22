"""先冻结解析器，再对历史样本与新增挑战集分别计分。"""
from intent import Parser  # 加载中文目标分类器
from pathlib import Path  # 用路径对象拼接目录和文件名
import json  # 用 JSON 保存结构化结果
new = {  # 新增测试按标准类别分组
    "bus": ["带我去巴士展板前面", "请靠近公共汽车照片", "我想去公交车那里"],  # 公交车同义词挑战
    "dog": ["请开到小狗图片附近", "带我去犬类展板", "我想看狗狗的照片"],  # 狗的多种日常称呼
    "orange": ["请到橘子展板旁边", "带我去找橙子", "去看看橙子的照片"],  # 橙子和橘子相关指令
    "bottle": ["我想去水瓶附近", "请到矿泉水瓶旁边", "找到瓶装水的照片"],  # 水瓶及包装水相关指令
    "unknown": ["不要去橙子展板", "先去小狗再去大巴", "取消去公交车的任务", "去沙发旁边", "别靠近水瓶", "找到台灯"]  # 测试否定、多目标、取消和不支持的物体
}  # 结束当前数据或函数定义
if __name__ == '__main__':  # 防止被其他文件导入时自动运行测试
    model = Parser()  # 创建解析器，在两组测试之间复用
    rows = [json.loads(s) for s in Path("results/holdout.jsonl").read_text().splitlines()]  # 读取之前保存的独立测试集
    for split, cases in [('regression', [(r['text'],r['truth']) for r in rows]),  # 先使用历史样本检查旧功能
                         ('challenge',[(s,k) for k,v in new.items() for s in v])]:  # 将新增分组展开为逐句测试数据
        for text, truth in cases:  # 按句读取指令及标准标签
            print(json.dumps(dict(split=split,text=text,truth=truth,pred=model.parse(text)),ensure_ascii=False),flush=True)  # 同时输出所属测试集和预测结果
