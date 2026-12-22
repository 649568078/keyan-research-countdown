import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import os, queue, threading, time, shutil, json
from pathlib import Path
import monitor as m

def export(folders,target):
    copied=skip=0
    for name in folders:
        dest=target/name
        if dest.exists():
            skip+=1
            continue
        shutil.copytree(m.DATA/name,dest)
        copied+=1
    return f'复制完成，共 {copied} 条，跳过同名目录 {skip} 条'

class App:
    def __init__(self,root):
        self.root=root
        root.title('申报指南监控')
        root.geometry('1260x775')
        root.minsize(1120,650)
        root.option_add('*Font','{Microsoft YaHei UI} 10')
        style=ttk.Style()
        style.theme_use('clam')
        style.configure('.',font=('Microsoft YaHei UI',10),background='#f3f6fa')
        style.configure('Treeview',rowheight=32,background='white',fieldbackground='white',borderwidth=0)
        style.configure('Treeview.Heading',padding=6,background='#e3ebf5')
        style.configure('TButton',padding=(10,6))
        style.configure('Go.TButton',foreground='white',background='#126754')
        style.map('Go.TButton',background=[('active','#14836a'),('disabled','#90a6a1')])
        outer=ttk.Frame(root,padding=18)
        outer.pack(fill='both',expand=True)
        def row():
            r=ttk.Frame(outer)
            r.pack(fill='x',pady=4)
            return r
        def button(r,name,cmd,style='TButton'):
            b=ttk.Button(r,text=name,command=cmd,style=style)
            b.pack(side='left',padx=(0,7))
            return b
        r=row()
        ttk.Label(r,text='申报指南监控',font=('Microsoft YaHei UI',17,'bold'),foreground='#173653').pack(side='left')
        self.state=ttk.Label(r,text='未启动',foreground='#126754')
        self.state.pack(side='right')
        ttk.Label(row(),text='请在独立 Chrome 窗口登录并打开申报指南列表，清空查询框。可切换到其他窗口，请保持该窗口展开。').pack(side='left')
        r=row()
        self.check=button(r,'刷新列表',lambda:self.launch(False,False),'Go.TButton')
        self.start=button(r,'开始监控',lambda:self.launch(False,True))
        self.once=button(r,'下载全部未完成',lambda:self.launch(True,False))
        self.chosen=button(r,'下载选中',lambda:self.launch(True,False,True))
        self.halt=button(r,'停止',self.cancel)
        self.halt.config(state='disabled')
        button(r,'复制选中项目…',self.copy)
        button(r,'本地目录',lambda:os.startfile(m.DATA))
        r=row()
        ttk.Label(r,text='监控间隔（分钟）').pack(side='left')
        self.minutes=tk.StringVar(value='30')
        ttk.Spinbox(r,from_=1,to=1440,width=5,textvariable=self.minutes).pack(side='left',padx=6)
        ttk.Label(r,text='监控只查列表。手动下载会停止定时检查。').pack(side='left')
        self.progress=ttk.Progressbar(r,length=260)
        self.progress.pack(side='right')
        self.ratio=ttk.Label(r)
        self.ratio.pack(side='right',padx=10)
        r=row()
        self.summary=ttk.Label(r,foreground='#173653',font=('Microsoft YaHei UI',11,'bold'))
        self.summary.pack(side='left')
        self.filter=tk.StringVar(value='全部')
        filt=ttk.Combobox(r,textvariable=self.filter,state='readonly',width=10,values=['全部','申报指南','非指南','未完成','待下载','下载中','已下载','失败'])
        filt.pack(side='right')
        self.search=tk.StringVar()
        ttk.Entry(r,textvariable=self.search,width=22).pack(side='right',padx=8)
        ttk.Label(r,text='搜索标题').pack(side='right')
        grid=ttk.Frame(outer)
        grid.pack(fill='both',expand=True,pady=5)
        t=self.table=ttk.Treeview(grid,columns=('state','day','title','files','saved'),show='headings')
        for key,label,width in zip(t['columns'],('状态','发布日期','指南名称','附件数','保存时间'),(87,112,480,75,190)):
            t.heading(key,text=label)
            t.column(key,width=width,anchor='w' if key=='title' else 'center',stretch=key=='title')
        for tag,color in [('已下载','#126754'),('失败','#bd362d'),('下载中','#1264bc'),('待下载','#865516'),('非指南','#808795')]:
            t.tag_configure(tag,foreground=color)
        bar=ttk.Scrollbar(grid,command=t.yview)
        bar.pack(side='right',fill='y')
        t.config(yscrollcommand=bar.set)
        t.pack(fill='both',expand=True)
        t.bind('<Double-1>',self.open_item)
        t.bind('<<TreeviewSelect>>',self.describe)
        self.detail=ttk.Label(row(),text='双击打开项目目录，按 Ctrl 或 Shift 多选，Ctrl+A 全选当前列表。',wraplength=980)
        self.detail.pack(side='left')
        t.bind('<Control-a>',lambda e:t.selection_set(t.get_children()))
        self.log=tk.Text(outer,height=5,bg='#152e44',fg='#eef6ff',relief='flat',padx=9,pady=6,state='disabled')
        self.log.pack(fill='x')
        self.settings=m.ROOT/'设置.json'
        if self.settings.exists():
            m.DOWNLOADS=Path(json.loads(self.settings.read_text('utf8'))['downloads'])
        r=row()
        button(r,'指定 Chrome 现用下载目录',self.pick)
        self.source=ttk.Label(r,text=str(m.DOWNLOADS))
        self.source.pack(side='left')
        self.db=m.database()
        self.db.execute('CREATE TABLE IF NOT EXISTS listing(title TEXT,published TEXT,position INTEGER,PRIMARY KEY(title,published))')
        m.DATA.mkdir(exist_ok=True)
        self.q=queue.Queue()
        self.active=''
        self.busy=False
        self.timer=None
        self.items={}
        self.filter.trace_add('write',self.refresh)
        self.search.trace_add('write',self.refresh)
        self.refresh()
        self.write('本地保存到 '+str(m.DATA)+'，只有手动复制才会写入其他目标目录。')
        root.after(250,self.poll)
        root.protocol('WM_DELETE_WINDOW',self.exit)

    def describe(self,event):
        keys=self.table.selection()
        if keys and keys[0] in self.items:
            title,folder,err=self.items[keys[0]]
            self.detail.config(text=f'已选 {len(keys)} 条    '+title+('  '+err if err else ''))

    def refresh(self,*args):
        counts=dict.fromkeys(['已下载','待下载','下载中','失败','非指南'],0)
        self.items={}
        t=self.table
        shown=[]
        for key,title,day,folder,num,saved,error in self.db.execute('SELECT g.rowid,g.* FROM guides g LEFT JOIN listing l USING(title,published) ORDER BY l.position IS NULL,l.position,g.published DESC'):
            done=saved and m.complete(folder)
            status='非指南' if '申报指南' not in title else '已下载' if done else '下载中' if title==self.active else '失败' if error else '待下载'
            counts[status]+=1
            f=self.filter.get()
            if self.search.get() not in title:continue
            if f=='申报指南' and status=='非指南':continue
            if f=='未完成' and (done or status=='非指南'):continue
            if f not in ('全部','申报指南','未完成',status):continue
            key=str(key)
            self.items[key]=(title,folder if done else None,error)
            values=(status,day,title,num if done else '',saved if done else '')
            if t.exists(key):t.item(key,values=values,tags=(status,))
            else:t.insert('','end',iid=key,values=values,tags=(status,))
            shown.append(key)
        for k in t.get_children():
            if k not in self.items:t.delete(k)
        t.set_children('',*shown)
        total=sum(counts.values())-counts['非指南']
        self.progress.config(maximum=max(total,1),value=counts['已下载'])
        self.ratio.config(text=f"指南已下载 {counts['已下载']} / {total}")
        self.summary.config(text=f'全部 {sum(counts.values())}   申报指南 {total}    '+'     '.join(f'{k} {v}' for k,v in counts.items()))

    def write(self,s):
        self.log.config(state='normal')
        self.log.insert('end',time.strftime('%H:%M:%S  ')+s+'\n')
        self.log.see('end')
        self.log.config(state='disabled')

    def pick(self):
        if self.busy:return
        p=filedialog.askdirectory(title='选择 Chrome 已设置的下载目录')
        if p:
            m.DOWNLOADS=Path(p)
            self.settings.write_text(json.dumps({'downloads':p}),encoding='utf8')
            self.source.config(text=p)

    def open_item(self,event):
        key=self.table.identify_row(event.y)
        if key and self.items[key][1]:os.startfile(m.DATA/self.items[key][1])

    def copy(self):
        folders=[self.items[k][1] for k in self.table.selection() if self.items[k][1]]
        if not folders:return messagebox.showinfo('复制','请先选中已下载的项目。')
        dest=filedialog.askdirectory(title=f'复制 {len(folders)} 条到…（跳过同名目录）')
        if not dest:return
        if Path(dest).resolve().is_relative_to(m.DATA.resolve()):return messagebox.showerror('复制','请选择已下载目录以外的位置。')
        def job():
            try:self.q.put(export(folders,Path(dest)))
            except Exception as e:self.q.put('复制失败 '+str(e))
        threading.Thread(target=job).start()

    def launch(self,fetch,repeat,only=False):
        selected=None
        if only:
            selected={(self.items[k][0],self.table.item(k,'values')[1]) for k in self.table.selection() if not self.items[k][1] and '申报指南' in self.items[k][0]}
            if not selected:return messagebox.showinfo('下载选中','请先选中待下载或失败的申报指南。')
        try:
            interval=int(self.minutes.get())
            if not 1<=interval<=1440:raise ValueError
        except ValueError:return messagebox.showwarning('间隔','请输入 1 到 1440 分钟')
        if fetch and not m.DOWNLOADS.is_dir():return messagebox.showwarning('下载目录','请指定 Chrome 当前下载目录。')
        if fetch and not messagebox.askokcancel('确认本次任务',(f'本次下载选中的 {len(selected)} 条。' if only else '本次下载全部未完成的指南。')+'\n\n'+'指南带实名水印，仅供申报参考，严禁转载发布。\n\n'+m.NOTICE+'。\n\n确认后，本次运行将自动勾选上述提示并下载。'):return
        if self.timer:
            self.root.after_cancel(self.timer)
            self.timer=None
        m.stop.clear()
        self.busy=True
        for b in (self.start,self.check,self.once,self.chosen):b.config(state='disabled')
        self.halt.config(state='normal')
        def worker():
            try:
                with m.a.UIAutomationInitializerInThread():
                    while not m.stop.is_set():
                        self.q.put('正在检查指南列表')
                        m.scan(self.q.put,fetch,selected)
                        if not repeat or m.stop.is_set():break
                        self.q.put(interval)
                        break
            except Exception as e:self.q.put('已中断。'+str(e))
            finally:self.q.put(None)
        threading.Thread(target=worker,daemon=True).start()

    def cancel(self):
        m.stop.set()
        if self.timer:
            self.root.after_cancel(self.timer)
            self.timer=None
            self.halt.config(state='disabled')
            self.state.config(text='已停止')
            return
        self.state.config(text='正在停止，等待当前操作完成')

    def exit(self):
        if self.busy:self.cancel()
        else:self.root.destroy()

    def poll(self):
        while not self.q.empty():
            s=self.q.get()
            if isinstance(s,int):
                if not m.stop.is_set():
                    self.timer=self.root.after(s*60000,lambda:self.launch(False,True))
                    self.write(f'监控中，{s} 分钟后再次检查。启动下载会停止定时检查。')
            elif s is None:
                self.busy=False
                self.active=''
                for b in (self.start,self.check,self.once,self.chosen):b.config(state='normal')
                self.halt.config(state='disabled')
                self.state.config(text='已停止' if m.stop.is_set() else '空闲')
                if self.timer:
                    self.halt.config(state='normal')
                    self.state.config(text='监控中，等待下次检查')
            else:
                self.write(s)
                if not s.startswith('复制'):
                    self.active=s[3:] if s.startswith('下载 ') else ''
                    self.state.config(text='正在下载' if self.active else s[:38])
            self.refresh()
        self.root.after(250,self.poll)

if __name__=='__main__':
    root=tk.Tk()
    app=App(root)
    import sys
    if len(sys.argv)==3 and sys.argv[1]=='--select':
        keys=[k for k in sys.argv[2].split(',') if k in app.items]
        if keys:
            app.table.selection_set(keys)
            root.after(200,lambda:app.table.see(keys[-1]))
    root.mainloop()
