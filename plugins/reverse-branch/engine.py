"""Local Codex app-server client. No turn/start or SQL access."""
import datetime as dt
import json, os, queue, shutil, subprocess, threading, uuid
from pathlib import Path

def check(ok, reason):
    if not ok:
        raise RuntimeError(reason)

class RequestError(RuntimeError):
    pass

class Client:
    def __init__(self):
        self.q=queue.Queue()
        self.seq=0
        exe=shutil.which('codex.exe')
        check(exe and Path(exe).is_absolute(),'找不到 codex.exe')
        self.proc=subprocess.Popen([exe,'app-server','--listen','stdio://'],cwd=Path(__file__).parent,
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW)
        threading.Thread(target=self._pump,daemon=True).start()
        try:
            info=self.call('initialize',clientInfo={'name':'reverse_branch','version':'4.1.0-alpha.5'},capabilities={'experimentalApi':True})
            self.version=info['userAgent'].split('/')[1].split()[0]
            self._send({'method':'initialized'})
        except Exception:
            self.close()
            raise
    def _pump(self):
        for line in self.proc.stdout:
            try:self.q.put(json.loads(line))
            except ValueError:continue
        self.q.put(None)
    def _send(self,obj):
        self.proc.stdin.write(json.dumps(obj).encode()+b'\n')
        self.proc.stdin.flush()
    def call(self,method,**params):
        self.seq+=1
        self._send(dict(id=self.seq,method=method,params=params))
        while True:
            msg=self.q.get(timeout=15)
            check(msg is not None,'本地服务已结束')
            if 'method' in msg:
                if 'id' in msg:self._send(dict(id=msg['id'],error=dict(code=-32601,message='Unavailable')))
                continue
            if msg.get('id')!=self.seq:continue
            if 'error' in msg:raise RequestError(method+' 请求失败 '+str(msg['error'].get('code')))
            return msg['result']
    def close(self):
        self.proc.stdin.close()
        try:self.proc.wait(3)
        except subprocess.TimeoutExpired:self.proc.terminate();self.proc.wait()
    def pages(self,method,limit=30,**params):
        seen=set()
        cursor=None
        while True:
            check(cursor not in seen,'分页游标循环')
            seen.add(cursor)
            page=self.call(method,cursor=cursor,limit=limit,**params)
            yield from page['data']
            cursor=page.get('nextCursor')
            if not cursor:return

def valid_root(raw):
    if not raw or raw.startswith(('\\\\','//')):return False
    path=Path(raw)
    return path.is_absolute() and path.is_dir()

def desktop_projects():
    """Read only desktop membership. Never write app-owned settings."""
    import sqlite3
    from contextlib import closing
    home=Path(os.environ.get('CODEX_HOME') or Path.home()/'.codex').resolve()
    db=home/'.codex-global-state.sqlite'
    if not db.is_file():return None
    key='app-server-project-id-by-legacy-project-id-by-host'
    try:
        with closing(sqlite3.connect(db.as_uri()+'?mode=ro',uri=True,timeout=2)) as conn:
            rows=conn.execute("SELECT key,value FROM settings WHERE key IN (?,?)",('local-projects',key)).fetchall()
        check(len(rows)==2,'桌面项目映射不可用，请打开 Codex 后刷新。')
        settings={k:json.loads(v) for k,v in rows}
        local=settings['local-projects']
        mapping=next(m for host,m in settings[key].items()
                     if host.startswith('local:') and Path(host[6:])==home)
        return {mapping[k]:p['rootPaths'] for k,p in local.items() if k in mapping}
    except (sqlite3.Error,ValueError,AttributeError,KeyError,StopIteration,TypeError) as exc:
        raise RuntimeError('无法核对桌面项目，请在 Codex 添加目录后刷新。') from exc

def root_key(raw):
    if valid_root(raw):return str(Path(raw).resolve()).casefold()
    return os.path.normcase(os.path.normpath(raw))

def projects(c):
    mapped=desktop_projects()
    result={}
    for p in c.pages('project/list'):
        pid=p['id']
        roots=[r.get('path') or '' for r in p.get('roots') or [{}]]
        keys=frozenset(root_key(r) for r in roots)
        if mapped is not None and (pid not in mapped or keys!=frozenset(root_key(r) for r in mapped[pid])):continue
        for raw in roots:
            key=(p['name'].casefold(),keys,root_key(raw))
            if mapped is None and key in result and result[key][0]!=pid:
                raise RuntimeError('发现重复工作区，无法核对桌面映射，已停止自动选择。')
            result.setdefault(key,(pid,p['name'],raw))
    return list(result.values())

