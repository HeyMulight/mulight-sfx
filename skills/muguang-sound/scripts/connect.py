"""Project-scoped loopback editor. Only one project, opt-in writes, no background daemon."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import unquote,urlsplit
from pathlib import Path
import re,secrets,json,threading,time,webbrowser

def serve(p,launch=False):
    from muguang import read,apply,home,locked,commit,bridge
    project=read(p)
    jylock=threading.Lock()
    if not project['rev']:raise ValueError('请先生成第一版')
    prefix='/studio/'+secrets.token_urlsafe(24)+'/'
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def reply(self,code,dct):
            b=json.dumps(dct,ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header('Cache-Control','no-store')
            self.send_header('Content-Type','application/json;charset=utf-8')
            self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
        def check(self):
            return self.headers.get('Host')==host and self.path.startswith(prefix)
        def do_GET(self):
            if not self.check():return self.send_error(404)
            part=unquote(urlsplit(self.path).path[len(prefix):])
            if not part:part='沐光剪辑台.html'
            if part=='state':
                if (p/bridge.STATUS).exists():return self.reply(200,bridge.read_json(p/bridge.STATUS))
                return self.reply(200,dict(code='local',message='本地工程'))
            allowed={'沐光剪辑台.html':'text/html; charset=utf-8','latest.js':'text/javascript','media/picture.mp4':'video/mp4','media/strip.jpg':'image/jpeg','media/cover.jpg':'image/jpeg'}
            if re.fullmatch(r'revisions/v[0-9]{3,8}/预览\.mp4',part):allowed[part]='video/mp4'
            if part not in allowed:return self.send_error(404)
            f=(p/part).resolve()
            if not f.is_relative_to(p) or not f.is_file():return self.send_error(404)
            size=f.stat().st_size
            first,last=0,size-1
            req=self.headers.get('Range')
            if req:
                m=re.fullmatch(r'bytes=(\d+)-(\d*)',req)
                if not m:return self.send_error(416)
                first=int(m[1]);last=min(last,int(m[2]) if m[2] else last)
                if first>last:return self.send_error(416)
            self.send_response(206 if req else 200)
            self.send_header('Content-Type',allowed[part])
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Referrer-Policy','no-referrer')
            self.send_header('X-Frame-Options','DENY')
            self.send_header('Cache-Control','no-store')
            self.send_header('Accept-Ranges','bytes')
            if req:self.send_header('Content-Range',f'bytes {first}-{last}/{size}')
            left=last-first+1
            self.send_header('Content-Length',str(left));self.end_headers()
            try:
                with f.open('rb') as src:
                    src.seek(first)
                    while left:
                        data=src.read(min(256*1024,left))
                        if not data:break
                        self.wfile.write(data);left-=len(data)
            except (BrokenPipeError,ConnectionResetError,ConnectionAbortedError):pass
        def do_POST(self):
            if not self.check() or self.path not in (prefix+'commit',prefix+'jianying') or self.headers.get('Origin')!='http://'+host or self.headers.get('X-ML-Project')!=project['id'] or self.headers.get_content_type()!='application/json':
                return self.send_error(403)
            try:
                size=int(self.headers.get('Content-Length',0))
                if not 0<size<=4000000:return self.send_error(413)
                obj=json.loads(self.rfile.read(size))
                if self.path==prefix+'jianying':
                    from jy_mcp import command
                    return self.reply(200,command(p,obj,jylock))
                if obj.get('type')!='MU2':raise ValueError('需要当前版本参数')
                result=apply(p,obj,'apply')
            except FileExistsError:return self.reply(409,dict(error='其他版本正在写入，请稍后检查工程'))
            except Exception as e:return self.reply(409,dict(error=str(e)[:140]))
            self.reply(200,dict(rev=result['revision']))
    http=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    host='127.0.0.1:'+str(http.server_port)
    url='http://'+host+prefix
    print(url,flush=True)
    stop=threading.Event()
    def watch():
        while not stop.wait(1.6):
            bridge.poll(p,home(),locked,commit)
    if (p/bridge.BIND).exists():
        bridge.poll(p,home(),locked,commit)
        threading.Thread(target=watch,daemon=True).start()
    if launch:webbrowser.open(url)
    try:http.serve_forever()
    except KeyboardInterrupt:pass
    finally:
        stop.set()
        http.server_close()
