r"""T-244: `inbox pull` (intake/pull.py) and the approved lists (intake/review_lists.py). Made-up captures; a plain folder plays
the other PC's share; tiny_db. No test starts a real review: review_lists.queue_run is replaced."""
import datetime as T, gzip, hashlib, json, os, socket, subprocess, sys, time

import pytest

import paths
from shotokan.intake import captures as K, pull as P, review_lists as RL
from shotokan.store import lock

ME, A, B, C = ('1000000009', 'P-Me'), ('1000000001', 'P-Alpha'), ('1000000002', 'P-Bravo'), ('1000000003', 'P-Charlie')
TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def cap(p1, c1, p2, c2, n=0):
    i = dict(battle_type=1, p1_cfn_id=p1[0], p1_name=p1[1], p1_char=c1, p2_cfn_id=p2[0], p2_name=p2[1], p2_char=c2, secret='WINNER')
    return json.dumps(dict(info=i, frames=[n] * 2000)).encode()


class World:
    def __init__(self, tmp, db, mp):
        self.tmp, self.db, self.mp = tmp, db, mp
        self.share, self.replays, self.runs = tmp / 'share', tmp / 'replays', []
        self.share.mkdir(); self.replays.mkdir()

    def there(self, rid, raw=None, gz=False, sidecar=True, age=600, **sc):
        """a capture on the share, with its sidecar"""
        raw = raw or cap(A, 'Ryu', B, 'Ken'); p = self.share / f'{rid}.json{".gz" if gz else ""}'
        p.write_bytes(gzip.compress(raw) if gz else raw)
        if sidecar:
            s = dict(dict(sidecar=1, replay_id=rid, machine='PC-B', recorded_at='2026-01-05T12:00:00', source='ids_x.txt',
                          capture_sha256=hashlib.sha256(raw).hexdigest(), capture_bytes=len(raw)), **sc)
            q = self.share / f'{rid}.meta.json'; q.write_text(json.dumps(s), encoding='utf-8'); os.utime(q, (time.time() - age,) * 2)
        return raw

    def pull(self):
        return P.pull(str(self.share))

    def files(self, d):
        return {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in d.iterdir() if p.is_file()}

    def ids(self):
        return sorted(n for n in os.listdir(self.replays) if not n.startswith('_'))

    def sql(self, q, *a):
        con = RL._ro()
        try:
            return con.execute(q, a).fetchall()
        finally:
            con.close()

    def log(self):
        p = P._beside('pc2-import.log')
        return open(p, encoding='utf-8').read() if os.path.exists(p) else ''

    def approve(self, rows, name='ids_t.txt', focus=A[0], **k):
        """rows: (ID, time, comment)"""
        f = self.tmp / name
        f.write_text(''.join(f'{r}  # {t} ranked: {who}\n' if t else f'{r}\n' for r, t, who in rows), encoding='utf-8')
        return RL.approve(str(f), 'a yes, 2026-01-05, T-0', focus=focus, **k)

    def review_db(self, ids, key):
        from shotokan import store
        with RL.short_hold('test'):
            con = store.connect(self.db)
            con.execute('INSERT INTO sets (set_key) VALUES (?)', (key,))
            for n, r in enumerate(ids, 1):
                con.execute('INSERT INTO games (replay_id, set_key, game_no) VALUES (?,?,?)', (r, key, n))
            con.commit(); con.close()


@pytest.fixture
def w(tmp_path, tiny_db, monkeypatch):
    con, db = tiny_db
    con.close(); lock.release(db, force=True); lock._held.pop(lock.path(db), None)
    x = World(tmp_path, db, monkeypatch)
    for k, v in dict(DB=db, REPLAYS=str(x.replays), CAPTURE_DIRS=[str(x.replays)], HOME=str(tmp_path), PLAYER_CFN=ME[0]).items():
        monkeypatch.setattr(paths, k, v)
    monkeypatch.setattr(lock, 'POLL', 0.05)
    times = K.battle_log_times   # not this PC's battle logs
    monkeypatch.setattr(K, 'battle_log_times', lambda extra_files=(): times(extra_files, root=str(tmp_path / 'batch')))
    monkeypatch.setattr(P, '_code', lambda: ''); monkeypatch.setattr(P, 'MIN_FREE', 0)
    monkeypatch.delenv(lock.SESSION_ENV, raising=False)

    def run(sets_file, out):   # what a queue run leaves behind: its sets in sf6.db
        sets = json.load(open(sets_file, encoding='utf-8')); x.runs.append([s['ids'] for s in sets])
        assert not lock.status(db), 'the run needs the lock: this process must not hold it'
        for s in sets:
            x.review_db(s['ids'], '_'.join(s['ids']))
        return 0
    monkeypatch.setattr(RL, 'queue_run', run)
    yield x
    lock._held.pop(lock.path(db), None)
    if lock.status(db):
        lock.release(db, force=True)


