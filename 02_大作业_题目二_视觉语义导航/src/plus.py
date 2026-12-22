"""Controlled tabletop scenes: horizontal support and approximate vertical contact."""  # 通过横向覆盖和竖向接近判断展板上的桌面关系

import math  # 引入角度、距离和有限数判断工具
import re  # 导入正则表达式，匹配桌面描述


def parse_goal(parser, text):  # 把目标类别和附加条件组合成导航标签
    if "桌" not in text:  # 没有提到桌子时走普通分类流程
        return parser.parse(text)  # 直接返回语言解析器的分类
    if any(  # 以下任一条件满足即可触发分支
        t in text  # 检查当前词是否出现在指令里
        for t in (  # 逐个检查当前不支持的表达
            "不",  # 排除否定或含“不”的表达
            "别",  # 识别禁止动作的说法
            "取消",  # 取消任务时不设目的地
            "暂停",  # 暂停时不发起新导航
            "停止",  # 停止时不发起新导航
            "下",  # 保守排除桌下等表达，也可能误拒“停下”
            "左",  # 暂不判断左侧关系
            "右",  # 暂不判断右侧关系
            "前面",  # 暂不判断前方关系
            "后面",  # 暂不判断后方关系
            "旁边的",  # 邻近关系不能当成桌面支撑
            "和",  # 排除同时指定多个目标的表达
            "或",  # 排除需要二选一的表达
            "再",  # 不执行连续多个步骤
            "两个",  # 不处理数量为二的要求
            "没有",  # 不推断物体缺失关系
        )  # 结束本次调用或分组
    ):  # 条件或参数已写完，下面执行缩进部分
        return "unknown"  # 返回无法执行的标签，让控制端拒绝任务
    if not re.search(r"(有|放着|摆着|上放|上摆|带着|摆放|放了)", text):  # 缺少“有、放着”等关系描述就不猜测
        return "unknown"  # 返回无法执行的标签，让控制端拒绝任务
    if not any(k in text for k in ("水瓶", "矿泉水", "橙子", "橘子")):  # 桌面场景只接受水瓶、橙子及列出的别称
        return "unknown"  # 返回无法执行的标签，让控制端拒绝任务
    obj = parser.parse(text)  # 由语言模块判断物体类别
    return obj + "@table" if obj in ("bottle", "orange") else "unknown"  # 给支持的物体附上桌面条件，其余拒绝


def select(result, goal):  # 结合本帧检测结果筛出可导航的目标
    name, _, support = goal.partition("@")  # 按 @ 分隔，前面是物体，后面是附加条件
    items = [b for b in result.boxes if result.names[int(b.cls)] == name]  # 只保留类别名和指令相符的框
    if not support:  # 没有额外的桌面要求
        return [(b, None, float(b.conf)) for b in items]  # 直接用物体框和它的置信度，不需要配对
    pairs = []  # 先准备一个空的桌子与物品候选列表
    for table in result.boxes:  # 逐个检查画面中的检测框
        if result.names[int(table.cls)] != "dining table":  # 跳过类别不是餐桌的框
            continue  # 跳过本轮剩余操作，进入下一轮
        l, t, r, d = map(float, table.xyxy[0])  # 取餐桌检测框的四条边，坐标单位为像素
        for item in items:  # 让当前桌框逐一匹配所有目标物品
            x, y, u, v = map(float, item.xyxy[0])  # 取物品框的左、上、右、下边界
            if (  # 检查物品框是否满足下面的桌面位置条件
                l <= x  # 物品左边界不能超出桌框左侧
                and u <= r  # 物品右边界也要落在桌框内
                and -0.08 <= (v - t) / max(1, d - t) <= 0.40  # 底边与桌框顶部之差除以桌高，允许 −8% 至 40%，分母至少为 1
                and y < t + 0.18 * (d - t)  # 物品顶端须高于从桌框顶部向下 18% 的线，只能近似判断二维关系
            ):  # 条件或参数已写完，下面执行缩进部分
                pairs.append((table, item, min(float(item.conf), float(table.conf))))  # 导航瞄准桌子，配对分数取两个框中较低的置信度
    return pairs  # 交回全部合格配对，没有匹配则返回空列表


class Clearance:  # 记住通道是否被挡，防止距离抖动引起反复启停
    """Latch a near obstacle until three fresh, clear frontal scans."""  # 一旦遇到障碍，连续三次确认通畅才允许继续

    def __init__(self):  # 创建实例时设置初始值
        self.blocked = False  # 允许通行，后续仍要看雷达数据
        self.clear = 0  # 重置通畅计数，防止时断时续的空隙触发起步

    def update(self, nearest):  # 用最新雷达最近距离更新让行状态
        if nearest < 1.02:  # 前方物体近于 1.02 米时触发让行
            self.blocked = True  # 锁定停车状态，等通道连续恢复
            self.clear = 0  # 重置通畅计数，防止时断时续的空隙触发起步
        elif self.blocked:  # 已停车时才检查能否恢复
            self.clear = (  # 更新连续通畅的读数次数
                self.clear + 1 if math.isfinite(nearest) and nearest > 1.10 else 0  # 有效距离超过 1.10 米才累加，否则清零，和停车线相差 8 厘米
            )  # 结束本次调用或分组
            if self.clear >= 3:  # 连续三次通畅才解除停车
                self.blocked = False  # 允许通行，后续仍要看雷达数据
        return self.blocked  # 返回本轮是否仍需要让行
