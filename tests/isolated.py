from pathlib import Path
import os,sys,shutil,subprocess as sp, tempfile,json
root=Path(__file__).resolve().parent
exe=Path(shutil.which('codex.exe'))
def isolate(folder):
    work=folder/'work'
    e={k:os.environ[k] for k in ('SystemRoot','WINDIR','COMSPEC','PATHEXT','PROCESSOR_ARCHITECTURE','NUMBER_OF_PROCESSORS','OS','SystemDrive') if k in os.environ}
    e.update(PATH=str(exe.parent)+';'+os.environ['SystemRoot']+r'\System32',USER='lab',USERNAME='lab',HOME=str(folder),USERPROFILE=str(folder),HOMEDRIVE=folder.drive,HOMEPATH=str(folder)[2:],CODEX_CI='1',NO_PROXY='127.0.0.1,localhost',HTTP_PROXY='http://127.0.0.1:1',HTTPS_PROXY='http://127.0.0.1:1',ALL_PROXY='http://127.0.0.1:1',CODEX_APP_SERVER_USE_LOCAL_DAEMON='0')
    for k,name in dict(CODEX_HOME='home',CODEX_SQLITE_HOME='home',CODEX_ELECTRON_USER_DATA_PATH='electron',APPDATA='roaming',LOCALAPPDATA='local',TEMP='temp',TMP='temp',XDG_CONFIG_HOME='config',XDG_CACHE_HOME='cache',XDG_DATA_HOME='data').items():
        p=folder/name
        p.mkdir(exist_ok=True,parents=True)
        e[k]=str(p)
    work.mkdir(exist_ok=True)
    return e,work