VS = 'P-Alpha (Ryu) vs P-Bravo (Ken) (src 1000000001)'


# ---- the import --------------------------------------------------------------------------------------------------------

def test_new_captures_come_in_and_the_share_stays_as_it_was(w):
    """plain and gzipped: gzipped here, checked, with a sidecar and a row; a second round changes nothing; no backup, no result
    in the log, not a byte or a date changed over there."""
    raw = w.there('TST000001'); w.there('TST000002', cap(A, 'Ryu', B, 'Ken', 2), gz=True)
    (w.share / 'bundle-x.zip').write_bytes(b'zip'); (w.share / 'TST000001.mp4').write_bytes(b'video')
    before, baks = w.files(w.share), [f for f in os.listdir(w.tmp) if '.bak-' in f]
    assert w.pull() == 0
    assert w.ids() == ['TST000001.json.gz', 'TST000001.meta.json', 'TST000002.json.gz', 'TST000002.meta.json']
    assert gzip.decompress((w.replays / 'TST000001.json.gz').read_bytes()) == raw
    assert w.sql('SELECT replay_id, machine, substr(bundle_id, 1, 10) FROM captures ORDER BY 1') == [('TST000001', 'PC-B', 'pull-share'), ('TST000002', 'PC-B', 'pull-share')]
    here, rows = w.files(w.replays), w.sql('SELECT * FROM captures')
    assert w.pull() == 0
    assert w.files(w.replays) == here and w.sql('SELECT * FROM captures') == rows and w.files(w.share) == before
    assert [f for f in os.listdir(w.tmp) if '.bak-' in f] == baks, 'an import takes no full backup'
    assert w.log().count('\n') == 1 and 'WINNER' not in w.log()
    assert not lock.status(w.db)


def test_only_finished_captures_are_taken(w):
    """no sidecar, a half-written sidecar, one just written, one without a hash: left alone; the finished one comes in"""
    w.there('TST000001', sidecar=False)
    w.there('TST000002'); (w.share / 'TST000002.meta.json').write_text('{"sidecar": 1, "capt'); os.utime(w.share / 'TST000002.meta.json', (1, 1))
    w.there('TST000003', age=5)
    w.there('TST000004', capture_sha256=None)
    w.there('TST000005')
    w.pull()
    assert w.ids() == ['TST000005.json.gz', 'TST000005.meta.json']
    assert P.load_state()['unfinished']['TST000003'] == 'just written'


def test_a_clock_that_is_ahead_doesnt_block_an_import(w):
    """the other PC's clock an hour ahead: the sidecar counts as finished once it stayed the same for two minutes here"""
    w.there('TST000001', age=-3600)
    w.pull(); assert not w.ids()
    st = P.load_state(); st['fresh']['TST000001'][1] -= 121; P._save(st)
    w.pull(); assert 'TST000001.json.gz' in w.ids()


@pytest.mark.parametrize('case', ['wrong hash', 'half gzip', 'half json'])
def test_a_bad_copy_never_gets_a_captures_name(w, case):
    """nothing of it lands, the good one does; after 3 rounds it is listed and not copied again until its file changes"""
    raw = w.there('TST000001', gz=case == 'half gzip')
    f = w.share / ('TST000001.json.gz' if case == 'half gzip' else 'TST000001.json')
    if case == 'wrong hash':
        f.write_bytes(raw.replace(b'Ryu', b'Ken'))
    else:
        f.write_bytes(f.read_bytes()[:-40])
    w.there('TST000002', cap(A, 'Ryu', B, 'Ken', 2))
    for _ in range(4):
        w.pull()
    assert w.ids() == ['TST000002.json.gz', 'TST000002.meta.json'] and os.listdir(P.holding()) == []
    assert P.load_state()['bad']['TST000001']['tries'] == 3 and w.log().count('TST000001') == 1
    w.there('TST000001', raw)
    w.pull()
    assert 'TST000001.json.gz' in w.ids() and not P.load_state()['bad']


def test_a_file_that_disappears_is_no_error(w):
    """its gzip step over there finished between looking and copying: the others come in, the next round takes it"""
    raw = w.there('TST000001'); w.there('TST000002', cap(A, 'Ryu', B, 'Ken', 2)); real = P.open_shared

    def op(path):
        if path.endswith('TST000001.json'):
            (w.share / 'TST000001.json.gz').write_bytes(gzip.compress(raw)); os.remove(path)
        return real(path)
    w.mp.setattr(P, 'open_shared', op)
    w.pull(); assert w.ids() == ['TST000002.json.gz', 'TST000002.meta.json'] and not P.load_state()['bad']
    w.pull(); assert 'TST000001.json.gz' in w.ids()