def compatible(c):
    check(c.version=='0.179.0-alpha.5.1',f'当前 Codex {c.version} 尚未验证会话格式，已停止写入。请先在隔离环境运行兼容性测试。')

def new_project(c,parent,name):
    import os.path
    compatible(c)
    name=name.strip()
    check(valid_root(parent),'请选择可用的本地父目录')
    check(name and len(name)<=100 and name not in ('.','..') and not name.endswith('.')
          and not os.path.isreserved(name) and Path(name).name==name,'名称必须是一个有效的 Windows 文件夹名')
    folder=Path(parent).resolve()/name
    check(valid_root(str(folder.parent)) and not folder.exists(),'此目录已存在或父目录不可用，请换一个名称')
    old=projects(c)
    check(all(n.casefold()!=name.casefold() and Path(r)!=folder for _,n,r in old),'工作区名称或路径已登记')
    folder.mkdir()
    # Never create a backend-only project. Desktop owns registration.
    return folder

def sources(c):
    seen=set()
    for t in c.pages('thread/list',archived=False,currentAccountOnly=True,modelProviders=[],sortKey='updated_at'):
        if t.get('ephemeral') or not t.get('path'):continue
        try:session_root(t)
        except (OSError,RuntimeError):continue
        if t['id'] in seen:continue
        seen.add(t['id'])
        yield (t['id'], t.get('name') or t.get('preview') or '未命名',t.get('cwd',''),t.get('updatedAt',0))

