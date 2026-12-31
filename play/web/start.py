#!/usr/bin/env python3
"""Opens the playground in a browser: python3 play/web/start.py [creator|wardrobe|fabric] [--build]

Builds play/web/dist first when it is missing or older than the sources, which needs Blood 0.0.28.
Stop it with Ctrl+C.
"""
import functools
import http.server
import subprocess
import sys
import threading
import webbrowser
from pathlib import Path

WEB = Path(__file__).resolve().parent
ROOT = WEB.parent.parent
DIST = WEB / 'dist'
PAGES = {'game': 'index.html', 'creator': 'creator.html', 'wardrobe': 'wardrobe.html', 'fabric': 'fabric.html'}


def stale():
    built = DIST / 'play.wasm'
    if not built.exists():
        return True
    made = built.stat().st_mtime
    sources = [p for d in (ROOT / 'dasp/src', ROOT / 'play/src') for p in d.glob('*.blood')]
    sources += [p for p in WEB.iterdir() if p.suffix in ('.html', '.js', '.bin')] + list((WEB / 'tex').iterdir())
    return any(p.stat().st_mtime > made for p in sources)


class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def end_headers(self):
        self.send_header('Cache-Control', 'no-cache')
        super().end_headers()


def main():
    names = [a for a in sys.argv[1:] if not a.startswith('-')] or ['game']
    if names[0] not in PAGES:
        sys.exit(f'Unknown page {names[0]!r}. Choose one of: {", ".join(PAGES)}')
    if '--build' in sys.argv or stale():
        print('Building...', flush=True)
        try:
            subprocess.run(['sh', str(WEB / 'build.sh')], check=True)
        except FileNotFoundError:
            sys.exit('sh was not found. On Windows, run this inside WSL.')
        except subprocess.CalledProcessError:
            sys.exit('The build failed. It needs Blood 0.0.28: curl -fsSL https://blood-lang.org/install.sh | sh')
    handler = functools.partial(Handler, directory=str(DIST))
    for port in [*range(8000, 8020), 0]:
        try:
            server = Server(('127.0.0.1', port), handler)
            break
        except OSError:
            continue
    url = f'http://localhost:{server.server_address[1]}/{PAGES[names[0]]}'
    print(f'{url}\nCtrl+C stops it.', flush=True)
    if '--no-open' not in sys.argv:
        threading.Timer(.3, webbrowser.open, [url]).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