@pytest.mark.parametrize('how', ['error', 'silence'])
def test_the_share_goes_away_in_the_middle_of_a_copy(w, how):
    """what came before is filed, no half file stays, one log line, and a PC that just stops answering doesn't hang the round"""
    w.there('TST000001', recorded_at='2026-01-05T11:00:00'); w.there('TST000002', cap(A, 'Ryu', B, 'Ken', 2)); real = P.open_shared; w.mp.setattr(P, 'STUCK', 0.5)

    class Cut:
        def __init__(self, f): self.f = f
        def __enter__(self): return self
        def __exit__(self, *a): self.f.close()
        def fileno(self): return self.f.fileno()
        def read(self, n):
            if self.f.tell():
                w.mp.setattr(P, 'answers', lambda s: False)
                if how == 'silence': time.sleep(1.5)
                raise OSError('the network name is gone')
            return self.f.read(100)
    w.mp.setattr(P, 'open_shared', lambda p: Cut(real(p)) if p.endswith('TST000002.json') else real(p))
    t = time.time()
    assert w.pull() == 0 and time.time() - t < 20
    assert w.ids() == ['TST000001.json.gz', 'TST000001.meta.json'] and 'lost while copying' in w.log()
    w.mp.setattr(P, 'open_shared', real); w.mp.setattr(P, 'answers', lambda s: True)
    time.sleep(1.5 if how == 'silence' else 0)   # the thread left behind lets go of its half file
    w.pull()
    assert 'TST000002.json.gz' in w.ids() and 'there again' in w.log() and not os.listdir(P.holding())


def test_the_other_pc_off_is_one_line(w):
    w.mp.setattr(P, 'answers', lambda s: False)
    assert [w.pull() for _ in range(3)] == [0, 0, 0] and w.log().count('\n') == 1


def test_a_closed_port_answers_within_seconds():
    s = socket.socket(); s.bind(('127.0.0.1', 0)); s.close()   # nobody listens on 445 of a made-up address
    t = time.time(); assert P.answers('\\\\192.0.2.1\\replays') is False and time.time() - t < 4


def test_a_refused_sign_in_stops_trying(w):
    """so the account can't lock; --on tries at once"""
    tries = []

    def scan(share):
        tries.append(1); raise P.SignIn('1326')
    w.mp.setattr(P, 'scan', scan)
    for _ in range(3): w.pull()
    assert len(tries) == 1 and w.log().count('sign in to that PC again') == 1
    P.main(['--on']); w.pull(); assert len(tries) == 2


def test_a_capture_of_ours_is_never_replaced(w):
    """same: only its missing row is added. Other and older over there: listed. Other and recorded later there: also copied once
    beside, for `captures replace`. Ours stays byte for byte."""
    ours = cap(A, 'Ryu', B, 'Ken', 9)
    for r in ('TST000001', 'TST000002', 'TST000003'):
        (w.replays / f'{r}.json.gz').write_bytes(gzip.compress(ours))
        (w.replays / f'{r}.meta.json').write_text(json.dumps(dict(replay_id=r, recorded_at='2026-01-05T12:00:00')))
    w.there('TST000001', ours); w.there('TST000002', recorded_at='2026-01-04T12:00:00'); w.there('TST000003', recorded_at='2026-01-06T12:00:00')
    before = w.files(w.replays)
    w.pull(); w.pull()
    assert w.files(w.replays) == before
    assert w.sql('SELECT replay_id FROM captures') == [('TST000001',)]
    d = P.load_state()['differ']
    assert {r: x['newer'] for r, x in d.items()} == {'TST000002': 'here', 'TST000003': 'there'}
    assert sorted(os.listdir(P.again())) == ['TST000003.json.gz', 'TST000003.meta.json'] and w.log().count('recorded again') == 1
    assert 'TST000002' in P.differs(P.load_state(), full=True)


def test_a_game_already_reviewed_is_not_copied(w):
    w.review_db(['TST000001'], 'S'); w.there('TST000001'); w.pull()
    assert not w.ids()


def test_the_time_comes_from_our_list_when_the_sidecar_has_none(w):
    w.approve([('TST000001', '2026-01-05 10:00', VS)]); w.there('TST000001'); w.there('TST000002', cap(A, 'Ryu', B, 'Ken', 2), uploaded_at='2026-01-05 09:00')
    w.pull()
    assert w.sql('SELECT replay_id, uploaded_at, battle_type FROM captures ORDER BY 1') == [('TST000001', '2026-01-05 10:00', 1), ('TST000002', '2026-01-05 09:00', None)]


# ---- sf6.db, switches, overlap --------------------------------------------------------------------------------------------

HOLDER = r'''
import sys, time
sys.path.insert(0, sys.argv[1])
from shotokan.store import lock
lock.POLL = 0.05; lock.CHUNK_SETS = 1
lock.acquire('batch', sys.argv[2], kind='session', session='batch', hours=1, bind_pid=True)
print('held', flush=True)
t = time.time()
while time.time() - t < float(sys.argv[3]):
    time.sleep(0.05)
    if len(sys.argv) > 4 and lock.chunk(db=sys.argv[2]): break
lock.release(sys.argv[2], session='batch')
'''


