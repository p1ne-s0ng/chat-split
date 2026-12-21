"""Optional submit hook and standalone on-demand picker."""
import sys, json, time
from pathlib import Path

TRIGGER='::split'
TRIGGERS=(TRIGGER,'：：split')

_notify=False

def notify_parent(message):
    global _notify
    if _notify:
        _notify=False
        try:print(json.dumps(message),flush=True)
        except OSError:pass

def estimate(rows):
    # Visible text only. Heuristic for mixed Chinese/English, never a billing figure.
    sums=[0]
    for _,_,messages in rows:
        n=0
        for _,s,_ in messages:
            a=len(s.encode('ascii','ignore'))
            n+=a/4+len(s)-a
        sums.append(sums[-1]+n)
    return sums

def choose(rows,targets,client=None,manual=False):
    import tkinter as tk
    from tkinter import ttk, messagebox, filedialog, simpledialog
    import engine
    from datetime import datetime
    if sys.platform=='win32':
        import ctypes
        # Render at system DPI instead of stretching a low-resolution bitmap.
        ctypes.windll.user32.SetProcessDPIAware()
    ui=tk.Tk()
    scale=ui.winfo_fpixels('1i')/96
    width=min(round(840*scale),ui.winfo_screenwidth()-60)
    height=min(round(550*scale),ui.winfo_screenheight()-100)
    family='Microsoft YaHei UI'
    body=(family,11)
    small=(family,10)
    ui.title('Chat Split  ·  反向分支')
    ui.geometry(f'{width}x{height}')
    ui.minsize(min(600,width),min(410,height))
    ui.configure(bg='#fafafa')
    ui.attributes('-topmost',True)
    ui.after(450,lambda:ui.attributes('-topmost',False))
    result=[]
    heading=tk.StringVar()
    tip=tk.StringVar()
    tk.Label(ui,textvariable=heading,font=(family,15,'bold'),bg='#fafafa',fg='#000000',anchor='w').pack(fill='x',padx=24,pady=(19,4))
    caption=tk.Label(ui,font=small,textvariable=tip,bg='#fafafa',fg='#525252',anchor='w',justify='left',wraplength=width-52)
    caption.pack(fill='x',padx=24,pady=(2,12))
    caption.bind('<Configure>',lambda ev:caption.configure(wraplength=max(1,ev.width-4)))
    query=tk.StringVar()
    box=ttk.Entry(ui,textvariable=query,font=body)
    box.pack(fill='x',padx=24,ipady=4)
    bar=tk.Frame(ui,bg='#fafafa')
    bar.pack(side='bottom',fill='x',padx=24,pady=14)
    tk.Button(bar,font=small,text='取消',command=ui.destroy).pack(side='right')
    frame=tk.Frame(ui)
    frame.pack(fill='both',expand=True,padx=24,pady=(12,0))
    scroll=ttk.Scrollbar(frame)
    scroll.pack(side='right',fill='y')
    horizontal=ttk.Scrollbar(frame,orient='horizontal')
    horizontal.pack(side='bottom',fill='x')
    view=tk.Listbox(frame,borderwidth=0,activestyle='none',font=body,
        selectbackground='#242424',selectforeground='#ffffff',bg='#ffffff',fg='#171717',yscrollcommand=scroll.set,xscrollcommand=horizontal.set,exportselection=False)
    view.pack(fill='both',expand=True)
    scroll.config(command=view.yview)
    horizontal.config(command=view.xview)
    selected=None
    totals=estimate(rows) if not manual else []
    visible=[]
    options=[]
    ready=0
    def update(*args):
        view.delete(0,'end')
        visible.clear()
        for value,label,enabled in options:
            if query.get().casefold() in label.casefold():
                visible.append((value,enabled))
                view.insert('end',label)
                if not enabled:view.itemconfig('end',fg='#888888')
        view.yview_moveto(0)
        view.xview_moveto(0)
    def refresh():
        nonlocal options
        if manual:
            heading.set('选择来源聊天')
            tip.set('只列出当前账号可访问的本地未归档聊天。输入标题或路径搜索。')
            options=[(tid,datetime.fromtimestamp(at).strftime('%m-%d %H:%M')+'   '+cwd+'   '+' '.join(title.split()),True) for tid,title,cwd,at in rows]
        elif selected is None:
            heading.set('1 / 2    从哪一轮开始？')
            tip.set('点击用户发言，保留该轮及之后的双方文字。附件仅占位，原聊天保留。')
            options=[(i,str(i+1)+'    '+' '.join(m[0][1].split()),True) for i,(_,_,m) in enumerate(rows) if m[0][0]=='user']
        else:
            heading.set('2 / 2    转入哪个工作区？')
            a,b=totals[-1],totals[selected]
            tip.set(f'保留 {len(rows)-selected} 轮   ·   可见文字粗估 {a:,.0f} → {a-b:,.0f} tokens   ·   减少约 {b/max(1,a):.0%}\n'
                    '仅估算文字量，非实际计费。多目录项目请选一行作为工作目录，点击即创建分支。')
            options=[]
            for t in targets:
                ok=engine.valid_root(t[2])
                options.append((t,t[1]+'    '+('' if ok else '【目录不可用】')+(t[2] or '未登记本地目录'),ok))
        query.set('')
        update()
        box.focus_set()
    def back():
        nonlocal selected
        selected=None
        prev.pack_forget()
        add.pack_forget()
        reload_btn.pack_forget()
        refresh()
    def create_project():
        parent=filedialog.askdirectory(parent=ui,title='选择新工作区的父目录',mustexist=True)
        if not parent:return
        name=simpledialog.askstring('新建工作区','输入名称以创建文件夹，随后在 Codex 添加该目录并刷新。\n'+parent+'\n取消后续分支仍会保留该目录。',parent=ui)
        if name is None:return
        try:
            new=engine.new_project(client,parent,name)
            pending[0]=new
            refresh()
            tip.set(tip.get()+'\n请在 Codex 添加文件夹 ' +str(new)+'，再点「刷新」。')
        except Exception as e:messagebox.showerror('新建工作区',str(e),parent=ui)
    pending=[None]
    def reload_projects():
        try:
            targets[:]=engine.projects(client)
            folder=pending[0]
            if folder:
                targets.sort(key=lambda t:engine.root_key(t[2])!=engine.root_key(str(folder)))
            refresh()
            if folder:
                if targets and engine.root_key(targets[0][2])==engine.root_key(str(folder)):
                    pending[0]=None
                    tip.set(tip.get()+'\n已识别新工作区，点击第一行转入。')
                else:tip.set(tip.get()+'\n尚未登记，请在 Codex 添加文件夹 '+str(folder)+' 后刷新。')
        except Exception as e:messagebox.showerror('刷新工作区',str(e),parent=ui)
    reload_btn=tk.Button(bar,font=small,text='刷新',command=reload_projects)
    prev=tk.Button(bar,font=small,text='上一步',command=back)
    add=tk.Button(bar,font=small,text='＋ 新建工作区',command=create_project)
    def pick(event):
        nonlocal selected,ready
        if time.monotonic()<ready:return
        i=view.nearest(event.y)
        if i<0 or i>=len(visible):return
        rect=view.bbox(i)
        if not rect or not rect[1]<=event.y<rect[1]+rect[3]:return
        value,enabled=visible[i]
        if not enabled:
            messagebox.showwarning('无法转入','登记目录缺失或不支持。请先在 Codex 中修复此工作区的目录。\n'+value[2],parent=ui)
            return
        if manual:
            result.append(value)
            ui.destroy()
        elif selected is None:
            selected=value
            prev.pack(side='left')
            if client:
                add.pack(side='left',padx=12)
                reload_btn.pack(side='left')
            ready=time.monotonic()+.32
            refresh()
        else:
            result.extend([selected,value])
            ui.destroy()
    view.bind('<ButtonRelease-1>',pick)
    ui.bind('<Escape>',lambda e:ui.destroy())
    query.trace_add('write',update)
    refresh()
    def mapped(event):
        if event.widget is ui:
            notify_parent('已打开 Chat Split，请选择起点与工作区。')
    ui.bind('<Map>',mapped)
    ui.mainloop()
    return result

