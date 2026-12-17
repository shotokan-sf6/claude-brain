"""Report data section `drc` (2026-12-16): the 2MK~Drive Rush break-even study (shotokan/drc.py) as report tables, so the
2MK Drive Rush efficiency report is a spec that `report rebuild` refreshes (it was hand-patched by work\\drc-2026-12-04\\build_report.py).

  ["section", "drc", {"part": P, "exclude_player": NAME|CFN|[...], "min_cancels": 20, "group": G, "by": "band", "note": true, ...}]
  part  characters  per character: cancels, combo rate, combo / pressure / plain-block values, gain on hit / block, bar
                    value (* = the pooled fallback), break-even (damage / margin), verdict; "(hint)" under 60 cancels
        winsplit    player-sets (decided, not excluded) with min_set+ cancels (default 3) by their combo rate against
                    their character's break-evens: player-sets and set win rate per bucket
        players     per player and character: sets, cancels, combo / pressure / whiff, combo rate, the character's
                    break-even and the verdict; args char (one character), players (names / CFN IDs to list, any count),
                    min (cancels, default 20), limit (default 25)
        bands       (T-47, 2026-12-16) per character and group: player-sets, cancels, combo rate, combo / pressure /
                    plain-block values from the stored per-set counters (set_stats / game_stats drc_*, ingest step `drc`),
                    the character's break-even (from the whole database, or without exclude_player) and the verdict.
                    Groups: MR band at the set start (<=1600, 1601-1799, 1800+, MR unknown; the mr-band reports' cut
                    points), not notable (all) and notable; args char (one character), pooled (true: one row per group
                    over every listed character, against the cancel-weighted break-even), groups (subset of low, mid,
                    high, unknown, others, notable), min (cancels per row, default 20)
  group             (characters, winsplit, players) a comparison group as in other sections (sections.select: a preset
                    or {"band": "low|mid|high", "notable": true|false, "mr_min": N, "char": C, ...}): the whole model,
                    break-evens and bar values included, is recomputed from that group's player-sets only
  by: "band"        (characters, winsplit) one table per group: <=1600, 1601-1799, 1800+ (not notable) and notable,
                    each with its own break-evens (small groups fall back to the pooled bar value; fewer rows clear min)
  exclude_player    leaves those players' cancels, combos and blocked 2MKs out of every number, the break-evens included
                    (the bias check "without the player in focus"); min_cancels: characters with fewer are left out.
The model is computed once per (exclude_player, min_cancels) per report and shared by the parts.
"""
from .. import drc as DRC
from . import sections as SX

BUCKETS = (('above margin', 'At or above the margin break-even'), ('between', 'Between the damage and margin break-evens'),
           ('below damage', 'Below the damage break-even'))


def _f(x):
    return f'{x:,}'


def _sg(x):
    return f'+{x:,}' if x >= 0 else f'-{-x:,}'


def _pc(x):
    return '-' if x is None else f'{round(x * 100)}%'


def _ids(ctx, who):
    if not who: return ()
    return tuple(sorted({SX.player_id(ctx, w) for w in (who if isinstance(who, list) else [who])}))


BY_BAND = (('<=1600 MR', {'band': 'low', 'notable': False}), ('1601-1799 MR', {'band': 'mid', 'notable': False}),
           ('1800+ MR', {'band': 'high', 'notable': False}), ('Notable', {'notable': True}))


def _gkey(g):
    import json
    return None if g is None else json.dumps(g, sort_keys=True, default=str)


def _model(ctx, exclude_player=None, min_cancels=DRC.MIN_CANCELS, group=None):
    ex = _ids(ctx, exclude_player)
    cache = ctx.setdefault('drc_cache', {})
    if 'data' not in cache: cache['data'] = DRC.load(ctx['con'])
    key = (ex, min_cancels, _gkey(group))
    if key not in cache:
        only = None if group is None else set(SX.select(ctx, group))
        cache[key] = DRC.model(ctx['con'], ex, min_cancels, _data=cache['data'], only=only)
    return cache[key]


def _without(ctx, res):
    if not res['exclude']: return ''
    names = dict(ctx['con'].execute('SELECT player_id, name FROM players'))
    return ', without ' + ', '.join(names.get(p, str(p)) for p in res['exclude'])


def _be_ref(ctx, res):
    """Which break-even table a part used: the full one, or the one computed without the excluded players."""
    w = _without(ctx, res)
    return f"break-evens computed{w}" if w else "break-evens in the per-character table"


