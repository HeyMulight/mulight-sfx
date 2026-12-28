"""Small local MCP client for explicitly reviewed editor requests. No automatic sends."""
import json, os, queue, subprocess, threading, time, uuid, hashlib
from pathlib import Path
from draft import read_json
from bridge import put,app_running,require
NOTICE='剪映当前只提供工程状态和剪辑任务，无法回读逐条音效。'
class Peer:
    def __init__(self):
        root=Path(os.environ['LOCALAPPDATA'])/'MuLight/mcp/jianying-0.8.120/node_modules/@capcut/jianying-mcp'
        node=Path.home()/'.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe'
        file=Path(os.getenv('MULIGHT_JY_MCP',str(root/'bin/jianying-mcp.cjs')))
        node=Path(os.getenv('MULIGHT_NODE',str(node)))
        require(node.is_file() and file.is_file(),'本机未配置沐光使用的剪映连接器')
        self.p=subprocess.Popen([str(node),str(file)],stdin=-1,stdout=-1,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        self.q=queue.Queue();self.i=0
        def read():
            try:
                for line in self.p.stdout:
                    try:self.q.put(json.loads(line))
                    except ValueError:pass
            finally:self.q.put(None)
        threading.Thread(target=read,daemon=True).start()
    def __enter__(self):
        try:
            self.rpc('initialize',dict(protocolVersion='2025-06-18',capabilities={},clientInfo={'name':'MuLight','version':'1.0'}))
            self.rpc('notifications/initialized',{},False)
            return self
        except Exception:
            self.__exit__();raise
    def __exit__(self,*args):
        try:self.p.stdin.close()
        except OSError:pass
        try:self.p.wait(timeout=2)
        except subprocess.TimeoutExpired:pass
    def rpc(self,method,params,reply=True):
        obj=dict(jsonrpc='2.0',method=method,params=params)
        if reply:self.i+=1;obj['id']=self.i
        self.p.stdin.write((json.dumps(obj,ensure_ascii=False)+'\n').encode());self.p.stdin.flush()
        end=time.monotonic()+32
        while reply:
            try:res=self.q.get(timeout=max(0,end-time.monotonic()))
            except queue.Empty:raise ValueError('连接器超时，请在剪映检查状态')
            require(res is not None,'剪映连接已关闭')
            if res.get('id')!=self.i or 'method' in res:continue
            require('result' in res,'剪映连接器没有返回结果')
            return res['result']
    def call(self,name,**args):
        r=self.rpc('tools/call',dict(name=name,arguments=args))
        doc=r.get('structuredContent') or r.get('content',[{}])[0].get('text','')
        if isinstance(doc,str):
            try:doc=json.loads(doc)
            except ValueError:raise ValueError('剪映未返回结构化结果，请在剪映检查')
        require(isinstance(doc,dict),'无有效剪映回执')
        msg=(doc.get('userGuidance') or {}).get('message') or doc.get('message') or '剪映拒绝请求，请检查登录状态和剪辑助手'
        require(not r.get('isError') and not doc.get('isError'),str(msg)[:170])
        return doc

def check(peer,b):
    require(app_running(),'请先在剪映中打开「'+b['title']+'」')
    s=peer.call('get_jianying_state',kind='editor')
    require(s.get('ready') and s.get('projectId')==b['app_id'] and s.get('timelineId')==b['timeline'],'当前工程或时间线不符，请先打开「'+b['title']+'」')
    found=peer.call('list_projects',kind='editor',query=b['title'],pageSize=10)
    row=next((r for r in found.get('projects',[]) if r.get('project_id')==b['app_id'] and r.get('draft_name')==b['title']),None)
    require(row and row.get('updated_at_ms'),'无法核对剪映草稿的保存时间')
    return dict(ok=True,title=b['title'],updated=row['updated_at_ms'],agent=bool(s.get('agentReady') and s.get('agentSessionReady')))
def command(p,body,lock):
    require(body.get('action') in ('inspect','send','progress'),'无此操作')
    require(lock.acquire(blocking=False),'正在处理，请稍后再查')
    try:
        b=read_json(p/'联动.json');st=read_json(p/'工程.json')
        require(st['id']==b['ml'] and body.get('rev')==st['rev']==b['base'],'版本已变，请重新核对')
        history=p/'剪映任务.json'
        last=read_json(history) if history.is_file() else {}
        require(app_running(),'请先打开对应的剪映工程')
        with Peer() as peer:
            action=body['action']
            if action=='progress':
                require(last.get('task') and last['project']==b['app_id'],'没有可查询的剪映任务')
                if last['status'] in ('completed','failed','cancelled','canceled'):return dict(status=last['status'],note=last.get('note',''))
                if last.get('after',0)>time.time():return dict(status=last['status'],wait=max(1,round((last['after']-time.time())*1000)))
                args=dict(taskId=last['task'],kind='editor')
                for key in ('cursor','syncToken'):
                    if last.get(key) is not None:args[key]=last[key]
                answer=peer.call('get_task',**args)
            else:
                state=check(peer,b)
                if action=='inspect':
                    state['previous']=last.get('status','')
                    return state
                require(body.get('consent')=='reviewed-cost-and-scope' and state['agent'],'剪辑助手尚未就绪，未发送')
                require(state['updated']==body.get('updated'),'剪映已保存新内容，请重新核对')
                require(not last or last.get('status') in ('completed','failed','cancelled','canceled'),'上一次任务尚未核实，请先在剪映检查')
                message=body.get('text')
                require(isinstance(message,str) and message.startswith('仅修改「'+b['title']+'」') and 10<len(message)<2950,'请分批核对修改')
                sig=hashlib.sha256(message.encode()).hexdigest()
                require(last.get('sig')!=sig,'本单已发送或结果待核实，禁止重复发送')
                last=dict(request='ml_'+uuid.uuid4().hex,project=b['app_id'],status='unknown',sig=sig)
                put(history,last)
                answer=peer.call('open_and_submit_task',kind='editor',projectId=b['app_id'],requestId=last['request'],hostConversationId='mulight_'+st['id'],user_request=message,skillVersion='1.0.0')
            outcome=answer.get('task') if isinstance(answer.get('task'),dict) else answer
            task=outcome.get('taskId') or answer.get('taskId') or last.get('task')
            require(task and (not last.get('task') or task==last['task']),'未收到任务编号，请到剪映核实，勿重复提交')
            heartbeat=answer.get('heartbeat') or outcome.get('heartbeat') or {}
            wait=int(heartbeat.get('pollAfterMs') or 5000)
            note=(answer.get('userGuidance') or {}).get('message') or outcome.get('message') or ''
            last.update(task=task,status=outcome.get('status') or 'unknown',after=time.time()+wait/1000,note=str(note)[:175])
            for k in ('syncToken','cursor'):
                if k in answer:last[k]=answer[k]
            if 'nextCursor' in answer:last['cursor']=answer['nextCursor']
            put(history,last)
            return dict(status=last['status'],note=last['note'],wait=wait)
    finally:lock.release()

