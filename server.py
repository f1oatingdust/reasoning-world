"""Local browser and AI HTTP gateway. No external dependencies."""
import argparse, json, pathlib, secrets, subprocess, sys, threading, atexit
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
ROOT=pathlib.Path(__file__).resolve().parent
MODES=('长程','运输','账目','故障','二进制','行动')
SESSIONS={}; JOURNALS={}; LOCK=threading.RLock()
def stop(p):
    p.terminate()
    try:p.wait(timeout=2)
    except subprocess.TimeoutExpired:p.kill();p.wait()
def cleanup():
    for p in list(SESSIONS.values()):stop(p)
atexit.register(cleanup)
class Handler(BaseHTTPRequestHandler):
    def respond(self,status,data,mime='application/json; charset=utf-8'):
        if not isinstance(data,bytes):data=json.dumps(data,ensure_ascii=False).encode()
        self.send_response(status);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(data)
    def do_GET(self):
        if self.path=='/':self.respond(200,(ROOT/'web/index.html').read_bytes(),'text/html; charset=utf-8')
        else:self.respond(404,{'错误':'不存在'})
    def do_POST(self):
        if self.headers.get('Origin') not in (None,'http://'+self.headers.get('Host','')):return self.respond(403,{'错误':'来源不允许'})
        try:
            n=int(self.headers.get('Content-Length','0'));assert 0<n<=65536
            req=json.loads(self.rfile.read(n));assert isinstance(req,dict)
            with LOCK:
                if self.path=='/api/start':
                    mode=req.get('mode');assert mode in MODES
                    old=SESSIONS.pop(req.get('session',''),None)
                    if old:stop(old);JOURNALS.pop(req.get("session"),None)
                    if len(SESSIONS)>=16:return self.respond(429,{'错误':'会话数达到上限'})
                    p=subprocess.Popen([sys.executable,'-u',str(ROOT/'protocol.py'),mode],cwd=ROOT,stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,encoding='utf-8')
                    try:out=json.loads(p.stdout.readline())
                    except Exception:stop(p);raise
                    sid=secrets.token_urlsafe(24);SESSIONS[sid]=p;JOURNALS[sid]=[{"start":out}];return self.respond(200,{'session':sid,'result':out})
                sid=req.get('session');p=SESSIONS.get(sid)
                if not p:return self.respond(404,{'错误':'会话不存在'})
                if self.path=='/api/resume':return self.respond(200,{'trace':JOURNALS[sid],'result':JOURNALS[sid][-1].get('state',JOURNALS[sid][0]['start'])})
                if self.path=='/api/close':stop(SESSIONS.pop(sid));JOURNALS.pop(sid,None);return self.respond(200,{'已关闭':True})
                if self.path=='/api/act':
                    action=req.get('action');assert isinstance(action,dict)
                    p.stdin.write(json.dumps(action,ensure_ascii=False)+'\n');p.stdin.flush();out=json.loads(p.stdout.readline());JOURNALS[sid].append({'action':action.get('id'),'params':action.get('params'),'feedback':out['feedback'],'state':out['state']});return self.respond(200,{'result':out})
                self.respond(404,{'错误':'不存在'})
        except (ValueError,TypeError,AssertionError,KeyError):self.respond(400,{'错误':'请求无效'})
        except (OSError,RuntimeError):self.respond(500,{'错误':'评测进程异常'})
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--port',type=int,default=8765);a=parser.parse_args();s=ThreadingHTTPServer(('127.0.0.1',a.port),Handler);print(f'推理世界：http://127.0.0.1:{a.port}',flush=True)
    try:s.serve_forever()
    except KeyboardInterrupt:pass
    finally:s.server_close();cleanup();SESSIONS.clear()
