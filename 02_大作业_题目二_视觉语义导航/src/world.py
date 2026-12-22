"""用 Gazebo 原生材质把样图放在三个可测距展板上。"""

import os, math, sys, shutil  # 导入系统、几何、命令行和文件操作工具
from pathlib import Path  # 用路径对象拼接目录和文件名
from PIL import Image  # 使用 Pillow 读取并缩放展板图片

folder = Path(sys.argv[1]).resolve()  # 将输出文件夹转为绝对路径
folder.mkdir(exist_ok=True, parents=True)  # 创建场景及材质输出目录
world = [  # 逐段构建 Gazebo 场景描述
    '<sdf version="1.6"><world name="default"><include><uri>model://ground_plane</uri></include><include><uri>model://sun</uri></include><scene><shadows>false</shadows></scene>'  # 加入地面、太阳并关闭阴影
]  # 结束此处的列表或筛选范围
materials = []  # 收集不同展板的材质定义
extra = os.getenv("NAV_TABLES") == "1"  # 用环境变量决定是否启用桌面场景
if extra:  # 仅增强版加入可移动障碍
    world.append(  # 向场景中加入模型描述
        '<model name="crossing"><static>true</static><pose>-2 -2 .22 0 0 0</pose><link name="barrier"><collision name="col"><geometry><box><size>.25 .25 .44</size></box></geometry></collision><visual name="bar"><geometry><box><size>.25 .25 .44</size></box></geometry><material><ambient>1 0.1 0 1</ambient></material></visual></link></model>'  # 定义带碰撞体的红色长方体，初始放在通道外
    )  # 结束本次调用或分组
for name, angle in zip(  # 依次取出展板名称和摆放方位
    ["floor", "on", "fruit"] if extra else ["bus", "dog", "fruits"], [0, 1.25, -1.25]  # 两套场景都用正前、左、右三个固定角度
):  # 条件或参数已写完，下面执行缩进部分
    im = Image.open(  # 打开当前展板的图片
        f"config/tables/{name}.png" if extra else f"config/photos/{name}.jpg"  # 根据场景选择桌面图片或基准照片
    ).convert("RGB")  # 统一转成三通道彩色图
    im.thumbnail((768, 768))  # 保持比例缩小到 768 像素以内
    im.save(folder / f"{name}.jpg", quality=96)  # 保存高质量纹理图供 Gazebo 加载
    materials.append(  # 添加一份展板材质
        f"material Gallery/{name}\n{{\n technique\n {{\n  pass\n  {{\n   lighting off\n   texture_unit\n   {{\n    texture {name}.jpg\n   }}\n  }}\n }}\n}}"  # 关闭纹理光照并指定图片文件
    )  # 结束本次调用或分组
    x, y = 2 * math.cos(angle), 2 * math.sin(angle)  # 把半径两米和角度换成平面坐标
    width = 0.75 * im.width / im.height  # 按原图宽高比计算宽度，展板高 0.75 米
    world.append(  # 以下四行是模型字符串，依次指定位置、碰撞体、可见外形和照片材质
        f"""<model name="{name}"><static>true</static><pose>{x} {y} {0.19 if extra else 0.29} 0 0 {angle}</pose><link name="sign">
    <collision name="col"><geometry><box><size>.03 {width} .75</size></box></geometry></collision>
    <visual name="art"><geometry><box><size>.03 {width} .75</size></box></geometry>
    <material><script><uri>{folder.as_uri()}</uri><name>Gallery/{name}</name></script></material></visual></link></model>"""  # 结束展板描述，材质把对应的照片贴到展板表面
    )  # 结束本次调用或分组
(folder / "art.material").write_text("\n".join(materials))  # 保存所有展板的材质脚本
(folder / "gallery.world").write_text("\n".join(world + ["</world></sdf>"]))  # 补上场景结束标签并写出世界文件