def _holder(w, seconds, *yields):
    p = subprocess.Popen([sys.executable, '-c', HOLDER, TOOLS, w.db, str(seconds), *yields], stdout=subprocess.PIPE, text=True)
    assert p.stdout.readline().strip() == 'held'
    return p


def test_a_long_job_keeps_sf6db_and_the_files_wait(w):
    """nothing filed, nothing lost, no wait beyond the limit; the next round files them without copying again"""
    w.mp.setenv(lock.WAIT_ENV, '0.01'); w.there('TST000001')
    h = _holder(w, 60)
    try:
        assert w.pull() == 0 and not w.ids() and P.held() == ['TST000001']
    finally:
        h.kill(); h.wait()
    w.mp.setattr(P, 'fetch', lambda *a: pytest.fail('copied twice'))
    w.pull()
    assert w.ids() == ['TST000001.json.gz', 'TST000001.meta.json'] and not P.held() and not lock.status(w.db)


def test_a_batch_lets_the_import_in_at_its_boundary(w):
    w.there('TST000001'); h = _holder(w, 60, 'yield')
    try:
        w.pull()
    finally:
        h.wait(timeout=60)
    assert 'TST000001.json.gz' in w.ids()


def test_a_held_file_that_broke_is_copied_again(w):
    """a power cut after the copy: checked again before it is filed"""
    w.there('TST000001'); P.fetch(str(w.share), 'TST000001', 'json', json.load(open(w.share / 'TST000001.meta.json')), P.holding())
    f = os.path.join(P.holding(), 'TST000001.json.gz'); n = os.path.getsize(f); open(f, 'wb').write(b'\0' * n)
    w.pull(); assert not w.ids()
    w.pull(); assert 'TST000001.json.gz' in w.ids()


@pytest.mark.parametrize('junk', [b'\0' * 100, b'', b'{"sidecar": 1, "re', b'{}'], ids=['zeros', 'empty', 'cut', 'no hash'])
def test_a_damaged_sidecar_in_the_holding_folder_blocks_nothing(w, junk):
    """a power cut: every round stopped there. It is a bad copy: fetched again, the others go on."""
    w.there('TST000001'); w.there('TST000002', cap(A, 'Ryu', B, 'Ken', 2))
    P.fetch(str(w.share), 'TST000001', 'json', json.load(open(w.share / 'TST000001.meta.json')), P.holding())
    open(os.path.join(P.holding(), 'TST000001.meta.json'), 'wb').write(junk)
    w.pull(); assert w.ids() == ['TST000002.json.gz', 'TST000002.meta.json']
    w.pull(); assert 'TST000001.json.gz' in w.ids()


@pytest.mark.parametrize('old', [b'{"replay_id": "TST000001", "uploaded_at": "2025-01-01 00:00"}', b'\0\0'], ids=['readable', 'zeros'])
def test_a_sidecar_without_its_capture_is_kept_aside(w, old):
    (w.replays / 'TST000001.meta.json').write_bytes(old); w.there('TST000001'); w.pull()
    kept = [n for n in w.ids() if n.endswith('.bak')]
    assert len(kept) == 1 and (w.replays / kept[0]).read_bytes() == old and 'TST000001.json.gz' in w.ids()
    assert K.read_sidecar('TST000001')['machine'] == 'PC-B'


@pytest.mark.skipif(os.name != 'nt', reason='the scheduled task')
def test_the_task_script_says_when_python_is_missing(w):
    """it ended with 0, so the task looked fine"""
    d = w.tmp / 'home' / 'tools' / 'batch'; d.mkdir(parents=True); (w.tmp / 'home' / 'history').mkdir()
    (d / 'pc2_import.ps1').write_bytes(open(os.path.join(TOOLS, 'batch', 'pc2_import.ps1'), 'rb').read())
    root = os.environ['SystemRoot']; ps = os.path.join(root, 'System32', 'WindowsPowerShell', 'v1.0', 'powershell.exe')
    for _ in range(2):
        p = subprocess.run([ps, '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', str(d / 'pc2_import.ps1')],
                           env=dict(os.environ, PATH=os.path.join(root, 'System32')), capture_output=True, timeout=120)
        assert p.returncode == 9
    assert (w.tmp / 'home' / 'history' / 'pc2-import.log').read_text().count('Python (py) was not found') == 1


def test_switch_overlap_and_unapproved_code(w):
    from shotokan.publishing import _Lock
    w.there('TST000001')
    P.main(['--off']); w.pull(); assert not w.ids()
    P.main(['--on'])
    lk = _Lock(P._beside('pc2-import.lock')); assert lk.acquire()
    assert w.pull() == 0 and not w.ids()
    lk.release()
    w.mp.setattr(P, '_code', lambda: 'code not approved: x.py'); w.pull(); assert not w.ids()
    w.mp.setattr(P, '_code', lambda: ''); w.pull(); assert w.ids()


