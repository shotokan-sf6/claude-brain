"""Report data section `drc` (2026-12-16): the 2MK~Drive Rush break-even study (shotokan/drc.py) as report tables, so the
2MK Drive Rush efficiency report is a spec that `report rebuild` refreshes (it was hand-patched by work\\drc-2026-12-04\\build_report.py).

  ["section", "drc", {"part": P, "exclude_player": NAME|CFN|[...], "min_cancels": 20, "note": true, ...}]
  part  characters  per character: cancels, combo rate, combo / pressure / plain-block values, gain on hit / block, bar
                    value (* = the pooled fallback), break-even (damage / margin), verdict; "(hint)" under 60 cancels
        winsplit    player-sets (decided, not excluded) with min_set+ cancels (default 3) by their combo rate against
                    their character's break-evens: player-sets and set win rate per bucket
        players     per player and character: sets, cancels, combo / pressure / whiff, combo rate, the character's
                    break-even and the verdict; args char (one character), players (names / CFN IDs to list, any count),
                    min (cancels, default 20), limit (default 25)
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


def _model(ctx, exclude_player=None, min_cancels=DRC.MIN_CANCELS):
    ex = _ids(ctx, exclude_player)
    cache = ctx.setdefault('drc_cache', {})
    if 'data' not in cache: cache['data'] = DRC.load(ctx['con'])
    key = (ex, min_cancels)
    if key not in cache: cache[key] = DRC.model(ctx['con'], ex, min_cancels, _data=cache['data'])
    return cache[key]


def _without(ctx, res):
    if not res['exclude']: return ''
    names = dict(ctx['con'].execute('SELECT player_id, name FROM players'))
    return ', without ' + ', '.join(names.get(p, str(p)) for p in res['exclude'])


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
                            "break-evens in the table above. Part of this is the result itself: players who win land more buttons."])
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
                            "whiff. Break-even is the character's, from the table above."])
    return out


def section(ctx, part='characters', exclude_player=None, min_cancels=DRC.MIN_CANCELS, note=True, **a):
    res = _model(ctx, exclude_player, min_cancels)
    if part == 'characters': return characters(ctx, res, note)
    if part == 'winsplit': return winsplit(ctx, res, a.get('min_set', DRC.SET_MIN), note)
    if part == 'players': return players(ctx, res, a.get('char'), a.get('players'), a.get('min', DRC.MIN_CANCELS), a.get('limit', 25), note)
    raise ValueError(f'drc: unknown part {part!r} (characters, winsplit, players)')


SECTIONS = {'drc': lambda ctx, **a: section(ctx, **a)}
