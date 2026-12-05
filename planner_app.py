"""Local-only series planner. No GRID inputs or scoring model are loaded."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from urllib.parse import urlparse

from draft_protocol import ORDER
from planner_service import Planner

STATIC = Path(__file__).parent / 'planner-web'
APP_VERSION = 'series-planner-0.2'


class LocalServer(ThreadingHTTPServer):
    # Windows permits ambiguous duplicate listeners with SO_REUSEADDR.
    # Let the launcher choose another port when an older build still owns it.
    allow_reuse_address = False



def make_server(port=0):
    planner = Planner()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args): pass

        def send(self, status, data, mime='application/json; charset=utf-8'):
            payload = json.dumps(data).encode() if isinstance(data, dict) else data
            self.send_response(status)
            for name, value in {
                'Content-Type': mime, 'Content-Length': str(len(payload)), 'Cache-Control': 'no-store',
                'X-Content-Type-Options': 'nosniff',
                'Content-Security-Policy': "default-src 'self'; style-src 'self'; script-src 'self'; connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'",
            }.items(): self.send_header(name, value)
            self.end_headers(); self.wfile.write(payload)

        def trusted_host(self):
            p = self.server.server_address[1]
            allowed = {f'127.0.0.1:{p}', f'localhost:{p}'}
            return self.headers.get('Host') in allowed

        def do_GET(self):
            if not self.trusted_host(): return self.send(403, {'error': 'Invalid host.'})
            route = urlparse(self.path).path
            if route == '/api/bootstrap':
                return self.send(200, {'build': APP_VERSION, 'catalog': planner.catalog,
                                       'order': ORDER, 'example': planner.example()})
            files = {'/': 'index.html', '/planner.js': 'planner.js', '/planner.css': 'planner.css'}
            if route not in files: return self.send(404, {'error': 'Not found.'})
            file = STATIC / files[route]
            mime = {'.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css'}[file.suffix]
            self.send(200, file.read_bytes(), mime + '; charset=utf-8')

        def do_POST(self):
            p = self.server.server_address[1]
            if not self.trusted_host() or self.headers.get('Origin') not in {None, f'http://127.0.0.1:{p}', f'http://localhost:{p}'}:
                return self.send(403, {'error': 'Invalid request origin.'})
            if self.path not in {'/api/view', '/api/change', '/api/new', '/api/example'}:
                return self.send(404, {'error': 'Not found.'})
            try:
                length = int(self.headers.get('Content-Length', '0'))
                if not 0 < length <= 1024 * 1024: raise ValueError('Workspace file must be smaller than 1 MB.')
                query = json.loads(self.rfile.read(length))
                if not isinstance(query, dict): raise ValueError('Expected a JSON object.')
                result = planner.handle(self.path, query)
            except (ValueError, TypeError, KeyError, IndexError, RecursionError):
                # Validation errors must not expose local file paths or stack traces.
                return self.send(400, {'error': 'Invalid plan or change. Check champion selection, team names and file format. Maximum: 250 revisions.'})
            self.send(200, result)
    return LocalServer(('127.0.0.1', port), Handler)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=18770)
    args = parser.parse_args()
    server = make_server(args.port)
    print(f'Local: http://127.0.0.1:{server.server_address[1]}', flush=True)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()
