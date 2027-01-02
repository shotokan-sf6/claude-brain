r"""Jump types from the database (T-56, shog 2026-12-16, option C: arc specials get their own jump type).

  retype(con, set_key)      -> sets jump_ins.jump_type 'arc special' / 'jump' from the stored jump_attack label
                               (shared_core_antiair.ARC_SPECIALS; super jumps are left alone) and recounts the set's jump-in
                               counters in set_stats / game_stats (shared_core_db.defense_metrics, the same code the ingest uses)
  backfill(db, only=None)   -> every set (or one)
  table(con)                -> text: arc specials per character (thrown and faced), and the default anti-air rate against
                               the rate with arc specials included, by MR band

The analyzer sets the type on every new analysis (shared_core_antiair.jump_ins); this module is for a change to the list
without a re-analysis (`py tools\cli.py jumps retype`). Only sets whose jump-in counters exist (set_stats 'jump_ins') are
recounted: a set analysed before jump-ins were read has no rows, and zeros would read as "no jumps".
"""
import collections as C, os, sys

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

COLS = ('rowid', 'replay_id', 'jumper_id', 'defender_id', 'jump_attack', 'result', 'defender_free', 'opened', 'context', 'jump_type', 'cancel_from', 'answer', 'aa_special', 'after_whiff', 'frames_left', 'dp_input', 'fireball_situation', 'fireball_left')


def late_readable(con, set_key):
    """{(replay_id, player_id): can a late anti-air be read for this player} (T-326), from the character and the controls, as the analyzer does."""
    import shared_core_antiair as AA
    return {(rid, p): bool(AA.late_motions(ch, AA.motions_of(ch, None if ctl is None else ctl == 1)))
            for rid, *g in con.execute('SELECT replay_id, p1_player_id, p1_char, p1_control, p2_player_id, p2_char, p2_control FROM games WHERE set_key=?', (set_key,))
            for p, ch, ctl in (g[:3], g[3:])}


def _rows(con, set_key):
    out = []; late = late_readable(con, set_key)
    for r in con.execute(f"SELECT {', '.join(COLS)} FROM jump_ins WHERE set_key=?", (set_key,)):
        x = dict(zip(COLS, r))
        x['jumper'], x['defender'] = x['jumper_id'], x['defender_id']
        x['defender_free'] = bool(x['defender_free']); x['late_read'] = late.get((x['replay_id'], x['defender_id']), False)
        out.append(x)
    return out


def jump_keys():
    """The counter names defense_metrics writes from jump-ins (whatever the rows hold)."""
    import shared_core_db as D
    row = dict(jumper=1, defender=2, result='blocked', defender_free=True, opened=False, context='neutral', jump_type='jump', cancel_from=None, answer='none', late_read=True, fireball_situation=None)
    return sorted(set(D.defense_metrics(None, [row], 1)) | set(D.defense_metrics(None, [row], 2)))


def retype(con, set_key):
    import shared_core_antiair as AA, shared_core_db as D
    if not con.execute("SELECT 1 FROM set_stats WHERE set_key=? AND metric='jump_ins' LIMIT 1", (set_key,)).fetchone():
        return None
    chars = {}
    games = con.execute('SELECT replay_id, p1_player_id, p2_player_id, p1_char, p2_char FROM games WHERE set_key=?', (set_key,)).fetchall()
    for rid, p1, p2, c1, c2 in games:
        chars[(rid, p1)] = c1; chars[(rid, p2)] = c2
    rows = _rows(con, set_key)
    upd = []
    for x in rows:
        if x['jump_type'] == 'super jump': continue
        t = AA.ARC if AA.is_arc_special(x['jump_attack'], chars.get((x['replay_id'], x['jumper_id']))) else 'jump'
        if t != x['jump_type']:
            upd.append((t, x['rowid'])); x['jump_type'] = t
    con.executemany('UPDATE jump_ins SET jump_type=? WHERE rowid=?', upd)
    pids = {p for g in games for p in g[1:3] if p is not None}
    out = {}
    for p in pids:
        m = D.defense_metrics(None, rows, p); out[p] = m
        con.executemany('INSERT OR REPLACE INTO set_stats VALUES (?,?,?,?)', [(set_key, p, k, v) for k, v in m.items()])
        for rid, *_ in games:
            if (rid, p) not in chars: continue
            mg = D.defense_metrics(None, [x for x in rows if x['replay_id'] == rid], p)
            con.executemany('INSERT OR REPLACE INTO game_stats VALUES (?,?,?,?,?,?)', [(set_key, rid, p, chars[(rid, p)], k, v) for k, v in mg.items()])
    return dict(changed=len(upd), arc=sum(x['jump_type'] == AA.ARC for x in rows), rows=len(rows), players=out)


