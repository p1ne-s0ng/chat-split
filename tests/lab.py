from isolated import *
import threading,queue,re,time,uuid,http.server,contextlib
run=Path(tempfile.mkdtemp(prefix='split-test-'))
env,work=isolate(run)
home=run/'home'
print(run.name,flush=True)
requests=[]
markers=lambda x:sorted(set(re.findall(r'(?:USER|ANSWER)-[0-9]{3}',json.dumps(x,ensure_ascii=False))))
class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_GET(self):
        self.send_response(200);self.send_header('Content-Type','application/json')
        self.end_headers();self.wfile.write(b'{"models":[],"data":[]}')
    def do_POST(self):
        raw=self.rfile.read(int(self.headers.get('content-length','0')))
        if self.headers.get('content-encoding')=='zstd':
            from compression import zstd
            raw=zstd.decompress(raw)
        d=json.loads(raw)
        inputs=d.get('input',[])
        msg=[i for i in inputs if isinstance(i,dict) and i.get('role')=='user']
        last=json.dumps(msg[-1] if msg else {})
        match=re.search('USER-([0-9]{3})',last)
        answer='ANSWER-'+match.group(1) if match else 'LAB-ACK'
        if 'context checkpoint' in last.lower() or 'compact' in last.lower():answer='SUMMARY-ONLY'
        ordered=[(obj.get('role'),v.get('text')) for obj in inputs if isinstance(obj,dict) for v in obj.get('content',[]) if isinstance(v,dict) and re.fullmatch(r'(?:ANSWER|USER)-[0-9]{3}',v.get('text') or '')]
        requests.append(dict(ordered=ordered,path=self.path,markers=markers(d),summary='SUMMARY-ONLY' in json.dumps(d),previous=bool(d.get('previous_response_id')),size=len(raw),answer=answer))
        if not self.path.endswith('/responses'):
            print('endpoint',self.path,flush=True)
            self.send_error(404);return
        rid='resp_'+uuid.uuid4().hex
        obj={'type':'message','id':'msg_'+uuid.uuid4().hex,'role':'assistant','status':'completed','phase':'final_answer','content':[{'type':'output_text','text':answer,'annotations':[]}]}
        events=[dict(type='response.created',response=dict(id=rid,status='in_progress',output=[])),
            dict(type='response.output_item.added',output_index=0,item={**obj,'content':[],'status':'in_progress'}),
            dict(type='response.output_text.delta',output_index=0,content_index=0,item_id=obj['id'],delta=answer),
            dict(type='response.output_item.done',output_index=0,item=obj),
            dict(type='response.completed',response=dict(id=rid,status='completed',output=[obj],usage=dict(input_tokens=100,output_tokens=5,total_tokens=105)))]
        blob=''.join('event: '+ev['type']+'\ndata: '+json.dumps(ev)+'\n\n' for ev in events).encode()
        self.send_response(200);self.send_header('Content-Type','text/event-stream');self.send_header('Content-Length',str(len(blob)));self.end_headers();self.wfile.write(blob)
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),Handler)
threading.Thread(target=server.serve_forever,daemon=True).start()
url='http://127.0.0.1:'+str(server.server_port)+'/v1'
env.update(OPENAI_BASE_URL=url,CODEX_APP_SERVER_OPENAI_BASE_URL=url,CODEX_APP_SERVER_CHATGPT_BASE_URL=url)
(home/'config.toml').write_text(f'''model="gpt-5.4"
model_provider="lab"
cli_auth_credentials_store="file"
approval_policy="never"
sandbox_mode="read-only"
check_for_update_on_startup=false
[model_providers.lab]
name="Local Lab"
base_url="{url}"
wire_api="responses"
requires_openai_auth=false
supports_websockets=false
request_max_retries=0
stream_max_retries=0
[analytics]
enabled=false
[feedback]
enabled=false
[features]
memories=false
''')
class Client:
    def __init__(self):
        self.q=queue.Queue();self.seq=0
        self.p=sp.Popen([str(exe),'app-server','--listen','stdio://'],cwd=work,env=env,stdin=sp.PIPE,stdout=sp.PIPE,stderr=open(run/'server.log','ab'),creationflags=sp.CREATE_NO_WINDOW)
        threading.Thread(target=self.pump,daemon=True).start()
        self.call('initialize',dict(clientInfo=dict(name='reverse_lab',title='local',version='1'),capabilities=dict(experimentalApi=True)))
        self.send(dict(method='initialized'))
    def pump(self):
        for line in self.p.stdout:
            try:self.q.put(json.loads(line))
            except ValueError:pass
        self.q.put(None)
    def send(self,d):
        self.p.stdin.write(json.dumps(d).encode()+b'\n');self.p.stdin.flush()
    def get(self):
        x=self.q.get(timeout=18)
        if x is None:raise Exception((run/'server.log').read_text(errors='replace')[-650:])
        if 'method' in x and 'id' in x:
            self.send(dict(id=x['id'],error=dict(code=-32601,message='Disabled')))
        if x.get('method')=='error':print(str(x)[:480],flush=True)
        return x
    def call(self,method,params):
        self.seq+=1
        self.send(dict(method=method,params=params,id=self.seq))
        while True:
            x=self.get()
            if x.get('id')==self.seq and 'method' not in x:
                if 'error' in x:raise ValueError(str(x['error'])[:500])
                return x['result']
    def turn(self,id,text=None):
        start=len(requests)
        if text is not None:self.call('turn/start',dict(threadId=id,input=[dict(type='text',text=text)]))
        else:self.call('thread/compact/start',dict(threadId=id))
        while True:
            x=self.get()
            if x.get('method')=='turn/completed' and x['params']['threadId']==id:
                t=x['params']['turn']
                if t['status']!='completed':raise ValueError(str(t.get('error'))[:550])
                return requests[start:]
    def close(self):
        self.p.stdin.close()
        try:self.p.wait(4)
        except sp.TimeoutExpired:self.p.terminate();self.p.wait()
    def read(self,id):
        return self.call('thread/read',dict(threadId=id,includeTurns=True))['thread']['turns']
def start(cl,mode='legacy'):
    t=cl.call('thread/start',dict(cwd=str(work),modelProvider='lab',historyMode=mode,sandbox='read-only',approvalPolicy='never'))['thread']
    assert Path(t['cwd']).resolve()==work and (not t.get('path') or Path(t['path']).is_relative_to(home)),t.get('path')
    return t
