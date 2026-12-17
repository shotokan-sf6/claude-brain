"""One way in for the CLI and the sessions: the ticket app's HTTP API when the app serves this tickets.db, the file
itself when it doesn't (2026-12-16).

Why: the app runs in Docker and reaches history\\tickets.db through a bind mount. SQLite's locks and WAL shared memory
don't cross that boundary (tested 2026-12-16: a Windows process and the container writing at once silently lost rows,
in WAL and in rollback-journal mode alike). So there is one writer at a time: while the app is up, every CLI read and
write goes through it; when it is down, the CLI opens the file. The CLI never opens the database file while the app
serves it (a host-side connection closing would checkpoint and delete the WAL the container is using).

  open_backend(db=None, url=None, direct=False)   -> Local(path) or Remote(url), same methods:
      add(**fields) -> (ticket, created) · get(n) · listing(**filters) · act(n, action, option, note, who)
      note(n, text, who) · decided(since) · backup(label) · where()

"The app serves this db": GET <url>/healthz answers and its `instance` equals the sidecar <db>.id (a plain file read).
The app on another tickets.db (a scratch db in a test) leaves this one to the file. `direct=True` refuses while the app
serves the same file.
"""
import json, os, urllib.error, urllib.parse, urllib.request

from . import store as S

DEFAULT_URL = 'http://127.0.0.1:8200'


def app_url():
    return (os.environ.get('SHOTOKAN_TICKETS_URL') or DEFAULT_URL).rstrip('/')


def probe(url, timeout=1.5):
    """The app's /healthz as a dict, or None when nothing answers (connection refused, timeout)."""
    try:
        with urllib.request.urlopen(url + '/healthz', timeout=timeout) as r:
            return json.loads(r.read().decode('utf-8'))
    except (urllib.error.URLError, OSError, ValueError):
        return None


class Local:
    def __init__(self, path):
        self.path = path

    def where(self):
        return f'file {self.path}'

    def _run(self, fn, *a, **k):
        con = S.connect(self.path)
        try:
            return fn(con, *a, **k)
        finally:
            con.close()

    def add(self, **f): return self._run(S.add, **f)
    def get(self, n): return self._run(S.get, n)
    def listing(self, **f): return self._run(S.listing, **f)
    def act(self, n, action, option=None, note=None, who='cli'): return self._run(S.act, n, action, option, note, who)
    def note(self, n, text, who='cli'): return self._run(S.note, n, text, who)
    def decided(self, since=None): return self._run(S.decided, since)
    def counts(self): return self._run(S.counts)

    def backup(self, label):
        if not os.path.exists(self.path):
            return None
        self._run(lambda con: None)   # ensure first, so the copy has the current schema
        return S.backup(self.path, label)


class Remote:
    def __init__(self, url, path=None):
        self.url, self.path = url, path   # path: this side's name for the file the app serves (for messages)

    def where(self):
        return f'app {self.url}'

    def _call(self, method, path, body=None, query=None):
        u = self.url + path + ('?' + urllib.parse.urlencode({k: v for k, v in query.items() if v not in (None, '')}) if query else '')
        data = json.dumps(body).encode('utf-8') if body is not None else None
        req = urllib.request.Request(u, data=data, method=method, headers={'Content-Type': 'application/json', 'Accept': 'application/json'})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode('utf-8'))
        except urllib.error.HTTPError as e:
            try:
                msg = json.loads(e.read().decode('utf-8')).get('detail')
            except ValueError:
                msg = None
            raise S.TicketError(msg or f'the ticket app answered {e.code} for {method} {path}')

    def add(self, **f):
        r = self._call('POST', '/api/tickets', f)
        return r['ticket'], r['created']

    def get(self, n): return self._call('GET', f'/api/tickets/{S.parse_tid(n)}')

    def listing(self, status=None, kind=None, owner=None, tag=None, q=None, limit=None):
        j = lambda v: ','.join(v) if isinstance(v, (list, tuple)) else v
        return self._call('GET', '/api/tickets', query=dict(status=j(status), kind=j(kind), owner=j(owner), tag=tag, q=q, limit=limit))

    def act(self, n, action, option=None, note=None, who='cli'):
        return self._call('POST', f'/api/tickets/{S.parse_tid(n)}/{action}', dict(option=option, note=note, who=who))

    def note(self, n, text, who='cli'):
        return self._call('POST', f'/api/tickets/{S.parse_tid(n)}/note', dict(note=text, who=who))

    def decided(self, since=None): return self._call('GET', '/api/decided', query=dict(since=since))
    def counts(self): return self._call('GET', '/api/counts')
    def backup(self, label):
        p = self._call('POST', '/api/backup', dict(label=label)).get('path')
        return os.path.join(os.path.dirname(self.path), os.path.basename(p)) if p and self.path else p


def open_backend(db=None, url=None, direct=False):
    path = os.path.abspath(db or S.default_db())
    url = (url or app_url()).rstrip('/')
    info = probe(url)
    mine = S.instance_id(path)
    serves = bool(info and mine and info.get('instance') == mine)
    if direct:
        if serves:
            raise S.TicketError(f'the ticket app at {url} serves {path}: stop it first (docker compose stop) or leave out --direct')
        return Local(path)
    return Remote(url, path) if serves else Local(path)
