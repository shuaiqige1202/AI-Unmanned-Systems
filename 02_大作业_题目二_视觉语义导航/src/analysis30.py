"""复算视觉控制与整车实验数据。python3 src/analysis30.py --plots 可重绘图，需 Pillow 与 Noto Sans CJK。"""
import json, math, statistics as st, sqlite3,sys  # 导入记录处理、数学、统计、数据库和参数工具
from pathlib import Path  # 用路径对象拼接目录和文件名
base=Path(__file__).resolve().parents[1]  # 根据脚本位置确定项目根目录
root=base/'results'  # 定位保存的实验记录
def read(path):return [json.loads(x) for x in (root/path).read_text().splitlines()]  # 按行读取指定实验文件
def trace(i):return json.loads((root/f'final/{i:02}/trace.json').read_text())  # 根据编号读取最终批次的单次轨迹
def pos(path):return [x for x in read(path+'runs.jsonl') if x['correct']]  # 只筛选已判定正确的任务
def phases(r):  # 将总用时分解为不同阶段
    t=trace(r['id'])  # 读取本次逐帧记录
    a,b=[next(p['t'] for p in t if p['state']==k)for k in ['APPROACH','STOP']]  # 定位首次接近目标和首次停车的时刻
    return r['parse_s'],a,b-a,r['total_s']-r['parse_s']-b  # 依次返回解析、搜索、接近、停车收尾的时长
pairs=read('pairs.jsonl')  # 读取固定句对测试记录
assert len(pairs)==len(set(x['text'] for x in pairs))==30  # 检查三十条指令不重复
for f in (1,2,3):  # 依次比较三种表达方式
    g=[x for x in pairs if x['form']==f]  # 选出当前句式的数据
    print('句式',f,len(g),[(x['text'],x['pred'])for x in g if x['truth']!=x['pred']])  # 列出该句式的数量和错误预测
data=pos('final/')  # 只分析最终批次的成功记录
for k,a in [('bus',0),('dog',1.25),('orange',-1.25)]:  # 逐一指定类别及其参考角度
    g=[x for x in data if x['expected']==k]  # 按目标类别分组
    print(k,'阶段均值', [round(st.mean(v),5) for v in zip(*map(phases,g))])  # 按阶段分别求平均时间
    print('板心距离 航向偏差 激光距离', [round(st.mean(v),5)for v in zip(*[(r['distance_m'],abs(r['yaw']-a),trace(r['id'])[-1]['range_m'])for r in g])])  # 比较板心距离、朝向误差和末帧雷达读数
for path in ('','replay/','final/'):  # 分别处理三批实验
    g=pos(path)  # 取本批成功任务
    print(path,'距离通过数',[sum(r['distance_m']<v for r in g)for v in [1.15,1.16,1.17,1.35]],'解析均值',sum(r['parse_s']for r in g)/12,'导航均值',st.mean(r['total_s']-r['parse_s']for r in g))  # 比较距离门槛变化的影响，并分开统计解析与导航时间
with sqlite3.connect(next((root/'telemetry').glob('*.db3')).as_uri()+'?mode=ro',uri=True) as db:  # 只读打开话题数据库
    for topic,n,span in db.execute('select name,count(*),(max(timestamp)-min(timestamp))/1e9 from topics join messages on topics.id=messages.topic_id group by name'):  # 按话题查询消息数和首末时间差，纳秒转秒
        print(topic,n,span,(n-1)/span)  # 相邻消息间隔数除以时长得到平均频率
