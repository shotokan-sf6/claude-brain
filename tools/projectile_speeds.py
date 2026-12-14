"""Fit projectile flight per character and throwing move from the captures -> frame_data/projectile_speeds.json (2026-12-13).

  python projectile_speeds.py [--replays DIR] [--workers N] [--out FILE] [--cache FILE] [--from-cache FILE]

--cache writes the scanned samples to FILE; --from-cache refits from such a file without reading the captures.

For every object in every capture's projectile log (shared_core_projectiles.instances) that touched the defender (hit,
blocked, parried or absorbed) while the defender stood in front of the thrower, one sample: frames from the object
appearing to contact (t) and the distance from where the thrower stood when it appeared to the defender at contact (d).
Per character and action ID (the game's own ID: one move name such as SPA_SONICBOOM covers several IDs, one per version),
a line d = offset + speed x t is fitted by least squares, outliers past 3 robust SDs dropped and refitted. `offset` folds in
where the object appears and the box widths, so offset + speed x t is how far the object reaches a standing defender t
frames after it appears.

kind: super (thrown by a super), unknown (fewer than MIN_N contacts and no tracked flight), object (contact time doesn't
grow with distance: placed or attached objects), fireball (speed >= MIN_SPEED and the line explains at least half the
spread). Captures from v3.7 log positions (projectile_pos): their measured per-frame travel is kept next to the fit
(measured_speed, measured_n) and decides the kind when there are too few contacts to fit. Hand fixes go in the file's
"overrides" ({character: {action_id: kind}}), which a refit keeps. Distances are capture units (squares = units / 2).
Rerun after big capture batches or a game patch (action IDs can move).
"""
import datetime, glob, json, os, statistics as st, sys
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths   # loads tools\.env before the analyzer reads it
import shared_core_analyze as A, shared_core_projectiles as PJ

MIN_N, MIN_SPEED, MIN_T_SD, MIN_R2 = 8, 0.015, 2.0, 0.5
TOUCH = ('hit', 'blocked', 'parried', 'absorbed')


def scan(path):
    """(samples, objects, measured) from one capture: samples (char, aid, raw, t, d); objects (char, aid, raw, contact, life);
    measured (char, aid, speed)."""
    try:
        d = A.load_capture(path)
    except Exception:
        return [], [], []
    fr, names, info = d.get('frames') or [], d.get('move_names', {}), d.get('info', {})
    if not fr or not d.get('projectiles'): return [], [], []
    idx = {f.get('i'): k for k, f in enumerate(fr)}
    char = {'p1': info.get('p1_char'), 'p2': info.get('p2_char')}
    samples, objects, measured = [], [], []
    for x in PJ.instances(d['projectiles'], idx, d.get('projectile_pos')):
        s = x['side']
        if s not in char: continue
        o = 'p2' if s == 'p1' else 'p1'
        raw = A.mname(names, s, x['master'])
        k0, kc = x['k0'], x['kc']
        life = (x['ke'] - k0) if x['ke'] is not None else None
        objects.append((char[s], x['master'], raw, kc is not None, life))
        ms = PJ.measured_speed(x)
        if ms is not None: measured.append((char[s], x['master'], ms))
        if kc is None or kc <= k0 or fr[kc].get('round') != fr[k0].get('round'): continue
        if PJ.contact_kind(x['code'], fr[kc][o].get('act_st_name')) not in TOUCH: continue
        face = 1 if fr[k0][s].get('dir') == 1 else -1
        x0, xo0, xoc = fr[k0][s].get('posX') or 0, fr[k0][o].get('posX') or 0, fr[kc][o].get('posX') or 0
        if (xo0 - x0) * face <= 0 or (xoc - x0) * face <= 0: continue   # defender behind the thrower
        samples.append((char[s], x['master'], raw, kc - k0, abs(xoc - x0)))
    return samples, objects, measured


def fit(ts, ds):
    """Least squares d = a + b t with one pass of outlier removal: (b, a, sd, r2, n) or None."""
    def ls(T, D):
        mt, md = st.mean(T), st.mean(D)
        var = sum((t - mt) ** 2 for t in T)
        if var == 0: return None
        b = sum((t - mt) * (d - md) for t, d in zip(T, D)) / var
        return b, md - b * mt
    r = ls(ts, ds)
    if not r: return None
    res = [d - (r[1] + r[0] * t) for t, d in zip(ts, ds)]
    mad = st.median(abs(e) for e in res) * 1.4826
    keep = [i for i, e in enumerate(res) if abs(e) <= max(3 * mad, 0.15)]
    if len(keep) >= MIN_N and len(keep) < len(ts):
        ts, ds = [ts[i] for i in keep], [ds[i] for i in keep]
        r = ls(ts, ds) or r
    b, a = r
    res = [d - (a + b * t) for t, d in zip(ts, ds)]
    md = st.mean(ds); sst = sum((d - md) ** 2 for d in ds)
    r2 = 1 - sum(e * e for e in res) / sst if sst else 0.0
    return b, a, st.pstdev(res), r2, len(ts)


def scan_all(files, workers=None):
    """Every capture's (samples, objects, measured), concatenated."""
    allS, allO, allM = [], [], []
    with ProcessPoolExecutor(max_workers=workers or max(1, (os.cpu_count() or 2) - 1)) as ex:
        for n, (samples, objects, measured) in enumerate(ex.map(scan, files, chunksize=8), 1):
            allS += samples; allO += objects; allM += measured
            if n % 500 == 0: print(f'{n}/{len(files)} captures', flush=True)
    return allS, allO, allM