def test_the_switch_stops_before_the_next_file(w):
    w.there('TST000001', recorded_at='2026-01-05T11:00:00'); w.there('TST000002', cap(A, 'Ryu', B, 'Ken', 2)); real = P.fetch

    def one(*a):
        real(*a); P._switch('pc2-import.off', True)
    w.mp.setattr(P, 'fetch', one); w.pull()
    assert P.held() == ['TST000001'] and not w.ids()


def test_dry_and_status_write_nothing(w, capsys):
    w.there('TST000001'); before = sorted(os.listdir(w.tmp))
    assert P.main(['--dry', '--share', str(w.share)]) == 0 and P.main(['--status']) == 0
    assert '1 finished ones to copy' in capsys.readouterr().out
    assert sorted(os.listdir(w.tmp)) == before and not w.ids()


@pytest.mark.skipif(os.name != 'nt', reason='Windows file sharing')
def test_a_file_being_read_can_still_be_renamed_there(w):
    """Python's own open() would make the other PC's gzip step fail"""
    w.there('TST000001'); f = w.share / 'TST000001.json'
    with P.open_shared(str(f)) as h:
        os.rename(f, w.share / 'x'); assert h.read(1)


# ---- which lists are reviewed ---------------------------------------------------------------------------------------------

def _set3(w, day=10, first=1):
    """a set of three games between Alpha and Bravo, as list rows"""
    return [(f'TST0000{first + n:02d}', f'2026-01-05 {day}:0{n}', VS) for n in range(3)]


def test_without_an_approval_nothing_is_reviewed(w, capsys):
    for r, *_ in _set3(w): w.there(r)
    w.pull(); assert w.runs == [] and len(w.ids()) == 6
    P.main(['--status']); assert '3 imported from ids_x.txt: waiting, no approved list' in capsys.readouterr().out


def test_an_approved_list_is_reviewed_when_it_is_complete(w):
    rows = _set3(w); w.approve(rows)
    for r, *_ in rows[:2]: w.there(r)
    w.pull(); assert w.runs == []                       # one game still to come
    w.there(rows[2][0]); w.pull()
    assert w.runs == [[[r[0] for r in rows]]]           # one set, in played order
    w.pull(); w.pull()
    assert len(w.runs) == 1 and w.sql('SELECT status FROM review_lists') == [('done',)]
    assert 'WINNER' not in w.log()


def test_a_capture_still_being_written_here_isnt_complete(w):
    """a list recorded on this PC: the recorder writes the sidecar last"""
    rows = _set3(w); w.approve(rows)
    for r, *_ in rows: (w.replays / f'{r}.json').write_bytes(cap(A, 'Ryu', B, 'Ken'))
    w.pull(); assert w.runs == []
    for r, *_ in rows: K.write_sidecar(r)
    w.pull(); assert len(w.runs) == 1


def test_approve_wants_a_yes_and_a_focus(w):
    f = w.tmp / 'ids_t.txt'; f.write_text(f'TST000001  # 2026-01-05 10:00 ranked: {VS}\n')
    for k in (dict(note='', focus=A[0]), dict(note='yes'), dict(note='yes', focus='P-Alpha'), dict(note='yes', focus=ME[0])):
        with pytest.raises(SystemExit): RL.approve(str(f), **k)
    assert w.sql('SELECT count(*) FROM review_lists') == [(0,)]


def test_your_own_games_are_left_out(w):
    """and so is a game no focus player is in; the rest of the list goes on"""
    rows = _set3(w) + [('TST000011', '2026-01-05 11:00', 'P-Alpha (Ryu) vs P-Me (Cammy)'), ('TST000012', '2026-01-05 11:30', 'P-Charlie (Mai) vs P-Bravo (Ken)')]
    w.approve(rows)
    for r, *_ in rows[:3]: w.there(r)
    w.there('TST000011', cap(A, 'Ryu', ME, 'Cammy')); w.there('TST000012', cap(C, 'Mai', B, 'Ken'))
    w.pull(); w.pull()
    assert w.runs == [[[r[0] for r in rows[:3]]]]
    assert w.sql('SELECT replay_id, left_out FROM review_list_ids WHERE left_out IS NOT NULL ORDER BY 1') == [('TST000011', 'own'), ('TST000012', 'nofocus')]
    assert w.sql('SELECT status FROM review_lists') == [('done',)]


def test_without_your_cfn_id_nothing_starts(w):
    w.mp.setattr(paths, 'PLAYER_CFN', None); rows = _set3(w); w.approve(rows)
    for r, *_ in rows: w.there(r)
    w.pull(); assert w.runs == []


