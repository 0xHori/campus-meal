import json
import admin
import os
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from storage import ROOT, init
from api import dispatch

WEB = ROOT/'web'
LIVE = os.getenv('LIVE_RELOAD') == '1'


def web_mtime():
    newest = 0.0
    for p in WEB.rglob('*'):
        if p.is_file():
            newest = max(newest, p.stat().st_mtime)
    return newest


def reload_snippet(mtime):
    return ('<script>window.__lm=%r;setInterval(function(){fetch("/__live",{cache:"no-store"}).then(function(r){return r.json()}).then(function(d){if(d.mtime>window.__lm)location.reload()}).catch(function(){})},1000)</script>' % mtime).encode()


class Handler(BaseHTTPRequestHandler):
    def send(self, body, mime, status=200, head_only=False):
        self.send_response(status)
        self.send_header('Content-Type', mime+'; charset=utf-8')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        if not head_only:
            self.wfile.write(body)

    def file_response(self, head_only=False):
        path = self.path.split('?')[0]
        types = {'/':'text/html','/index.html':'text/html','/app.js':'text/javascript','/style.css':'text/css','/tray.svg':'image/svg+xml','/favicon.svg':'image/svg+xml'}
        if path not in types:
            return self.send_error(404)
        body = (WEB/(path[1:] or 'index.html')).read_bytes()
        if LIVE and types[path] == 'text/html':
            mtime = web_mtime()
            body = body.replace(b'</body>', reload_snippet(mtime)+b'</body>')
        self.send(body,types[path],head_only=head_only)

    def do_GET(self):
        if self.path.split('?')[0] == '/__live':
            return self.send(json.dumps({'mtime': web_mtime()}).encode(),'application/json')
        self.file_response()

    def do_HEAD(self):
        self.file_response(head_only=True)

    def do_POST(self):
        try:
            n = int(self.headers.get('Content-Length',0))
            if self.path=='/api/admin/import':
                if not admin.authorized(self.headers.get('X-Menu-Token','')):
                    return self.send(json.dumps(dict(error='Нет доступа')).encode(),'application/json',403)
                if not 0<n<=admin.LIMIT*2:
                    raise ValueError('Размер CSV превышен')
                payload=json.loads(self.rfile.read(n))
                result=admin.update(payload.get('csv') if isinstance(payload,dict) else None)
                return self.send(json.dumps(result).encode(),'application/json')
            if not self.path.startswith('/api/') or not 0<n<=16384 or self.headers.get_content_type()!='application/json':
                return self.send_error(400)
            result = dispatch(self.path[5:], json.loads(self.rfile.read(n)), self.headers.get('X-Session',''))
            self.send(json.dumps(result).encode(),'application/json')
        except ValueError as exc:
            self.send(json.dumps(dict(error=str(exc))).encode(),'application/json',400)


if __name__=='__main__':
    init()
    admin.start_timer()
    port = int(os.getenv('PORT','8765'))
    host = os.getenv('HOST','127.0.0.1')
    server = ThreadingHTTPServer((host,port),Handler)
    url = f'http://127.0.0.1:{port}/'
    print('CampusMeal',url,' | Ctrl+C to stop',flush=True)
    if not os.getenv('NO_BROWSER'):
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()
