"""以第三章的询问句为参照，分开改变请求方式、动作词和对象后缀。"""
from pairs import objects  # 复用句对实验中的物体词表
from intent import Parser  # 加载中文目标分类器
import json  # 用 JSON 保存结构化结果
if __name__=='__main__':  # 只有直接运行本文件才启动测试
    parser=Parser()  # 初始化语言解析器
    for j,pattern in enumerate(['能带我去看{}的照片吗','能带我去找{}吗','请带我去看{}'],1):  # 改变请求形式、动作词或照片后缀做对比
        for word,label in objects:  # 取出物体名称和对应标签
            text=pattern.format(word)  # 用真实物体名替换句子占位符
            print(json.dumps(dict(form=j,word=word,text=text,truth=label,pred=parser.parse(text)),ensure_ascii=False),flush=True)  # 输出句式、目标词、原句及分类对照