def _quiet(w, hours=3):
    old = (T.datetime.now() - T.timedelta(hours=hours)).isoformat(timespec='seconds')
    st = P.load_state(); st['last_new'] = old; P._save(st)
    from shotokan import store
    with RL.short_hold('test'):
        con = store.connect(w.db); con.execute('UPDATE review_lists SET approved_at=?', (old,)); con.commit(); con.close()


def test_an_incomplete_list_after_two_quiet_hours(w):
    """the complete set runs; the one with a missing game waits for it, or for release"""
    rows = _set3(w) + _set3(w, 12, 11); w.approve(rows)
    for r, *_ in rows[:5]: w.there(r)
    w.pull(); _quiet(w, 1); w.pull(); assert w.runs == []
    _quiet(w); w.pull(); w.pull()
    assert w.runs == [[[r[0] for r in rows[:3]]]] and w.log().count('a game is missing') == 1
    RL.set_status('ids_t', 'release'); w.pull(); w.pull()
    assert w.runs[1:] == [[[rows[3][0], rows[4][0]]]] and w.sql('SELECT status FROM review_lists') == [('done',)]


def test_a_missing_game_that_comes_late_completes_its_set(w):
    rows = _set3(w); w.approve(rows)
    for r, *_ in rows[:2]: w.there(r)
    w.pull(); _quiet(w); w.pull(); assert w.runs == []
    w.there(rows[2][0]); w.pull(); assert w.runs == [[[r[0] for r in rows]]]


def test_a_missing_game_without_names_or_a_time_holds_the_list(w):
    """nobody can say whose set it belongs to, or in which order the games were played"""
    rows = _set3(w); w.approve(rows + [('TST000009', '2026-01-05 15:00', 'somebody')], name='ids_a.txt')
    for r, *_ in rows: w.there(r)
    w.pull(); _quiet(w); w.pull(); assert w.runs == []
    RL.set_status('ids_a', 'cancel'); w.approve([(r, None, None) for r, *_ in rows], name='ids_b.txt'); w.pull()
    assert w.runs == []
    con = RL._ro(); assert 'without a Buckler time' in RL.look(con, RL.find(con, 'ids_b'))['wait']; con.close()


def test_held_cancelled_and_switched_off_lists_dont_run(w):
    rows = _set3(w); w.approve(rows)
    for r, *_ in rows: w.there(r)
    RL.set_status('ids_t', 'hold'); w.pull(); assert w.runs == []
    P.main(['--reviews-off']); RL.set_status('ids_t', 'release'); w.pull(); assert w.runs == []
    P.main(['--reviews-on']); w.pull(); assert len(w.runs) == 1


def test_a_game_in_two_lists_is_reviewed_once(w):
    rows = _set3(w); w.approve(rows, name='ids_a.txt'); w.approve(rows, name='ids_b.txt')
    for r, *_ in rows: w.there(r)
    for _ in range(3): w.pull()
    assert len(w.runs) == 1 and w.sql('SELECT status FROM review_lists') == [('done',), ('done',)]


def test_a_patch_flag_holds_its_set(w):
    rows = _set3(w) + _set3(w, 12, 11); w.approve(rows)
    for r, *_ in rows: w.there(r)
    w.there(rows[0][0], recorded_at='2026-01-05T08:00:00')   # recorded before it was uploaded: a clock is off
    from shotokan import patches
    w.mp.setattr(patches, 'check', lambda con, ids=None, **k: dict(flags=[dict(replay_id=rows[0][0], kind='recorded before upload', near=False)], near={}))
    w.mp.setattr(patches, 'format_check', lambda r: 'flagged')
    w.pull(); w.pull()
    assert w.runs == [[[r[0] for r in rows[3:]]]] and 'the patch check flags' in w.log()


def test_two_focus_players_are_one_run_in_played_order(w):
    rows = [('TST000001', '2026-01-05 12:00', VS), ('TST000002', '2026-01-05 10:00', 'P-Charlie (Mai) vs P-Bravo (Ken)')]
    w.approve(rows, focus=f'{A[0]},{C[0]}'); w.there('TST000001'); w.there('TST000002', cap(C, 'Mai', B, 'Ken')); w.pull()
    assert w.runs == [[['TST000002'], ['TST000001']]]
    d = w.sql('SELECT run_dir FROM review_lists')[0][0]
    assert [s['focus_cfn'] for s in json.load(open(os.path.join(d, 'sets.json'), encoding='utf-8'))] == [C[0], A[0]]


