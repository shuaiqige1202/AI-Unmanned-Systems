"""扩展语言试验。固定模型、类别和目标顺序，比较句式与禁止执行的表达。"""
import json  # 用 JSON 保存结构化结果
from intent import Parser  # 加载中文目标分类器
from pairs import objects  # 复用句对实验中的物体词表
forms=['麻烦带我到{}的展板旁','我想看看{}的照片','请把我带到{}前面好吗','我不想去{}那里','别去{}展区','不要带我去找{}']  # 同时测试请求、询问和禁止等不同说法
if __name__=='__main__':  # 只有直接运行本文件才启动测试
    parser=Parser()  # 初始化语言解析器
    for j,form in enumerate(forms,1):  # 逐个取出句型并编号
        for obj,kind in objects:  # 取出物体叫法和预先标好的类别
            text=form.format(obj)  # 将物体名称填进当前句型
            result=parser.parse(text)  # 实际调用模型识别该指令
            print(json.dumps(dict(form=j,word=obj,text=text,truth=kind if j<=3 else 'unknown',pred=result),ensure_ascii=False),flush=True)  # 前三种句式应选物体，后三种否定句应拒绝，输出预测对照
