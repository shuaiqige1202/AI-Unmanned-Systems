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
            'root ::= "公交车" | "狗" | "橙子" | "水瓶" | "其他"', verbose=False  # 只允许生成这五个中文答案，不能随意生成控制命令
        )  # 结束本次调用或分组

    def parse(self, text):  # 输入一句中文，返回系统内部目标标签
        # 单目的地协议。含否定、取消或多个已知类别时要求重新表述。
        text = "".join(text.split())  # 去掉空格和换行，减少文字格式干扰
        if not text or len(text) > 96 or any(w in text for w in  # 拒绝空文本、超过 96 字符或命中禁止词的文本
                ("不要", "别去", "别动", "不去", "不要去", "取消", "暂停", "停止", "不想", "不要动", "别靠近", "不用", "别找")):  # 列出停止、取消和否定动作的常用表达
            return "unknown"  # 返回无法执行的标签，让控制端拒绝任务
        groups = (("公交", "大巴", "巴士", "公共汽车"), ("犬", "狗"),  # 把车和狗的不同叫法分别归为一组
                  ("橙", "橘"), ("水瓶", "矿泉水", "瓶装水"))  # 再补充水果和瓶子的同义词组
        if sum(any(w in text for w in g) for g in groups) > 1:  # 同时命中多个类别就拒绝，避免猜错目的地
            return "unknown"  # 返回无法执行的标签，让控制端拒绝任务
        text = (  # 在推理前统一部分口语表达
            text.replace("巴士", "公交车").replace("狗狗", "狗").replace("矿泉水瓶", "水瓶")  # 统一巴士、狗狗和矿泉水瓶的称呼
            .replace("瓶装水", "水瓶").replace("展区", "展板")  # 统一瓶装水和展区的叫法
            .replace("大巴车", "公交车")  # 把大巴车归到公交车
            .replace("小狗", "狗")  # 简化带修饰词的狗类名称
            .replace("旁停下", "展示区")  # 把特定停车措辞改成地点提示，属于人工规则
            .replace("那边", "附近")  # 将口语方位改成常见表达
        )  # 结束本次调用或分组
        system = "从导航要求中提取物体名，选择最匹配的一项。仅回答公交车、狗、橙子、水瓶、其他。巴士和大巴是公交车，犬是狗，橘子是橙子。"  # 系统提示告诉模型分类范围和同义词
        messages = [dict(role="system", content=system)]  # 先放入分类规则，作为模型的任务说明
        for example, label in [  # 在提示中加入示例供模型参考，不更新模型权重
            ("到大巴附近", "公交车"),  # 示范大巴对应公交车
            ("前往巴士站", "公交车"),  # 示范巴士站按公交车理解
            ("我想去找橘子", "橙子"),  # 示范橘子归到橙子
            ("去犬的照片那里", "狗"),  # 示范犬和狗是同类
            ("请在狗的图案旁停车", "狗"),  # 示范从停车请求中提取狗
            ("去水瓶附近", "水瓶"),  # 示范水瓶是有效类别
            ("去找桌子", "其他"),  # 示范单独找桌子不属于四个目标
            ("停止行驶", "其他"),  # 示范停止指令不产生可导航目标
        ]:  # 按上方各项依次执行下方循环
            messages.extend(  # 将一组示例问答补进上下文
                [  # 下面按顺序列出这一组参数或消息
                    dict(role="user", content=example),  # 模拟用户的示例指令
                    dict(role="assistant", content=label),  # 给出示例对应的标准答案
                ]  # 结束此处的列表或筛选范围
            )  # 结束本次调用或分组
        messages.append(dict(role="user", content=text))  # 末尾加入本轮真正要解析的句子
        reply = self.model.create_chat_completion(  # 调用本地模型生成分类结果
            messages=messages, grammar=self.grammar, temperature=0, max_tokens=8  # 限定输出语法，温度为零，最多生成八个词元
        )  # 结束本次调用或分组
        return {  # 开始把模型给出的中文答案转换为程序标签
            "公交车": "bus",  # 公交车对应 YOLO 类别 bus
            "狗": "dog",  # 狗对应 dog
            "橙子": "orange",  # 橙子对应 orange
            "水瓶": "bottle",  # 水瓶对应 bottle
            "其他": "unknown",  # 其他类别交给拒绝分支
        }.get(reply["choices"][0]["message"]["content"].strip(), "unknown")  # 读出首个回答，去掉首尾空白，查不到就返回未知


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
