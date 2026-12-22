"""固定句对测试，不用于调参。每组保留目标，仅替换请求句式。"""
import json  # 用 JSON 保存结构化结果
from intent import Parser  # 加载中文目标分类器

objects = [('公交车','bus'),('巴士','bus'),('公共汽车','bus'),('狗','dog'),('狗狗','dog'),('犬类','dog'),('橙子','orange'),('橘子','orange'),('水瓶','bottle'),('矿泉水瓶','bottle')]  # 建立物体不同叫法与统一标签的配对
templates = ['请到{}照片前停车','能带我去看{}吗','不要去{}那里']  # 对比停车请求、询问和否定指令
if __name__ == '__main__':  # 防止被其他文件导入时自动运行测试
    parser = Parser()  # 创建语言解析器，后续任务复用
    for word,label in objects:  # 取出物体名称和对应标签
        for i,template in enumerate(templates,1):  # 按顺序为三类模板编号
            text = template.format(word)  # 把物体名称填入当前模板
            print(json.dumps(dict(word=word,form=i,text=text,truth=label if i!=3 else 'unknown',pred=parser.parse(text)), ensure_ascii=False),flush=True)  # 输出结果，否定模板的预期答案为未知