def item_turns(c,tid):
    # Independent read-only API. Preserve role order, never combine partial pages
    # from one API with results from another.
    turns={}
    for row in c.pages('thread/items/list',threadId=tid,limit=60,sortDirection='asc',deferImages=True):
        item=row['item']
        if item['type'] not in ('userMessage','agentMessage'):continue
        key=row['turnId']
        check(key,'消息缺少轮次编号，已停止读取')
        stamp=row.get('startedAtMs')
        t=turns.setdefault(key,dict(id=key,status='completed',itemsView='full',
                          startedAt=stamp//1000 if stamp else None,items=[]))
        t['items'].append(item)
    return turns.values()

def history(c,tid):
    try:
        return visible(c.pages('thread/turns/list',threadId=tid,limit=10,itemsView='full',sortDirection='asc',deferImages=True))
    except (RequestError,queue.Empty) as first:
        try:
            data=visible(item_turns(c,tid))
            check(data,'备用接口未返回可用的历史消息')
            return data
        except (RuntimeError,queue.Empty) as second:
            raise RuntimeError(f'无法读取对话。{first or "读取轮次超时"}，备用读取也失败 {second or "超时"}') from second

def visible(turns):
    out=[]
    for turn in turns:
        check(turn.get('itemsView')=='full','未返回完整消息')
        messages=[]
        for item in turn['items']:
            if item['type']=='userMessage':
                parts=[v['text'] if v['type']=='text' else '['+v['type']+']' for v in item['content']]
                messages.append(('user',''.join(parts),None))
            elif item['type']=='agentMessage':
                messages.append(('assistant',item['text'],item.get('phase')))
        if messages and turn['status']!='inProgress' and not (messages[0][0]=='user' and messages[0][1].strip() in ('::split','：：split')):
            out.append((turn['id'],turn.get('startedAt'),messages))
    return out

def uid():
    return str(uuid.uuid7() if hasattr(uuid,'uuid7') else uuid.uuid4())

def records(thread,rows,dest,new):
    now=dt.datetime.now(dt.timezone.utc)
    stamp=lambda x:x.isoformat(timespec='milliseconds').replace('+00:00','Z')
    yield dict(timestamp=stamp(now),type='session_meta',payload=dict(id=new,session_id=new,
        timestamp=stamp(now),cwd=dest,runtime_workspace_roots=[dest],originator='reverse_branch',
        cli_version=thread['cliVersion'],source='vscode',model_provider=thread['modelProvider'],
        account_scoped=True,history_mode='paginated',context_window={'window_id':uid()}))
    for _,at,messages in rows:
        turn=uid()
        sec=at if at is not None else int(now.timestamp())
        ts=stamp(dt.datetime.fromtimestamp(sec,dt.timezone.utc))
        def event(kind,**extra):
            return dict(timestamp=ts,type='event_msg',payload=dict(type=kind,turn_id=turn,**extra))
        yield event('task_started',root_turn_id=turn,started_at=sec,collaboration_mode_kind='default')
        for role,text,phase in messages:
            if role=='user':
                item=dict(type='UserMessage',id=uid(),content=[dict(type='text',text=text,text_elements=[])])
            else:
                item=dict(type='AgentMessage',id=uid(),content=[dict(type='Text',text=text)],phase=phase)
            # Keep display events and replayable messages separate. Never copy tool outputs or instructions.
            part=dict(type='input_text' if role=='user' else 'output_text',text=text)
            payload=dict(type='message',id='msg_'+uid(),role=role,content=[part])
            if role=='assistant':
                payload.update(status='completed',phase=phase)
                part['annotations']=[]
            yield dict(timestamp=ts,type='response_item',payload=payload)
            yield event('item_completed',thread_id=new,item=item,started_at_ms=sec*1000,completed_at_ms=sec*1000)
        yield event('task_complete',root_turn_id=turn,started_at=sec,completed_at=sec,duration_ms=0)

def session_root(thread):
    home=Path(os.environ.get('CODEX_HOME') or Path.home()/'.codex').resolve(strict=True)
    base=home/'sessions'
    check(thread.get('path') and not thread.get('ephemeral'),'此聊天没有可用的本地记录')
    source=Path(thread['path']).resolve(strict=True)
    # Windows extended paths and ordinary paths can name the same directory.
    # Resolve links first and require identity with THIS profile's sessions folder.
    check(base.resolve(strict=True)==base and source.is_file() and
          any(p.name.casefold()=='sessions' and p.samefile(base) for p in source.parents),
          '来源不属于当前 Codex 配置的会话目录，未创建分支')
    return base

def create(c,src,selection,start,target):
    compatible(c)
    check(valid_root(target[2]) and target in projects(c),'目标工作区失效，请重新选择')
    pid,_,dest=target
    check(0<=start<len(selection) and selection[start][2][0][0]=='user','请选择用户轮次')
    def snapshot(rows):
        return [(key,msgs) for key,_,msgs in rows]
    check(snapshot(history(c,src))==snapshot(selection),'对话已变化，请重新选择')
    thread=c.call('thread/read',threadId=src)['thread']
    check(thread['id']==src and not thread['ephemeral'],'来源不匹配')
    base=session_root(thread)
    rows=selection[start:]
    new=uid()
    now=dt.datetime.now()
    directory=base/now.strftime('%Y/%m/%d')
    check(directory.resolve().is_relative_to(base),'无效会话目录')
    directory.mkdir(parents=True,exist_ok=True)
    path=directory/('rollout-'+now.strftime('%Y-%m-%dT%H-%M-%S')+'-'+new+'.jsonl')
    content=''.join(json.dumps(dict(r,ordinal=i),ensure_ascii=False)+'\n' for i,r in enumerate(records(thread,rows,dest,new)))
    # Publish only a complete record. On Windows rename refuses existing targets.
    import tempfile
    with tempfile.NamedTemporaryFile(dir=directory,mode='w',encoding='utf8',delete=False,suffix='.partial') as f:
        tmp=Path(f.name)
        try:
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
        except Exception:
            f.close()
            tmp.unlink(missing_ok=True)
            raise
    try:
        tmp.rename(path)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise
    try:
        th=c.call('thread/resume',threadId=new,path=str(path),excludeTurns=True,cwd=dest,modelProvider=thread['modelProvider'])['thread']
        check(th['id']==new and Path(th['cwd']).samefile(dest) and path.samefile(th['path']),'工作目录不匹配')
        c.call('thread/metadata/update',threadId=new,projectId=pid)
        check(c.call('thread/read',threadId=new)['thread'].get('projectId')==pid,'项目归属核对失败')
        check([x[2] for x in history(c,new)]==[x[2] for x in rows],'逐条核对未通过')
    except Exception as exc:
        raise RuntimeError('分支可能已存在，请勿重复创建。编号 '+new+'。'+str(exc)) from exc
    return new