if '--plots' not in sys.argv:sys.exit()  # 未要求绘图时在统计后退出
from PIL import Image,ImageDraw,ImageFont  # 加载绘图、字体和图像工具
def plot(i,series,x0,x1,ticks,name):  # 定义上下两幅共用时间轴的图表
    im=Image.new('RGB',(1600,688),'white');d=ImageDraw.Draw(im)  # 创建白色画布和画笔
    font=ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc',38,index=2)  # 加载中文字体，防止图中文字缺失
    def label(x,y,s,an='lm',c='#223849'):d.text((x,y),str(s),font=font,fill=c,anchor=an)  # 统一绘制带锚点和颜色的标签
    X=lambda x:185+1320*(x-x0)/(x1-x0)  # 将时间映射为画布横坐标
    for j,(key,title,lo,hi,color) in enumerate(series):  # 依次取得曲线字段、标题、范围和颜色
        top=82+j*286  # 确定每幅子图的顶部位置
        Y=lambda y:top+178*(hi-y)/(hi-lo)  # 将数值转换为从上向下的像素位置
        label(184,top-48,title,c=color)  # 在曲线上方写标题
        for y in (hi,(hi+lo)/2,lo):  # 选取上中下三个刻度
            d.line((185,Y(y),1505,Y(y)),fill='#cdd9df',width=2);label(158,Y(y),f'{y:g}','rm')  # 绘制参考横线并标出数值
        pts=[]  # 新建或清空当前一段曲线的点集
        for p in trace(i):  # 按时间读取轨迹采样点
            if not x0<=p['t']<=x1: continue  # 忽略指定时间范围之外的样本
            if p[key] is None:  # 遇到没有数值的记录时断开折线
                if len(pts)>1:d.line(pts,fill=color,width=6)  # 至少有两个有效点才连接
                pts=[]  # 新建或清空当前一段曲线的点集
                continue  # 跳过本轮剩余操作，进入下一轮
            pts.append((X(p['t']),Y(p[key])))  # 将当前数据转换为像素坐标并保存
        d.line(pts,fill=color,width=6)  # 画出本段折线
        for x,y in pts:d.ellipse((x-5,y-5,x+5,y+5),fill=color)  # 为每个实际采样位置标上圆点
    for z in ticks:label(X(z),582,z,'mm')  # 依次标出时间轴刻度
    label(850,646,'导航时间（s）','mm')  # 说明横轴单位为秒
    im.save(base/'docs'/name)  # 把本张图保存到文档目录
plot(2,[('range_m','前向距离（m）',1,2.2,'#146d75'),('v','线速度指令（m/s）',0,.2,'#ab5329')],0,10,range(11),'距离速度.png')  # 比较靠近时的距离和前进速度
plot(3,[('yaw','航向角（rad）',-1.5,1.5,'#146d75'),('w','角速度指令（rad/s）',-.8,.8,'#ab5329')],0,14,range(0,15,2),'转向搜索.png')  # 展示车头方向与转向速度的变化
plot(15,[('confidence','目标置信度（未检出记为零）',0,1,'#146d75'),('v','线速度指令（m/s）',0,.2,'#ab5329')],6,7.5,[6,6.3,6.6,6.9,7.2,7.5],'短时失检.png')  # 查看短暂漏检期间的置信度和速度
im=Image.new('RGB',(1728,665),'white')  # 为分段时延图创建白底画布
draw=ImageDraw.Draw(im)  # 建立画笔
font=ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc',40,index=2)  # 加载较大的中文字体
def tag(x,y,t,anchor='mm',color='#213644'):  # 定义柱形图专用的文字标记函数
    draw.text((x,y),str(t),font=font,fill=color,anchor=anchor)  # 按位置、颜色和对齐方式绘制文字
tag(110,35,'时延（s）','lm')  # 标注纵轴单位是秒
for x,color,title in [(570,'#bc6b17','语言解析'),(950,'#136f73','搜索、接近与停车')]:  # 分别为语言解析和导航阶段设置图例
    draw.rectangle((x,14,x+38,52),fill=color);tag(x+54,34,title,'lm')  # 绘制色块并标注对应阶段
for j in (0,10,20,30):  # 纵轴每十秒一格
    y=550-13*j  # 按每秒十三像素计算纵坐标
    draw.line((112,y,1695,y),fill='#bed0d6',width=2);tag(82,y,j,'rm')  # 画水平参考线和刻度文字
for n,r in enumerate(pos('')):  # 依次为原始批次的成功任务画柱子
    x=184+n*131  # 按任务序号均匀分配横向位置
    top=550-13*r['total_s'];mid=550-13*r['parse_s']  # 由总耗时和解析耗时确定柱顶与分界线
    draw.rectangle((x-42,top,x+42,mid),fill='#136f73')  # 深绿色显示导航阶段所用时间
    draw.rectangle((x-42,mid,x+42,550),fill='#bc6b17')  # 棕色显示语言理解时间
    tag(x,top-30,format(r['total_s'],'.1f'));tag(x,584,format(r['id'],'02'))  # 标出总秒数和任务编号
tag(888,638,'任务编号')  # 标出横轴表示任务编号
im.save(base/'docs/论文时延.png')  # 将分段时延图保存供报告使用