def characters(ctx, res, note=True):
    rows = []
    for r in sorted(res['rows'], key=lambda r: -r['attempts']):
        nm = SX.CHAR_NAME.get(r['char'], r['char']) + (' (hint)' if r['attempts'] < DRC.HINT else '')
        rows.append([nm, _f(r['attempts']), _pc(r['rate']), _f(r['combo_value']), _f(r['pressure_value']), _f(r['plain_block']),
                     _sg(r['d_hit']), _sg(r['d_block']), f"{r['bar']}*" if r['bar_src'] == 'pooled' else str(r['bar']),
                     f"{_pc(r['be_damage'])} / {_pc(r['be_margin'])}", r['verdict']])
    out = [['table', ['Character', 'Cancels', 'Combo rate', 'Combo value', 'Pressure value', 'Plain blocked 2MK', 'Gain on hit',
                      'Gain on block', 'Bar value', 'Break-even (damage / margin)', 'Verdict'], rows]]
    if note:
        left = [f"{SX.CHAR_NAME.get(c, c)} {n}" for c, n in sorted(res['left_out'].items(), key=lambda x: -x[1]) if c not in DRC.SUPER_JUMP_CHARS]
        sj = []
        for c, nm in DRC.SUPER_JUMP_CHARS.items():
            n = res['counts'].get(c, 0); listed = any(r['char'] == c for r in res['rows'])
            sj.append(f"{nm} has {n:,} 2MK Drive Rush cancels{'' if listed else ', so is not listed'}: 2MK~Drive Rush is rare for {nm} because "
                      "her Drive goes to super jump cancels.")
        out.append(['note', f"{res['cancels']:,} 2MK Drive Rush cancels, {len(res['rows'])} characters with {res['min_cancels']}+ (excluded sets "
                            f"left out{_without(ctx, res)}). Gain on hit = combo value - a plain 2MK hit (base damage + the plain blocked value); "
                            f"gain on block = pressure value - plain blocked 2MK. Bar value * = the pooled value, {res['pool_bar']} (too few "
                            "routes of the character's own). \"Efficient\": the combo rate clears the margin line. \"Pays at full Drive\": it clears "
                            "the damage line only, so it's fine with Drive to spare and a leak once Drive is low. \"Below break-even\": it clears "
                            f"neither. Under {DRC.HINT} cancels: a hint. "
                            + (f"Left out (under {res['min_cancels']} cancels): {', '.join(left)}. " if left else '') + ' '.join(sj)])
    return out


def winsplit(ctx, res, min_set=DRC.SET_MIN, note=True):
    ws = DRC.win_split(ctx['con'], res, min_set=min_set)
    rows = [[lab, _f(ws[k]['n']), _pc(ws[k]['win'])] for k, lab in BUCKETS if k in ws]
    out = [['table', [f"Player-set's 2MK cancel combo rate ({min_set}+ cancels)", 'Player-sets', 'Set win rate'], rows]]
    if note:
        out.append(['note', f"{sum(v['n'] for v in ws.values()):,} player-sets (one player's side of a decided, not excluded set) with "
                            f"{min_set}+ 2MK Drive Rush cancels on a listed character{_without(ctx, res)}, against that character's "
                            f"{_be_ref(ctx, res)}. Part of this is the result itself: players who win land more buttons."])
    return out


def players(ctx, res, char=None, players=None, min=DRC.MIN_CANCELS, limit=25, note=True):
    want = set(_ids(ctx, players)) if players else None
    ps = DRC.player_split(ctx['con'], res, char=char, min_cancels=1 if want else min)
    if want: ps = [p for p in ps if p['player_id'] in want]
    ps = ps[:limit]
    rows = [[p['name'], SX.CHAR_NAME.get(p['char'], p['char']), p['sets'], _f(p['cancels']), _f(p['combo']), _f(p['pressure']), _f(p['whiff']),
             _pc(p['rate']), f"{_pc(p['be_damage'])} / {_pc(p['be_margin'])}" if p['be_damage'] is not None else '-', p['verdict']] for p in ps]
    out = [['table', ['Player', 'Character', 'Sets', 'Cancels', 'Combo', 'Pressure', 'Whiff', 'Combo rate', 'Break-even (damage / margin)', 'Verdict'], rows]]
    if note:
        who = 'the listed players' if want else f"players with {min}+ cancels on one character" + (f" ({SX.CHAR_NAME.get(char, char)})" if char else '')
        out.append(['note', f"2MK Drive Rush cancels of {who}, most first (up to {limit}){_without(ctx, res)}: combo (it hit), pressure (blocked), "
                            f"whiff. Break-even is the character's, from the {_be_ref(ctx, res)}."])
    return out