def test_a_run_that_stops_holds_its_list(w):
    """with an error, or cut off with the PC: not tried again until release"""
    rows = _set3(w); w.approve(rows); good = RL.queue_run
    for r, *_ in rows: w.there(r)
    w.mp.setattr(RL, 'queue_run', lambda f, out: w.runs.append('x') or 1)
    w.pull(); w.pull(); assert w.runs == ['x'] and w.sql('SELECT status FROM review_lists') == [('held',)]

    def dies(f, out):
        w.runs.append('y'); raise KeyboardInterrupt
    RL.set_status('ids_t', 'release'); w.mp.setattr(RL, 'queue_run', dies)
    with pytest.raises(KeyboardInterrupt): w.pull()
    w.mp.setattr(RL, 'queue_run', good); w.pull()
    assert w.runs == ['x', 'y'] and 'cut off' in w.sql('SELECT why FROM review_lists')[0][0]
    RL.set_status('ids_t', 'release'); w.pull(); assert len(w.runs) == 3


def test_a_set_the_run_leaves_out_is_named_for_a_person(w):
    rows = _set3(w); w.approve(rows)
    for r, *_ in rows: w.there(r)
    w.mp.setattr(RL, 'queue_run', lambda f, out: w.runs.append(1) or 0)   # skipped: needs splitting
    w.pull(); w.pull()
    assert len(w.runs) == 1 and w.sql('SELECT DISTINCT left_out FROM review_list_ids') == [('hand',)] and 'left for you to split: TST000001' in w.log()


def test_a_busy_sf6db_puts_the_review_off(w):
    rows = _set3(w); w.approve(rows)
    for r, *_ in rows: w.there(r)
    P.main(['--reviews-off']); w.pull(); P.main(['--reviews-on']); h = _holder(w, 60)
    try:
        w.pull(); assert w.runs == []
    finally:
        h.kill(); h.wait()
    w.pull(); assert len(w.runs) == 1


def _two(w):
    a, b = _set3(w), [(f'TST0000{n}', f'2026-01-05 11:0{n - 11}', 'P-Alpha (Ryu) vs P-Charlie (Ken)') for n in (11, 12)]
    w.approve(a, name='ids_a.txt'); w.approve(b, name='ids_b.txt')
    for r, *_ in a: w.there(r)
    for r, *_ in b: w.there(r, cap(A, 'Ryu', C, 'Ken'))
    return a, b


@pytest.mark.parametrize('do', ['cancel', 'hold', None])
def test_what_is_said_during_a_run_counts(w, do):
    """the next list was read before the run: its cancel or hold was ignored. Each round starts one list, with a fresh look."""
    a, b = _two(w); real = RL.queue_run

    def run(f, out):
        if do and not w.runs: RL.set_status('ids_b', do)
        return real(f, out)
    w.mp.setattr(RL, 'queue_run', run)
    w.pull(); assert len(w.runs) == 1
    w.pull(); assert len(w.runs) == (1 if do else 2)


def test_a_rebuild_that_is_still_due_is_said(w):
    """a killed queue run leaves T-245's marker; a normal end leaves none and says nothing"""
    from shotokan import globalsteps as GS
    a, b = _two(w); w.pull(); assert 'once-per-batch' not in w.log() and GS.read(paths.DB) is None
    def killed(f, out):
        GS.begin(['K'], ['Ryu'], paths.DB); d = GS.read(paths.DB); d['pid'] = 0; GS._write(d, paths.DB)
        return 1
    w.mp.setattr(RL, 'queue_run', killed); w.pull()
    assert w.log().count('once-per-batch steps are still due') == 1


def test_a_cancel_while_the_plan_is_made_counts(w):
    rows = _set3(w); w.approve(rows); real = RL.plan
    for r, *_ in rows: w.there(r)
    w.mp.setattr(RL, 'plan', lambda *a: (real(*a), RL.set_status('ids_t', 'cancel'))[0])
    w.pull(); w.pull()
    assert w.runs == [] and w.sql('SELECT status, run_started FROM review_lists') == [('cancelled', None)]


def test_a_cancelled_list_stays_cancelled_when_its_run_fails(w):
    rows = _set3(w); w.approve(rows)
    for r, *_ in rows: w.there(r)
    w.mp.setattr(RL, 'queue_run', lambda f, out: RL.set_status('ids_t', 'cancel') or 1)
    w.pull(); assert w.sql('SELECT status, run_started FROM review_lists') == [('cancelled', None)]


@pytest.mark.parametrize('names', [True, False])
def test_a_set_across_two_lists_is_held_not_split(w, names):
    """a request cut into batches in the middle of a set: its two halves would be two unfinished sets. As one list it is reviewed."""
    early, late = _set3(w), _set3(w, 12, 11); who = VS if names else ''
    row = lambda r: (r[0], r[1], who)
    w.approve([row(r) for r in early + late[:1]], name='ids_a.txt'); w.approve([row(r) for r in late[1:]], name='ids_b.txt')
    for r, *_ in early + late: w.there(r)
    for _ in range(3): w.pull()
    assert w.runs == [[[r[0] for r in early]]] and ('other games of it are in ids_b.txt' if names else 'does not name its players') in w.log()
    RL.set_status('ids_a', 'cancel'); RL.set_status('ids_b', 'cancel'); w.approve([row(r) for r in early + late], name='ids_whole.txt'); w.pull()
    assert w.runs[1:] == [[[r[0] for r in late]]]