def backfill(db, only=None, quiet=False):
    """Every set (or one): jump types from the labels and the jump-in counters recounted. Back up first (the CLI does)."""
    import sqlite3
    from . import store as STORE
    con = sqlite3.connect(db); STORE.ensure(con, db)
    keys = [r[0] for r in con.execute('SELECT set_key FROM sets' + (' WHERE set_key LIKE ?' if only else ''), ((only + '%',) if only else ()))]
    tot = C.Counter()
    from .store import chunk as _chunk   # T-150: clean points for the writer lock (a waiting short job gets in)
    for n, k in enumerate(keys, 1):
        r = retype(con, k)
        if r is None: tot['skipped (no jump-in counters)'] += 1; continue
        tot['sets'] += 1; tot['rows changed'] += r['changed']; tot['arc specials'] += r['arc']; tot['jump-ins'] += r['rows']
        _chunk(con)
        if n % 500 == 0:
            con.commit()
            if not quiet: print(f'{n}/{len(keys)} sets', flush=True)
    con.commit(); con.close()
    return dict(tot)


def table(con):
    """Arc specials by character and label, and the anti-air rate by MR band with and without them (non-excluded sets)."""
    from . import sweeps
    L = ['Arc specials (jump_type "arc special"): by character and first air attack', '', '| Character | Move | Jumps | Free to anti-air | Anti-aired |', '|---|---|---|---|---|']
    T = C.Counter(); F = C.Counter(); A = C.Counter()
    q = '''SELECT g.p1_char, j.jump_attack, j.defender_free, j.result FROM jump_ins j JOIN games g ON g.replay_id = j.replay_id AND g.p1_player_id = j.jumper_id
           JOIN sets s ON s.set_key = j.set_key WHERE j.jump_type = 'arc special' AND COALESCE(s.excluded,'') = ''
           UNION ALL SELECT g.p2_char, j.jump_attack, j.defender_free, j.result FROM jump_ins j JOIN games g ON g.replay_id = j.replay_id AND g.p2_player_id = j.jumper_id
           JOIN sets s ON s.set_key = j.set_key WHERE j.jump_type = 'arc special' AND COALESCE(s.excluded,'') = '' '''
    for ch, mv, fr, res in con.execute(q):
        k = (ch or '', mv or ''); T[k] += 1; F[k] += bool(fr); A[k] += bool(fr) and res in ('anti-air', 'air-to-air', 'trade')
    for k in sorted(T):
        L.append(f'| {k[0]} | {k[1]} | {T[k]} | {F[k]} | {A[k]} ({100 * A[k] / F[k]:.0f}%) |' if F[k] else f'| {k[0]} | {k[1]} | {T[k]} | 0 | - |')
    notable = {p for p, in con.execute("SELECT player_id FROM player_flags WHERE flag='notable'")}
    mr = {}
    for k, f, o, fm, om in con.execute("SELECT set_key, focus_player_id, opp_player_id, focus_mr_start, opp_mr_start FROM sets WHERE COALESCE(excluded,'')=''"):
        mr[(k, f)] = fm; mr[(k, o)] = om
    B = C.defaultdict(C.Counter)
    for k, p, metric, v in con.execute("SELECT set_key, player_id, metric, value FROM set_stats WHERE metric IN ('jump_ins_free','jump_ins_anti_aired','jump_ins_free_all','jump_ins_anti_aired_all','arc_faced_free','arc_faced_aa')"):
        if (k, p) not in mr: continue
        b = sweeps.band(mr[(k, p)], p in notable)
        if b: B[b][metric] += v or 0; B['all'][metric] += v or 0
    pct = lambda a, b: f'{100 * a / b:.1f}%' if b else '-'
    L += ['', 'Anti-air rate (jumps faced while free to anti-air), default (arc specials left out) vs with them, by the defender\'s MR band', '',
          '| Band | Default: free | Default rate | Arc specials: free | Arc rate | All: free | All rate |', '|---|---|---|---|---|---|---|']
    for b in [x[0] for x in sweeps.BANDS] + ['notable', 'all']:
        t = B[b]
        L.append(f"| {b} | {int(t['jump_ins_free']):,} | {pct(t['jump_ins_anti_aired'], t['jump_ins_free'])} | {int(t['arc_faced_free']):,} | "
                 f"{pct(t['arc_faced_aa'], t['arc_faced_free'])} | {int(t['jump_ins_free_all']):,} | {pct(t['jump_ins_anti_aired_all'], t['jump_ins_free_all'])} |")
    return '\n'.join(L)