def execute(event,picker=None):
    if event is not None and event.get('prompt','').strip() not in TRIGGERS:return None
    import engine,uuid,re,queue
    c=engine.Client()
    try:
        if event is not None:
            path=event.get('transcript_path')
            try:
                # Rollouts may end in <thread>_<segment>.jsonl. Resolve the
                # actual thread through Codex before requesting its turns.
                match=re.search(r'([0-9a-fA-F-]{36})(?:_[0-9a-fA-F-]{36})?\.jsonl$',path or '')
                candidate=str(uuid.UUID(match[1] if match else event.get('thread_id') or event['session_id']))
                origin=c.call('thread/read',threadId=candidate)['thread']
                tid=str(uuid.UUID(origin['id']))
                engine.check(Path(path).samefile(origin['path']) if path else tid==candidate,'无法核实当前会话')
                engine.session_root(origin)
                rows=engine.history(c,tid)
            except (RuntimeError,queue.Empty,OSError,KeyError,ValueError):
                event=None
        if event is None:
            sources=list(engine.sources(c))
            if not sources:return '没有可选的本地聊天。'
            picked=(picker or choose)(sources,[],manual=True)
            if not picked:return '已取消分支。'
            tid=picked[0]
            origin=c.call('thread/read',threadId=tid)['thread']
            engine.check(origin['id']==tid,'无法核实来源')
            engine.session_root(origin)
            rows=engine.history(c,tid)
        if not any(r[2][0][0]=='user' for r in rows):return '没有可选的用户轮次。'
        targets=engine.projects(c)
        choice=picker(rows,targets) if picker else choose(rows,targets,c)
        if not choice:return '已取消分支。'
        start,target=choice
        uid=engine.create(c,tid,rows,start,target)
        return '已在 '+target[1]+' 创建分支，共 '+str(len(rows)-start)+' 轮。编号 '+uid
    finally:c.close()

