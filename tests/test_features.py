from lab import *
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'plugins/reverse-branch'))
import engine as en,branch
env['PATH']=str(Path(sys.executable).parent)+';'+env['PATH']
os.environ.clear();os.environ.update(env)
c=Client()
try:
    src=start(c,'paginated')
    for i in range(1,4):c.turn(src['id'],f'USER-{i:03d}')
    other=run/'second'
    other.mkdir()
    c.call('project/create',dict(name='双目录',idempotencyKey=str(uuid.uuid4()),roots=[dict(path=str(x)) for x in [work,other]]))
finally:c.close()
from unittest.mock import patch
testpath=run/('rollout-test-'+src['id']+'_'+str(uuid.uuid4())+'.jsonl')
testpath.touch()
class Segments:
    def call(self,method,**params):
        assert method=='thread/read' and params['threadId']==src['id']
        return {'thread':dict(id=src['id'],path=str(testpath))}
    def close(self):pass
    def pages(self,*args,**kwargs):
        return [dict(id=src['id'],path=str(testpath))]*3
with patch.object(en,'Client',Segments),patch.object(en,'session_root'),patch.object(en,'projects',return_value=[]),patch.object(en,'history',return_value=[('turn',0,[('user','hello',None)])]) as read:
    assert len(list(en.sources(Segments())))==1
    assert branch.execute(dict(prompt='::split',session_id=src['id'],transcript_path=str(testpath)),lambda rows,targets:[])=='已取消分支。'
    assert read.call_args.args[1]==src['id']
    print('PASS: segmented rollout, canonical thread ID and deduplication')
original=Path(src['path']).read_bytes()
c=en.Client()
try:
    print('version',c.version)
    multi=en.projects(c)
    assert len(multi)==2 and all(en.valid_root(t[2]) for t in multi)
    assert not en.valid_root(str(run/'missing'))
    assert any(t[0]==src['id'] for t in en.sources(c))
    for name in ['..','../outside','CON','a:b','双目录','work','']:
        try:en.new_project(c,str(run),name)
        except RuntimeError:pass
        else:raise AssertionError(name)
    folder=en.new_project(c,str(run),'新建项目')
    assert folder.is_dir() and en.projects(c)==multi
    new_id=c.call('project/create',name='新建项目',idempotencyKey=str(uuid.uuid4()),roots=[dict(path=str(folder))])['project']['id']
    new=next(t for t in en.projects(c) if t[0]==new_id)
    import sqlite3
    with sqlite3.connect(home/'.codex-global-state.sqlite') as db:
        db.execute('create table settings(key text,value text)')
        db.executemany('insert into settings values(?,?)',[
            ('local-projects',json.dumps({'a':{'rootPaths':[str(folder)]},'b':{'rootPaths':[t[2] for t in multi]}})),
            ('app-server-project-id-by-legacy-project-id-by-host',json.dumps({'local:'+str(home):{'a':new_id,'b':multi[0][0]}}))])
    assert en.desktop_projects()[new_id]==[str(folder)]
    real=list(c.pages('project/list'))
    duplicate=dict(id='orphan',name='新建项目',roots=[dict(path=str(folder))])
    with patch.object(c,'pages',return_value=[duplicate,*real]):
        assert [x for x in en.projects(c) if x[1]=='新建项目']==[new]
        assert len(en.projects(c))==3
    print('PASS: no backend project until desktop registration, mapped duplicate wins')
    assert Path(new[2]).is_dir()
    print('PASS: multi-root, manual list, missing directory, invalid names, new project')
    history=en.history(c,src['id'])
    from unittest.mock import patch
    def broken(method,**params):
        if method=='thread/turns/list':raise en.RequestError('thread/turns/list 请求失败')
        return original_call(method,**params)
    original_call=c.call
    with patch.object(c,'call',side_effect=broken):
        alternate=en.history(c,src['id'])
        assert [(k,m) for k,_,m in alternate]==[(k,m) for k,_,m in history]
    print('PASS: forced thread/turns/list failure, identical fallback')
    assert branch.estimate(history)[-1]>branch.estimate(history)[1]>0
    c.version='unknown'
    try:en.create(c,src['id'],history,1,new)
    except RuntimeError as err:assert '尚未验证' in str(err)
    else:raise AssertionError('untested version')
finally:c.close()
def pick(rows,targets,manual=False):
    if manual:return [next(t[0] for t in rows if t[0]==src['id'])]
    return [1,new]
for event,picker,target in [(None,pick,new),(dict(prompt='：：split',session_id=src['id']),lambda r,p:[1,multi[1]],multi[1])]:
    reply=branch.execute(event,picker)
    print(reply)
    c=Client()
    try:
        tid=reply.split()[-1]
        t=c.call('thread/resume',dict(threadId=tid,excludeTurns=True,modelProvider='lab'))['thread']
        assert t['projectId']==target[0] and Path(t['cwd']).samefile(target[2])
        assert markers(c.call('thread/turns/list',dict(threadId=tid,itemsView='full')))==['ANSWER-002','ANSWER-003','USER-002','USER-003']
    finally:c.close()
assert len(requests)==3 and Path(src['path']).read_bytes()==original
print('PASS: manual, full-width, version guard, cold resume, source unchanged, zero split requests')