def bands(ctx, res, char=None, pooled=False, groups=None, min=DRC.MIN_CANCELS, note=True):
    rs = DRC.band_split(ctx['con'], res, char=char, pooled=pooled, min_cancels=min, groups=groups)
    rows = [['All listed characters' if r['char'] == 'all' else SX.CHAR_NAME.get(r['char'], r['char']), r['label'] + (' (hint)' if r['cancels'] < DRC.HINT else ''),
             _f(r['player_sets']), _f(r['cancels']), _pc(r['rate']), '-' if r['combo_value'] is None else _f(r['combo_value']),
             '-' if r['pressure_value'] is None else _f(r['pressure_value']), '-' if r['plain_block'] is None else _sg(r['plain_block']),
             f"{_pc(r['be_damage'])} / {_pc(r['be_margin'])}", r['verdict']] for r in rs]
    out = [['table', ['Character', 'Group', 'Player-sets', 'Cancels', 'Combo rate', 'Combo value', 'Pressure value', 'Plain blocked 2MK',
                      'Break-even (damage / margin)', 'Verdict'], rows]]
    if note:
        be = ("the cancel-weighted mean of each character's break-even (every character's cancels against its own line)" if pooled
              else f"the character's, from the {_be_ref(ctx, res)}")
        out.append(['note', f"2MK Drive Rush cancels by the player's MR band at the set start (the mr-band reports' cut points; notables apart, "
                            f"\"Not notable (all)\" = the bands together plus MR unknown){_without(ctx, res)}, from the per-set counters stored at "
                            f"ingest (excluded sets left out; rows under {min} cancels left out, under {DRC.HINT} a hint). Combo rate = cancels "
                            f"that comboed. Break-even is {be}: the band's combo rate is judged against the same line, so a band below it "
                            "pays less for the 3 bars than the character's cancels do on average. Combo / pressure / plain-block values "
                            f"are the band's own (net damage, as in the per-character table; plain blocked 2MK \"-\" under {DRC.PLAIN_MIN} of them)."])
    return out


def _by_band(ctx, exclude_player, min_cancels, fn):
    out = []
    for lab, g in BY_BAND:
        res = _model(ctx, exclude_player, min_cancels, g)
        part = fn(res)
        out.append(['note', f"{lab}: {res['cancels']:,} cancels, {len(res['rows'])} characters with {res['min_cancels']}+ (break-evens and bar "
                            f"values from this group's player-sets only; pooled bar value {res['pool_bar']})."])
        out += part
    return out


def section(ctx, part='characters', exclude_player=None, min_cancels=DRC.MIN_CANCELS, note=True, group=None, by=None, **a):
    if by not in (None, 'band'): raise ValueError(f'drc: unknown by {by!r} (band)')
    if by and part not in ('characters', 'winsplit'): raise ValueError('drc: by "band" works with parts characters and winsplit')
    if by and group is not None: raise ValueError('drc: give group or by, not both')
    if part == 'characters':
        if by: return _by_band(ctx, exclude_player, min_cancels, lambda r: characters(ctx, r, note))
        return characters(ctx, _model(ctx, exclude_player, min_cancels, group), note)
    if part == 'winsplit':
        if by: return _by_band(ctx, exclude_player, min_cancels, lambda r: winsplit(ctx, r, a.get('min_set', DRC.SET_MIN), note))
        return winsplit(ctx, _model(ctx, exclude_player, min_cancels, group), a.get('min_set', DRC.SET_MIN), note)
    if part == 'players':
        return players(ctx, _model(ctx, exclude_player, min_cancels, group), a.get('char'), a.get('players'), a.get('min', DRC.MIN_CANCELS), a.get('limit', 25), note)
    if part == 'bands':
        return bands(ctx, _model(ctx, exclude_player, min_cancels), a.get('char'), a.get('pooled', False), a.get('groups'), a.get('min', DRC.MIN_CANCELS), note)
    raise ValueError(f'drc: unknown part {part!r} (characters, winsplit, players, bands)')


SECTIONS = {'drc': lambda ctx, **a: section(ctx, **a)}