def window(event):
    import tkinter.messagebox as mb
    try:
        result=execute(event)
        notify_parent(result)
        if result and result!='已取消分支。':mb.showinfo('Chat Split',result)
    except Exception as err:
        message=str(err) if isinstance(err,RuntimeError) else '操作未完成，请检查工作区。'+type(err).__name__
        notify_parent(message)
        mb.showerror('Chat Split',message)

if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='--manual':
        import os
        cli=Path(sys.argv.pop())
        if cli.is_absolute() and cli.name.lower()=='codex.exe' and cli.is_file():
            os.environ['PATH']=str(cli.parent)+os.pathsep+os.environ.get('PATH','')
    if sys.argv[1:] in (['--manual'],['--picker']):
        sys.path.insert(0,str(Path(__file__).resolve().parent))
        _notify=sys.argv[1]=='--picker'
        window(None if sys.argv[1]=='--manual' else json.load(sys.stdin.buffer))
    else:
        event=json.load(sys.stdin.buffer)
        if event.get('prompt','').strip() in TRIGGERS:
            import subprocess
            try:
                # Separate the user's selection time from the submission deadline.
                child=subprocess.Popen([sys.executable,'-I','-B',str(Path(__file__).resolve()),'--picker'],
                    stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                    creationflags=subprocess.CREATE_NO_WINDOW)
                child.stdin.write(json.dumps({k:event[k] for k in ('prompt','thread_id','session_id','transcript_path') if k in event}).encode())
                child.stdin.close()
                import queue,threading
                status=queue.Queue()
                threading.Thread(target=lambda:status.put(child.stdout.readline()),daemon=True).start()
                try:
                    line=status.get(timeout=45)
                    msg=json.loads(line) if line else 'Chat Split 窗口未就绪，启动进程已退出。'
                except queue.Empty:
                    msg='读取对话超时，尚未确认窗口是否打开。'
            except (OSError,ValueError):msg='Chat Split 窗口启动失败，请检查 Python 和 Codex 是否可用。'
            print(json.dumps({'decision':'block','reason':msg}))
