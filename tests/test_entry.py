"""Exercise the actual picker process under an isolated profile on Windows."""
from lab import *
import ctypes as ct
from ctypes import wintypes as w
c=Client()
try:
    t=start(c,'paginated')
    c.turn(t['id'],'USER-001')
finally:c.close()
ui=ct.windll.user32
entry=Path(__file__).resolve().parents[1]/'plugins/reverse-branch/branch.py'
cmd=[sys.executable,'-I','-B',str(entry)]
def close_picker(pid):
    found=[]
    @ct.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
    def check(h,unused):
        proc=w.DWORD()
        ui.GetWindowThreadProcessId(w.HWND(h),ct.byref(proc))
        if proc.value==pid and ui.IsWindowVisible(w.HWND(h)):
            title=ct.create_unicode_buffer(128)
            ui.GetWindowTextW(w.HWND(h),title,128)
            if '反向分支' in title.value:
                found.append(h)
                ui.PostMessageW(w.HWND(h),16,0,0)
        return True
    for _ in range(100):
        ui.EnumWindows(check,0)
        if found:return
        time.sleep(.1)
    raise AssertionError('picker not visible')
for manual in [True,False]:
    args=cmd+(['--manual',str(exe)] if manual else ['--picker'])
    if manual:
        args[0]=str(Path(sys.executable).with_name('pythonw.exe'))

    event=dict(prompt='：：split',session_id=t['id'],transcript_path=t['path'])
    p=sp.Popen(args,env=env,cwd=work,stdin=sp.PIPE)
    try:
        if not manual:p.stdin.write(json.dumps(event).encode())
        p.stdin.close()
        close_picker(p.pid)
        assert p.wait(6)==0
    finally:
        if p.poll() is None:p.terminate()
    print('PASS: window started and cancelled',args[4])
assert len(requests)==1
assert not sp.run(cmd,input=b'{"prompt":"ordinary"}',env=env,cwd=work,capture_output=True,check=True).stdout

