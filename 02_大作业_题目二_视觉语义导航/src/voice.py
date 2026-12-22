"""Local Vosk Mandarin input, one utterance, no microphone data written to disk."""  # 本地识别一句普通话，麦克风音频不写入磁盘

import subprocess, json, sys, wave, os  # 导入音频处理、外部命令和系统工具
from vosk import Model, KaldiRecognizer, SetLogLevel  # 引入 Vosk 中文语音识别组件


def recognize(source=""):  # 有文件则读录音，否则使用默认麦克风
    SetLogLevel(-1)  # 减少识别库打印的日志
    model = Model("models/vosk-model-small-cn-0.22")  # 加载本地中文小模型
    rec = KaldiRecognizer(model, 16000)  # 按每秒 16000 个采样点创建识别器
    if source:  # 检查是否提供音频文件
        pcm = subprocess.check_output(  # 执行音频转换并从标准输出读取原始音频
            [  # 下面按顺序列出这一组参数或消息
                "ffmpeg",  # 调用 FFmpeg 处理音频
                "-v",  # 下一项指定日志级别
                "error",  # 只显示错误信息
                "-i",  # 下一项指定输入来源
                source,  # 读取用户传入的录音路径
                "-t",  # 限制音频时长
                "12",  # 文件最长处理十二秒
                "-ac",  # 指定音频通道数
                "1",  # 统一转成单声道
                "-ar",  # 指定音频采样率
                "16000",  # 与识别器的 16 千赫兹采样率一致
                "-f",  # 指定音频输入或输出格式
                "s16le",  # 每个采样点为小端有符号 16 位整数
                "-",  # 通过标准输出传送音频，不保存录音文件
            ]  # 结束此处的列表或筛选范围
        )  # 结束本次调用或分组
    else:  # 没有音频路径时，改从默认麦克风短时采集
        print("请在五秒内说出目的地。", file=sys.stderr, flush=True)  # 把提示发到错误流，避免混入识别文本
        pcm = subprocess.check_output(  # 执行音频转换并从标准输出读取原始音频
            [  # 下面按顺序列出这一组参数或消息
                "ffmpeg",  # 调用 FFmpeg 处理音频
                "-v",  # 下一项指定日志级别
                "error",  # 只显示错误信息
                "-f",  # 指定音频输入或输出格式
                "pulse",  # 通过 PulseAudio 读取麦克风
                "-i",  # 下一项指定输入来源
                "default",  # 使用系统默认录音设备
                "-af", "volume=12dB,alimiter=limit=0.95",  # 仅放大本次麦克风输入并限制峰值
                "-t",  # 限制音频时长
                "5",  # 只采集五秒钟
                "-ac",  # 指定音频通道数
                "1",  # 统一转成单声道
                "-ar",  # 指定音频采样率
                "16000",  # 与识别器的 16 千赫兹采样率一致
                "-f",  # 指定音频输入或输出格式
                "s16le",  # 每个采样点为小端有符号 16 位整数
                "-",  # 通过标准输出传送音频，不保存录音文件
            ],  # 列表作为一个参数传入
            timeout=10,  # 十秒内没有完成就终止等待
        )  # 结束本次调用或分组
    parts = []  # 分段收集识别结果
    for start in range(0, len(pcm), 4000):  # 每次读取 4000 字节，约八分之一秒
        if rec.AcceptWaveform(pcm[start : start + 4000]):  # 识别器判断一段语音是否结束
            parts.append(json.loads(rec.Result())["text"])  # 提取这一段识别出的文字
    parts.append(json.loads(rec.FinalResult())["text"])  # 取出最后尚未提交的片段
    return "".join("".join(parts).split())  # 拼接各段文本并去掉空白


def normalize(msg):  # 对识别出的文字做有限纠错
    # Only restore the homophone when a table request gives the necessary context.
    if "桌" in msg:  # 仅当句子提到桌子时才纠正同音词
        msg = msg.replace("有水平的桌", "有水瓶的桌")  # 修正已观察到的“水平”和“水瓶”混淆
    return msg  # 返回处理后的指令


if __name__ == "__main__":  # 仅在直接运行脚本时执行下方入口
    msg = recognize(sys.argv[1] if len(sys.argv) > 1 else "")  # 有参数就读文件，无参数则用麦克风
    if not msg:  # 判断是否没有识别到文字
        sys.exit("未识别到指令，保持停车")  # 以错误状态退出，阻止启动导航
    print(normalize(msg))  # 输出处理好的指令给启动脚本
