from lab import *
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'plugins/reverse-branch'))
import engine as en
dest=run/'project-B';dest.mkdir()
market=Path(__file__).resolve().parents[1]
env['PATH']=str(Path(sys.executable).parent)+';'+env['PATH']
for args in [['plugin','marketplace','add',str(market)],['plugin','add','reverse-branch@split-local']]:
 sp.run([exe,*args],env=env,cwd=work,check=True,timeout=30)
c=Client()
try:
 pid=c.call('project/create',dict(name='B',idempotencyKey=str(uuid.uuid4()),roots=[dict(path=str(dest))]))['project']['id']
 t=start(c,'paginated')
 hooks=c.call('hooks/list',dict(threadId=t['id']))['data'][0]['hooks']
 assert any(h['pluginId']=='reverse-branch@split-local' and h['trustStatus']=='untrusted' for h in hooks)
 for i in range(1,11):c.turn(t['id'],f'USER-{i:03d}')
 src=Path(t['path'])
finally:c.close()
raw=src.read_bytes()
os.environ.clear();os.environ.update(env)
import branch
prefix='\\\\?\\'
normal=str(src).removeprefix(prefix)
for path in (normal,prefix+normal):
 assert en.session_root({'path':path}).samefile(home/'sessions')
other=run/'other'/'sessions'/'outside.jsonl'
other.parent.mkdir(parents=True)
other.write_text('test',encoding='utf8')
try:en.session_root({'path':str(other)})
except RuntimeError:pass
else:raise AssertionError('foreign session accepted')
print('PASS: extended path, normal path, foreign profile rejected')
assert branch.TRIGGER=='::split'
event=dict(prompt='::split',session_id=t['id'],transcript_path=str(src))
assert branch.execute(dict(prompt='USER-001')) is None
assert branch.execute(event,lambda r,p:[])=='已取消分支。'
def picker(rows,projects):
 assert len(rows)==10 and len(projects)==1 and projects[0][0]==pid
 return [4,projects[0]]
if '--interactive' in sys.argv:
 ui=branch.choose
 def interactive(rows,projects):
  import tkinter.messagebox as mb
  client=en.Client()
  try:choice=ui(rows,projects,client)
  finally:client.close()
  if not choice:return []
  ui.start=choice[0]
  ui.project=choice[1]
  return choice
 cc=en.Client()
 try:
  cc.call("project/create",name="A",idempotencyKey=str(uuid.uuid4()),roots=[dict(path=str(work))])
 finally:cc.close()
 reply=branch.execute(event,interactive)
 if not hasattr(ui,'start'):
  print(reply)
  sys.exit(0)
 pid=ui.project[0]
 dest=Path(ui.project[2])
 first=ui.start+1
else:
 first=5
 reply=branch.execute(event,picker)
print(reply)
dst=reply.split()[-1]
c=Client()
try:
 th=c.call('thread/resume',dict(threadId=dst,excludeTurns=True,modelProvider='lab'))['thread']
 assert th['projectId']==pid and Path(th['cwd']).samefile(dest)
 assert len(requests)==10 and raw==src.read_bytes()
 data=c.call('thread/turns/list',dict(threadId=dst,limit=30,sortDirection='asc',itemsView='full'))['data']
 assert len(data)==11-first and markers(data)==sorted([k+f'{i:03d}' for i in range(first,11) for k in ('USER-','ANSWER-')])
 req=c.turn(dst,'PROBE')
 expected=[(role,tag+f'{i:03d}') for i in range(first,11) for role,tag in [('user','USER-'),('assistant','ANSWER-')]]
 assert len(req)==1 and req[0]['ordered']==expected and not req[0]['previous'],req
 assert req[0]['markers']==sorted(v for _,v in expected)
 print('Ordered model input',req[0]['ordered'])
 print('PASS: project, cold resume, message comparison, no model requests during split, selected history only on continuation')
finally:c.close()

if '--interactive' in sys.argv:
 import tkinter.messagebox as mb
 mb.showinfo('Chat Split · 隔离验证通过',reply+'\n已核对原文及工作区，创建阶段模型调用为 0。关闭此提示即可在隔离终端翻阅。Ctrl+T 打开历史，Home 回到顶部。')
 sp.run([exe,'--no-daemon','--no-alt-screen','resume',dst],cwd=dest,env=env)