@pytest.mark.parametrize('after', ['  [cell Rashid a]', ' [ids_x.txt] (src 1000000001)', ' (src 1000000001)  [cell Rashid a] [b]', ''])
def test_labels_after_the_players_are_ignored(w, after):
    """T-330: a label made every game nameless, so 205 of 300 waited for a stranger's list and four sets were cut in two"""
    vs = 'P-Alpha (Ryu) vs P-Bravo (Ken)'
    assert RL.players(f'2026-01-05 10:00 ranked: {vs}{after}') == (('P-Alpha', 'Ryu'), ('P-Bravo', 'Ken'))
    rows = [(r, t, vs + after) for r, t, _ in _set3(w)]
    w.approve([('TST000021', '2026-01-05 10:05', 'P-Charlie (Mai) vs P-Me (Cammy)')], name='ids_other.txt', focus=C[0]); w.approve(rows)
    for r, *_ in rows: w.there(r)
    w.pull(); assert w.runs == [[[r[0] for r in rows]]]


def test_a_bracket_in_a_name_stays():
    assert RL.players('2026-01-05 10:00 ranked: [ABC] One (Ryu) vs Two [x] (Ken)  [cell a]') == (('[ABC] One', 'Ryu'), ('Two [x]', 'Ken'))
    assert RL.players('2026-01-05 10:00 ranked: One (Ryu) vs Two [x]') is None and RL.players(None) is None


def test_approve_refuses_a_list_it_cannot_read(w, capsys):
    """most comments unreadable: refused unless asked for; a few: said; a list without names isn't asked"""
    bad = [(r, t, 'P-Alpha (Ryu) vs P-Bravo (Ken) - rerun') for r, t, _ in _set3(w)]
    with pytest.raises(SystemExit, match='3 of 3 comments'): w.approve(bad)
    assert w.sql('SELECT count(*) FROM review_lists') == [(0,)]
    w.approve(bad, unnamed=True); assert w.sql('SELECT count(*) FROM review_lists') == [(1,)]
    capsys.readouterr(); w.approve(_set3(w) + [('TST000009', '2026-01-05 15:00', 'somebody')]); assert "can't be read in 1 comments" in capsys.readouterr().out
    w.approve([(r, t, '') for r, t, _ in _set3(w)]); assert "can't be read" not in capsys.readouterr().out


def test_no_result_gets_into_the_run_log():
    """the filter in front of run.log: only lines known to be harmless, whatever a later queue run prints"""
    lines = ['##### set 3: 2026-01-05 10:00 P-Alpha Ryu vs P-Bravo (Ken) 3 games', '  predicted P-Alpha 2-1 (Low) | x', '  INGESTED | P-Alpha 2-0 (rounds 4-1) | Right winner',
             '  SPLIT NEEDED after game 2 -- skipped, handle by hand', 'P-Alpha won', '##### set 4: P-Alpha won 2-0', '  backup: x.gz']
    out = [RL.safe_line(x) for x in lines]
    assert out == ['##### set 3', None, '  ingested', '  needs splitting by hand, skipped', None, '##### set 4', '  backup: x.gz']


# ---- bundles: the zip route, and T-230 -------------------------------------------------------------------------------------

def test_bundle_export_takes_the_folder_and_refuses_an_empty_one(w, capsys):
    """T-230: the recorder's folder isn't the command line's; an empty zip looked like a finished export"""
    w.there('TST000001'); out = w.tmp / 'out'
    with pytest.raises(SystemExit, match='0 captures'): K.bundle_export(str(out))
    assert not out.exists() or not os.listdir(out)
    z = K.bundle_export(str(out), folder=str(w.share))
    assert os.path.exists(z) and str(w.share) in capsys.readouterr().out
    n = K.inbox_import(z, db=w.db)
    assert n['imported'] == 1 and n['bad'] == 0 and w.ids() == ['TST000001.json.gz', 'TST000001.meta.json']
    lock._held.pop(lock.path(w.db), None); lock.release(w.db, force=True)
    assert w.sql('SELECT replay_id, machine FROM captures') == [('TST000001', 'PC-B')]


def test_a_bad_capture_in_a_zip_doesnt_stop_the_others(w):
    raw = w.there('TST000001'); (w.share / 'TST000001.json').write_bytes(raw[:-10]); w.there('TST000002', cap(A, 'Ryu', B, 'Ken', 2))
    n = K.inbox_import(str(w.share), db=w.db)
    assert (n['imported'], n['bad']) == (1, 1) and w.ids() == ['TST000002.json.gz', 'TST000002.meta.json']
