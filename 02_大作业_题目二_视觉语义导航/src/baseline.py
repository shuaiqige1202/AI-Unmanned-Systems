from llama_cpp import Llama, LlamaGrammar  # 引入本地语言模型和格式约束工具


class Parser:  # 将中文导航指令转换为有限类别
    def __init__(self):  # 创建实例时设置初始值
        self.model = Llama(  # 在本机初始化语言模型
            model_path="models/qwen.gguf",  # 从磁盘加载量化版 Qwen 权重
            n_ctx=1024,  # 上下文窗口最多容纳 1024 个词元
            n_threads=5,  # 使用五个 CPU 线程
            n_batch=256,  # 提示词按最多 256 个词元一批处理
            seed=42,  # 固定随机种子，减少重复测试差异
            verbose=False,  # 关闭详细推理日志
        )  # 结束本次调用或分组
        self.grammar = LlamaGrammar.from_string(  # 建立限制模型输出的语法
            'root ::= "bus" | "dog" | "orange" | "bottle" | "unknown"', verbose=False  # 早期方案要求模型直接输出五选一的英文标签
        )  # 结束本次调用或分组

    def parse(self, text):  # 输入一句中文，返回系统内部目标标签
        system = """你是中文机器人指令分类器。只输出目的地英文标签。公交车、巴士、大巴、公共汽车都是bus。狗、犬、小狗都是dog。橙子、橘子、柑橘都是orange。水瓶是bottle。其他物体、停止、无明确目标输出unknown。"""  # 用中文提示词描述分类任务和英文答案
        messages = [  # 构造发送给模型的对话
            dict(role="system", content=system),  # 先放入分类规则
            dict(role="user", content=text),  # 再放入用户的原始指令
        ]  # 结束此处的列表或筛选范围
        reply = self.model.create_chat_completion(  # 调用本地模型生成分类结果
            messages=messages, grammar=self.grammar, temperature=0, max_tokens=8  # 限定输出语法，温度为零，最多生成八个词元
        )  # 结束本次调用或分组
        return reply["choices"][0]["message"]["content"].strip()  # 返回模型的首个答案并去掉两端空白


if __name__ == "__main__":  # 仅在直接运行脚本时执行下方入口
    import json, time  # 读取配置并测量运行时间

    cfg = json.load(open("config/tasks.json"))  # 读取目标、搜索方向和停车参数
    parser = Parser()  # 创建语言解析器，后续任务复用
    for text, label in cfg["test"] + cfg["extra"]:  # 依次测试常规指令和补充指令
        start = time.monotonic()  # 用不受系统校时影响的时钟开始计时
        print(  # 分项输出结果供人工核对
            text,  # 显示原始指令
            label,  # 显示预先标好的答案
            parser.parse(text),  # 调用解析器得到实际结果
            round(time.monotonic() - start, 3),  # 计算本轮耗时并保留三位小数
            flush=True,  # 立即把内容显示到终端
        )  # 结束本次调用或分组