def build(scanned, overrides=None):
    S, O, M = {}, {}, {}
    samples, objects, measured = scanned
    for c, a, raw, t, d in samples: S.setdefault((c, a), []).append((t, d))
    for c, a, raw, contact, life in objects:
        e = O.setdefault((c, a), dict(raw=raw, n=0, contacts=0, lives=[]))
        e['n'] += 1; e['contacts'] += contact
        if life is not None: e['lives'].append(life)
    for c, a, v in measured: M.setdefault((c, a), []).append(v)
    moves = {}
    for (c, a), e in sorted(O.items(), key=lambda kv: (str(kv[0][0]), kv[0][1])):
        raw = e['raw'] or ''
        label = A.pretty(raw, c) if raw and not raw.startswith('_') else str(a)
        smp = S.get((c, a), [])
        out = dict(name=raw, label=label, objects=e['n'], contacts=e['contacts'], samples=len(smp),
                   life_median=int(st.median(e['lives'])) if e['lives'] else None)
        mv = M.get((c, a), [])
        if mv: out.update(measured_n=len(mv), measured_speed=round(st.median(mv), 4))
        f = fit([t for t, _ in smp], [d for _, d in smp]) if len(smp) >= MIN_N else None
        if f:
            b, off, sd, r2, n = f
            out.update(speed=round(b, 4), offset=round(off, 3), sd=round(sd, 3), r2=round(r2, 3), fit_n=n,
                       t_sd=round(st.pstdev([t for t, _ in smp]), 1))
        if raw.startswith(('SAA', 'CAA')): kind = 'super'
        elif f and out['t_sd'] >= MIN_T_SD: kind = 'fireball' if out['speed'] >= MIN_SPEED and out['r2'] >= MIN_R2 else 'object'
        elif f: kind = 'object'
        elif mv: kind = 'fireball' if out['measured_speed'] >= MIN_SPEED else 'object'
        else: kind = 'unknown'
        ov = (overrides or {}).get(c, {}).get(str(a))
        if ov and ov != kind: out['kind_fitted'], kind = kind, ov   # hand fix: kept as is by the sibling rule below
        out['kind'] = kind
        moves.setdefault(c or 'unknown', {})[str(a)] = out
    # Siblings (one move name, several IDs): an ID whose own fit moves (speed and r2 past the bars) is a fireball when a
    # sibling is one (fast fireballs used up close have too little spread in contact time: Luke's Sand Blast); an ID
    # with no fit takes the kind most of its siblings' objects have.
    for c, mm in moves.items():
        names = {}
        for a, e in mm.items(): names.setdefault(e['name'], []).append(e)
        for sib in names.values():
            if len(sib) < 2: continue
            fb = any(e['kind'] == 'fireball' for e in sib)
            for e in sib:
                if fb and e['kind'] == 'object' and 'kind_fitted' not in e and e.get('speed', 0) >= MIN_SPEED and e.get('r2', 0) >= MIN_R2:
                    e['kind'], e['kind_from'] = 'fireball', 'name'
            votes = {}
            for e in sib:
                if e['kind'] in ('fireball', 'object'): votes[e['kind']] = votes.get(e['kind'], 0) + e['objects']
            if votes:
                top = max(votes, key=votes.get)
                for e in sib:
                    if e['kind'] == 'unknown': e['kind'], e['kind_from'] = top, 'name'
    return moves


def main(argv):
    rep = argv[argv.index('--replays') + 1] if '--replays' in argv else paths.REPLAYS
    workers = int(argv[argv.index('--workers') + 1]) if '--workers' in argv else None
    out = argv[argv.index('--out') + 1] if '--out' in argv else PJ.SPEEDS_FILE
    files = sorted(set(glob.glob(os.path.join(rep, '*.json.gz')) + [f for f in glob.glob(os.path.join(rep, '*.json')) if not f.endswith('.meta.json')]))
    try:
        overrides = json.load(open(out, encoding='utf-8')).get('overrides', {})
    except (OSError, ValueError):
        overrides = {}
    if '--from-cache' in argv:
        scanned = json.load(open(argv[argv.index('--from-cache') + 1], encoding='utf-8'))
    else:
        print(len(files), 'captures', flush=True)
        scanned = scan_all(files, workers)
        if '--cache' in argv: json.dump(scanned, open(argv[argv.index('--cache') + 1], 'w', encoding='utf-8'))
    moves = build(scanned, overrides)
    doc = {'_about': 'Projectile flight per character and action ID, fitted from the captures by tools/projectile_speeds.py. '
                     'speed: capture units per frame; offset: units (distance from where the thrower stood when the object appeared to a standing '
                     'defender at contact, at t = 0); sd: fit residual, units; squares = units / 2. kind: fireball / object / super / unknown. '
                     'overrides: hand fixes {character: {action_id: kind}}, kept on refit.',
           'fitted': datetime.date.today().isoformat(), 'captures': len(files), 'overrides': overrides, 'moves': moves}
    json.dump(doc, open(out, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    kinds = {}
    for c, mm in moves.items():
        for a, e in mm.items(): kinds[e['kind']] = kinds.get(e['kind'], 0) + 1
    print('wrote', out, kinds)


if __name__ == '__main__':
    main(sys.argv[1:])
