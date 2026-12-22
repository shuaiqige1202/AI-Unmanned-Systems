"""视觉语义导航桌面端，仿真在独立进程中运行。"""
import os, json, ast, io, time, tempfile, subprocess, signal, fcntl
from pathlib import Path
import tkinter as tk
from PIL import Image, ImageTk

ROOT = Path(__file__).resolve().parents[1]
NAVY, BLUE, PAPER, GREY = '#122342','#2558d9','#f0f4fa','#526782'
FONT = 'Noto Sans CJK SC'
TASKS = ['去有水瓶的桌子旁','去放着橙子的桌子旁','请到小狗展板前','带我去看公共汽车']
PHASE = {'SEARCH':'转向搜索','VERIFY':'确认目标','APPROACH':'靠近目标','STOP':'确认停车','YIELD':'停车让行',
         'arrived':'已到达目标','timeout':'导航超时','lost':'目标丢失','not_found':'未找到目标','rejected':'指令未执行，请换个说法'}

def label(parent, text, size=12, color=NAVY, bold=False):
    return tk.Label(parent,text=text,font=(FONT,-size,'bold' if bold else 'normal'),
                    fg=color,bg=parent['bg'],anchor='w',bd=0,padx=0,pady=0)

class Console:
    def __init__(self, root):
        self.root = root
        self.proc = None
        self.closing = False
        self.listening = False
        root.title('航迹  /  视觉语义导航控制台')
        root.configure(bg=PAPER)
        root.geometry('1080x730')
        root.minsize(940,640)
        root.protocol('WM_DELETE_WINDOW',self.close)
        header=tk.Frame(root,bg=NAVY,height=70)
        header.pack(fill='x')
        header.pack_propagate(False)
        mark=tk.Canvas(header,width=40,height=40,bg=NAVY,highlightthickness=0)
        mark.pack(side='left',padx=(24,12))
        mark.create_oval(2,2,38,38,outline='#779bff',width=2)
        mark.create_polygon(9,27,29,8,24,34,19,23,fill='#a6f4d7')
        label(header,'航迹    /    视觉语义导航',22,'white',True).pack(side='left')
        label(header,'ROS 2    ·    Gazebo 仿真',15,'#b8cbed').pack(side='right',padx=26)
        body=tk.Frame(root,bg=PAPER)
        body.pack(fill='both',expand=True,padx=22,pady=20)
        left=tk.Frame(body,bg='white',width=320)
        left.pack(side='left',fill='y',padx=(0,18))
        left.pack_propagate(False)
        label(left,'导航任务',21,NAVY,True).pack(fill='x',padx=20,pady=(17,2))
        label(left,'选择目标后自动启动仿真',14,GREY).pack(fill='x',padx=20,pady=(0,12))
        self.buttons=[]
        for i,text in enumerate(TASKS,1):
            b=self.button(left,f'  0{i}     {text}',lambda t=text:self.start(t),'#eaf0ff',BLUE)
            b.configure(anchor='w')
        label(left,'自定义指令',16,NAVY,True).pack(fill='x',padx=20,pady=(16,7))
        self.entry=tk.Entry(left,font=(FONT,-17),relief='flat',highlightthickness=1,
                            highlightbackground='#bdcbe0',highlightcolor=BLUE,fg=NAVY)
        self.entry.pack(fill='x',padx=20,ipady=7)
        self.entry.insert(0,'去找橙子展板')
        self.entry.bind('<Return>',lambda e:self.start(self.entry.get()))
        self.button(left,'开始导航   →',lambda:self.start(self.entry.get()),BLUE,'white')
        self.voice_btn=self.button(left,'语音导航 · 说完自动出发',self.listen,'#a0f0d8',NAVY)
        self.stop_btn=self.button(left,'停止任务',self.stop,'#ffe9e4','#b33223')
        self.buttons.pop()
        self.stop_btn.configure(state='disabled')

        right=tk.Frame(body,bg='white')
        right.pack(fill='both',expand=True)
        top=tk.Frame(right,bg='white')
        top.pack(fill='x',padx=18,pady=12)
        label(top,'车载相机',18,NAVY,True).pack(side='left')
        self.status=label(top,'待命',16,BLUE,True)
        self.status.pack(side='right')
        metrics=tk.Frame(right,bg='white')
        metrics.pack(side='bottom',fill='x',pady=10)
        self.values=[]
        self.titles=[]
        for title in ('雷达距离 / m','线速度 / m/s','置信度','导航用时 / s'):
            col=tk.Frame(metrics,bg='white')
            col.pack(side='left',expand=True)
            self.titles.append(label(col,title,13,GREY))
            self.titles[-1].pack()
            val=label(col,'—',21,NAVY,True)
            val.pack()
            self.values.append(val)
        self.caption=label(right,'等待指令',15,'#d8e6ff')
        self.caption.configure(bg=NAVY,padx=16,pady=8)
        self.caption.pack(side='bottom',fill='x')
        self.canvas=tk.Canvas(right,bg='#101c32',highlightthickness=0)
        self.canvas.pack(fill='both',expand=True)
        self.img=None
        self.hint='选择左侧任务，查看实时画面'
        self.canvas.bind('<Configure>',lambda e:self.paint())
        root.bind('<Escape>',lambda e:self.stop())

    def button(self,parent,text,fn,bg,fg):
        b=tk.Button(parent,text=text,command=fn,font=(FONT,-16,'bold'),bg=bg,fg=fg,
                    relief='flat',bd=0,cursor='hand2',activebackground='#c6dafd',activeforeground=NAVY)
        b.pack(fill='x',padx=20,pady=4,ipady=3)
        self.buttons.append(b)
        return b

    def paint(self):
        c=self.canvas
        w,h=c.winfo_width(),c.winfo_height()
        c.delete('all')
        if self.img is not None:
            scale=min(w/self.img.width,h/self.img.height)
            self.photo=ImageTk.PhotoImage(self.img.resize((max(1,int(self.img.width*scale)),max(1,int(self.img.height*scale)))))
            c.create_image(w/2,h/2,image=self.photo)
            return
        x,y=w//2,h//2-22
        for r in (42,74,106,138):
            c.create_oval(x-r,y-r,x+r,y+r,outline='#243b59')
        c.create_arc(x-105,y-105,x+105,y+105,start=61,extent=58,fill='#1c4067',outline='#2d5982')
        c.create_polygon(x,y-24,x-17,y+19,x,y+10,x+17,y+19,fill='#9bf4d2')
        c.create_text(x,y+73,text=self.hint,fill='white',font=(FONT,-17,'bold'))

    def listen(self,sample=None):
        # 离线识别进程只输出纠正后的文字，录音不写入磁盘。
        if self.proc: return
        self.cancel=False
        self.listening=True
        self.started=time.monotonic()
        self.img=None
        self.hint='请说目的地，例如“去有水瓶的桌子旁”'
        self.paint()
        for v in self.values: v.config(text='—')
        for b in self.buttons+[self.entry]: b.config(state='disabled')
        self.stop_btn.config(state='normal')
        self.caption.config(text='识别成功后自动导航，点击停止任务可取消')
        args=['python3','src/voice.py']
        if sample: args.append(sample)
        self.proc=subprocess.Popen(args,cwd=ROOT,env=os.environ.copy(),
            stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,start_new_session=True)
        self.voice_poll()

    def voice_poll(self):
        elapsed=time.monotonic()-self.started
        if self.proc.poll() is None:
            if elapsed>18:
                self.stop()
            if not self.cancel:
                self.status.config(text=f'请说话   {5-int(elapsed)} 秒' if elapsed<5 else '正在识别语音')
            self.root.after(100,self.voice_poll)
            return
        text,err=self.proc.communicate()
        ok=self.proc.returncode==0
        self.proc=None
        self.listening=False
        for b in self.buttons+[self.entry]: b.config(state='normal')
        self.stop_btn.config(state='disabled')
        if self.closing:
            self.root.destroy()
            return
        text=text.strip()
        if self.cancel or not ok or not text:
            self.hint='已取消' if self.cancel else ('没有听清，请重试' if '未识别' in err else '录音失败，请检查麦克风')
            self.status.config(text='未启动导航')
            self.caption.config(text='点击语音导航可重新说话')
            self.paint()
            return
        self.entry.delete(0,'end')
        self.entry.insert(0,text)
        self.start(text)  # 与手动输入共用语义解析和仿真控制流程

    def start(self,text):
        if self.proc: return
        text=text.strip()
        if not text or len(text)>96 or text.startswith('-'):
            self.status.config(text='请输入 1 至 96 字中文指令')
            return
        # 避免两个控制台同时连接同一仿真端口
        self.lock=open(ROOT/'导航控制台.sh','r')
        try:
            fcntl.flock(self.lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            self.lock.close()
            self.status.config(text='另一窗口正在导航')
            return
        self.folder=Path(tempfile.mkdtemp(prefix='nav_panel_'))
        self.log=self.folder/'task.log'
        self.cancel=False
        self.result=None
        self.started=time.monotonic()  # 在首次刷新之前记录本轮启动时间
        self.stamp=None
        self.img=None
        self.hint='正在启动 Gazebo 和本地模型…'
        self.paint()
        self.titles[3].config(text='导航用时 / s')
        for v in self.values: v.config(text='—')
        for b in self.buttons+[self.entry]: b.config(state='disabled')
        self.stop_btn.config(state='normal')
        self.status.config(text='正在准备仿真')
        self.caption.config(text='指令    '+text)
        script='增强演示.sh' if any(k in text for k in ('桌','水瓶','矿泉水','瓶装水')) else '启动演示.sh'
        with self.log.open('w') as output:
            self.proc=subprocess.Popen(['/bin/bash',script,text],cwd=ROOT,stdout=output,stderr=subprocess.STDOUT,
                env=dict(os.environ,NAV_PANEL_DIR=str(self.folder)),start_new_session=True)
        self.poll()

    def poll(self):
        # 定时读取最新帧，不在界面线程等待模型计算
        code=self.proc.poll()
        live=self.folder/'live'
        if not self.cancel and live.exists() and live.stat().st_mtime_ns!=self.stamp:
            self.stamp=live.stat().st_mtime_ns  # 只刷新新到达的相机帧
            data,jpg=live.read_bytes().split(b'\n',1)
            row=json.loads(data)
            self.img=Image.open(io.BytesIO(jpg)).convert('RGB')
            self.paint()
            self.status.config(text=PHASE.get(row['state'],row['state']))
            for v,n in zip(self.values,[row['range_m'],row['v'],row['confidence'] or None,row['t']]):
                v.config(text='—' if n is None else f'{n:.2f}')
        if code is None:
            if not self.cancel and self.img is None:
                self.status.config(text=f'启动与解析中   {time.monotonic()-self.started:.0f} s')
            self.root.after(65,self.poll)
            return
        for line in self.log.read_text(errors='replace').splitlines():
            if line.startswith("{'id':"):
                try: self.result=ast.literal_eval(line)
                except (ValueError,SyntaxError): pass
        if self.cancel:
            msg='任务已停止'
        elif code or not self.result:
            msg='启动失败，请检查日志'
            self.caption.config(text=str(self.log))
        else:
            msg=PHASE.get(self.result['state'],self.result['state'])
            self.titles[3].config(text='解析 + 导航 / s')
            self.values[3].config(text=f"{self.result['total_s']:.2f}")
        self.status.config(text=msg)
        if self.img is None:
            self.hint=msg
            self.paint()
        else:
            self.caption.config(text='末帧   /   '+self.caption['text'])
        self.proc=None
        self.lock.close()
        for b in self.buttons+[self.entry]: b.config(state='normal')
        self.stop_btn.config(state='disabled')
        if self.closing: self.root.destroy()

    def stop(self):
        if self.proc and not self.cancel:
            self.cancel=True
            self.status.config(text='正在取消语音' if self.listening else '正在停止仿真')
            try: os.killpg(self.proc.pid,signal.SIGINT)
            except ProcessLookupError: pass

    def close(self):
        if self.proc:
            self.closing=True
            self.stop()
        else: self.root.destroy()

if __name__=='__main__':
    root=tk.Tk()
    Console(root)
    root.mainloop()
