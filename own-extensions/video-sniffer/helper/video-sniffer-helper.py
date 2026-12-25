#!/usr/bin/env python3
"""Local helper for the Video Sniffer extension: runs yt-dlp when the extension asks.

Listens on 127.0.0.1 only and answers only requests that come from a Chrome extension (a website
cannot reach it). yt-dlp is started with an argument list, never through a shell, so a URL or format
from the extension cannot inject commands.
"""
import json
import os
import re
import secrets
import shutil
import subprocess
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

PORT = 47655
CONFIG_PATH = Path.home() / '.config' / 'video-sniffer-helper' / 'config.json'
DEFAULTS = {
    'output_dir': str(Path.home() / 'Downloads'),
    # Used only for requests that ask for cookies (e.g. YouTube Premium). Example for Flatpak Chrome:
    # "chrome:/home/USER/.var/app/com.google.Chrome/config/google-chrome"
    'cookies_from_browser': '',
    'ytdlp': 'yt-dlp',
}
FORMAT_RE = re.compile(r'^[A-Za-z0-9\[\]<>=!*+/,.()|&_:~^$-]{1,300}$')
MAX_RUNNING = 3
SERVE_DIR = Path.home() / '.cache' / 'video-sniffer-helper'
SERVE_TTL = 2 * 3600

jobs = {}
jobs_lock = threading.Lock()


def load_config():
    cfg = dict(DEFAULTS)
    try:
        cfg.update(json.loads(CONFIG_PATH.read_text()))
    except FileNotFoundError:
        CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        CONFIG_PATH.write_text(json.dumps(DEFAULTS, indent=2) + '\n')
    except (OSError, ValueError):
        pass
    return cfg


EXTRA_DIRS = [Path.home() / '.local' / 'bin', Path('/usr/local/bin'), Path('/usr/bin'), Path('/snap/bin')]
_version_cache = {}


def find_ytdlp(cfg):
    """yt-dlp from config or PATH; autostart at login has a short PATH, so the usual folders are tried too."""
    name = str(cfg['ytdlp'])
    exe = shutil.which(name)
    if exe:
        return exe
    if '/' not in name:
        for d in EXTRA_DIRS:
            f = d / name
            if f.is_file() and os.access(f, os.X_OK):
                return str(f)
    return None


def ytdlp_version(cfg):
    exe = find_ytdlp(cfg)
    if not exe:
        return None
    if exe in _version_cache:
        return _version_cache[exe]
    try:
        v = subprocess.run([exe, '--version'], capture_output=True, text=True, timeout=30).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        v = ''
    # found but slow or odd: still report it as installed, a failing --version must not hide a working yt-dlp
    v = v or 'installed'
    _version_cache[exe] = v
    return v


def is_http_url(value):
    u = urlparse(value or '')
    return u.scheme in ('http', 'https') and bool(u.netloc)


def run_job(job_id, cmd):
    job = jobs[job_id]
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
        for line in proc.stdout:
            line = line.strip()
            if not line:
                continue
            job['log'] = line[:200]
            m = re.search(r'\[download\]\s+(\d+(?:\.\d+)?)%', line)
            if m:
                job['progress'] = float(m.group(1))
            m = re.search(r'\[(?:download|Merger|ExtractAudio)\][^"]*?(?:Destination:|Merging formats into)\s+"?(.+?)"?$', line)
            if m:
                job['file'] = Path(m.group(1)).name
        job['status'] = 'done' if proc.wait() == 0 else 'failed'
        if job['status'] == 'done' and job.get('serve'):
            files = [f for f in Path(job['dir']).iterdir() if f.is_file() and not f.name.endswith(('.part', '.ytdl', '.temp'))]
            if files:
                best = max(files, key=lambda f: f.stat().st_size)
                job['path'] = str(best)
                job['file'] = best.name
            else:
                job['status'] = 'failed'
                job['log'] = 'yt-dlp produced no file'
    except OSError as e:
        job['status'] = 'failed'
        job['log'] = str(e)
    job['finished'] = time.time()


def clean_old_served():
    try:
        for d in SERVE_DIR.iterdir():
            if d.is_dir() and time.time() - d.stat().st_mtime > SERVE_TTL:
                shutil.rmtree(d, ignore_errors=True)
    except OSError:
        pass


def public(job):
    return {k: v for k, v in job.items() if k not in ('dir', 'path')}


