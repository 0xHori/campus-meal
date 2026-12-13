"""Standalone HTTP simulation of the external food reference."""
import json, csv, os
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer

ref={}
with Path(__file__).with_name('reference.csv').open(encoding='utf-8-sig') as file:
    for row in csv.DictReader(file,delimiter=';'):
        ref[(row['name'],row['category'])]=[int(row[k]) for k in ('kcal','protein','fat','carbs')]


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path!='/health':
            return self.send_error(404)
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'ok')

    def do_POST(self):
        try:
            n=int(self.headers.get('Content-Length',0))
            if self.path!='/lookup' or not 1<=n<=1000000:
                return self.send_error(400)
            keys=json.loads(self.rfile.read(n))
            result=[ref.get((k['name'],k['category'])) for k in keys]
            self.send_response(200)
            self.send_header('Content-Type','application/json')
            self.end_headers()
            self.wfile.write(json.dumps(result).encode())
        except (ValueError,TypeError,KeyError):
            self.send_error(400)


if __name__=='__main__':
    ThreadingHTTPServer((os.getenv('REF_BIND','127.0.0.1'),int(os.getenv('REF_PORT','8766'))),Handler).serve_forever()
