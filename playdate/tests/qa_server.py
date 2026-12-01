"""Temporary-database server for browser checks; never uses the family database."""
import sys
import socket
import tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import server

if __name__ == '__main__':
    socket.getfqdn = lambda name='': 'localhost'
    with tempfile.TemporaryDirectory(prefix='little-plans-qa-') as directory:
        server.DB = Path(directory) / 'qa.sqlite3'
        server.init()
        http = server.ThreadingHTTPServer(('127.0.0.1', 8001), server.Handler)
        print('Isolated browser-test server: http://127.0.0.1:8001', flush=True)
        http.serve_forever()