def start_download(body):
    cfg = load_config()
    url = body.get('url')
    if not is_http_url(url):
        return {'ok': False, 'error': 'Not an http(s) URL'}
    exe = find_ytdlp(cfg)
    if not exe:
        return {'ok': False, 'error': 'yt-dlp is not installed'}
    with jobs_lock:
        if sum(1 for j in jobs.values() if j['status'] == 'running') >= MAX_RUNNING:
            return {'ok': False, 'error': 'Too many downloads running'}

    serve = bool(body.get('serve'))
    job_id = secrets.token_hex(8)
    if serve:
        # the browser fetches the finished file from /file/<id> and saves it through its own download manager
        clean_old_served()
        out_dir = SERVE_DIR / job_id
    else:
        out_dir = Path(cfg['output_dir']).expanduser()
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = [exe, '--no-playlist', '--newline', '--merge-output-format', 'mp4/mkv', '-o', str(out_dir / '%(title).150B [%(id)s].%(ext)s')]
    fmt = body.get('format')
    if fmt:
        if not FORMAT_RE.match(fmt) or fmt.startswith('-'):
            return {'ok': False, 'error': 'Invalid format'}
        cmd += ['-f', fmt]
    referer = body.get('referer')
    if referer:
        if not is_http_url(referer):
            return {'ok': False, 'error': 'Invalid referer'}
        cmd += ['--referer', referer]
    if body.get('cookies') and cfg['cookies_from_browser']:
        cmd += ['--cookies-from-browser', cfg['cookies_from_browser']]
    cmd += ['--', url]

    jobs[job_id] = {'id': job_id, 'url': url, 'status': 'running', 'progress': 0.0, 'log': '', 'file': '', 'started': time.time(), 'serve': serve, 'dir': str(out_dir), 'path': ''}
    threading.Thread(target=run_job, args=(job_id, cmd), daemon=True).start()
    return {'ok': True, 'id': job_id}


class Handler(BaseHTTPRequestHandler):
    server_version = 'VideoSnifferHelper'

    def log_message(self, *args):
        pass

    def _allowed(self, read_only=False):
        origin = self.headers.get('Origin', '')
        host = self.headers.get('Host', '')
        if host not in (f'127.0.0.1:{PORT}', f'localhost:{PORT}'):
            return False
        if origin.startswith('chrome-extension://'):
            return True
        # Chrome sends NO Origin on a simple GET from an extension. Read-only calls (/ping, /jobs) accept that;
        # a website's GET always carries a web Origin (or cannot read the reply), and POST /download stays strict.
        return read_only and origin == ''

    def _send(self, code, payload):
        data = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Access-Control-Allow-Origin', self.headers.get('Origin', ''))
        self.send_header('Access-Control-Allow-Headers', 'content-type')
        self.send_header('Vary', 'Origin')
        self.end_headers()
        self.wfile.write(data)

    def do_OPTIONS(self):
        self._send(204 if self._allowed() else 403, {})

    def do_GET(self):
        if not self._allowed(read_only=True):
            return self._send(403, {'ok': False})
        if self.path == '/ping':
            cfg = load_config()
            return self._send(200, {'ok': True, 'ytdlp': ytdlp_version(cfg), 'output_dir': cfg['output_dir']})
        if self.path == '/jobs':
            with jobs_lock:
                recent = sorted(jobs.values(), key=lambda j: j['started'], reverse=True)[:8]
            return self._send(200, {'ok': True, 'jobs': [public(j) for j in recent]})
        m = re.fullmatch(r'/file/([0-9a-f]{16})', self.path)
        if m:
            return self._send_file(m.group(1))
        self._send(404, {'ok': False})

    def _send_file(self, job_id):
        job = jobs.get(job_id)
        if not job or not job.get('serve') or job['status'] != 'done' or not job.get('path'):
            return self._send(404, {'ok': False})
        path = Path(job['path'])
        try:
            size = path.stat().st_size
            f = open(path, 'rb')
        except OSError:
            return self._send(404, {'ok': False})
        with f:
            self.send_response(200)
            self.send_header('Content-Type', 'application/octet-stream')
            self.send_header('Content-Length', str(size))
            self.end_headers()
            shutil.copyfileobj(f, self.wfile, 1 << 20)

    def do_POST(self):
        if not self._allowed() or self.path != '/download':
            return self._send(403, {'ok': False})
        length = int(self.headers.get('Content-Length') or 0)
        if length > 8192:
            return self._send(413, {'ok': False, 'error': 'Too large'})
        try:
            body = json.loads(self.rfile.read(length) or b'{}')
        except ValueError:
            return self._send(400, {'ok': False, 'error': 'Bad JSON'})
        self._send(200, start_download(body if isinstance(body, dict) else {}))


if __name__ == '__main__':
    load_config()
    print(f'Video Sniffer helper on http://127.0.0.1:{PORT} (config: {CONFIG_PATH})')
    ThreadingHTTPServer(('127.0.0.1', PORT), Handler).serve_forever()
