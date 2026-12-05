"""Launch the local planner, reusing its usual port when possible."""
import socket
import threading
import time
import json
from urllib.request import urlopen
import webbrowser
from planner_app import make_server, APP_VERSION


def running(port):
    try:
        with urlopen(f'http://127.0.0.1:{port}/api/bootstrap', timeout=1) as r:
            return json.load(r).get('build') == APP_VERSION
    except (OSError, ValueError):
        return False


if __name__ == '__main__':
    port = 18770
    if running(port):
        webbrowser.open(f'http://127.0.0.1:{port}')
    else:
        try: server = make_server(port)
        except OSError: server = make_server(0)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        webbrowser.open(f'http://127.0.0.1:{port}')
        try:
            while thread.is_alive(): time.sleep(1)
        finally: server.server_close()
