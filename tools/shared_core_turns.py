"""Oki strings and after-block decisions (2026-12-13, shog): two passes over a capture's frames.

oki_strings: the attacker's whole string on the defender's wake-up, press by press.
  - Start: the defender comes out of GETUP (wake-up frame w); the string is the attacker's presses from the first one that
    starts within 40 frames before w to 30 frames after it (a meaty is pressed before the defender is up).
  - A press: the attacker enters an attack / special / super / throw state, or starts a new move while still in one (a chain
    or cancel; a move's own landing / recovery part isn't a new press).
  - The turn is over (shog, 2026-12-13, provisional until the oki sequence is defined further) when a blocked press is not
    plus on block (wiki Block Adv <= 0, measured advantage when the wiki has no value), or on the third light (lights chain,
    so up to three keep the turn), or when the press didn't end up blocked (it hit, threw, whiffed, was parried, or the
    defender hit first). The press that ends the turn is tracked too, and so is what the attacker did right after it (`follow`).
  - Each press is judged against the press before it: `gap` = (this press's first active frame) - (the frame a 4-frame
    button pressed on the defender's first free frame would be active). gap <= 0 beats or trades with a 4f button: a frame
    trap (shog's rule: follow-up startup <= 4 + block advantage). Pressed before the defender left blockstun = a blockstring.
    Startup is the wiki's (tools/frame_data/<char>.json `frames`); unknown startup leaves gap empty.
  - follow (what came after this press, for every press): 'blockstring', 'frame trap', 'gapped', 'throw', 'shimmy' (walked
    back), 'walk forward', 'jump', 'drive rush', 'block / nothing'; 'end' when the round moved on (hit, knockdown).
after_block: every time a player leaves blockstun (Structure note #4, frame-aware defense): the move just blocked, its
  block advantage (measured from the capture: frames between the attacker being free and the defender being free; the
  wiki's value alongside), and what the defender did in the next 30 frames and how it ended.
  - measured adv > 0 = the attacker was free first (plus). Only measured when the move simply recovered; when the attacker
    chained, cancelled or Drive Rushed before the defender was free, `attacker_continued` = 1 and adv_sign = 'plus'. Otherwise
    adv_sign comes from the measured value, else the wiki's.
  - action: 'press' (with the move and frames waited), 'throw tech', 'jump', 'parry', 'drive rush', 'held'.
  - result (next 45 frames): 'hit first' (the defender's hit landed), 'got hit' / 'got counter hit' / 'got punish counter',
    'blocked again', 'thrown', 'nothing'.
"""
import re

ACT = ('ATCK', 'SPECIAL', 'SUPER', 'THROW')
JUMP = {'JUMP', 'JUMP_NORM', 'SJUMP', 'SJUMP_NORM', 'WJUMP', 'WSJUMP', 'TJUMP', 'FALL', 'JDEF'}
MOVE = {'FOOTWORK', 'WALK', 'DASH', 'KDASH', 'DUCK_WALK', 'STAND', 'SIT', 'SITD', 'STAND_TURN', 'SIT_TURN'}
FREE = MOVE | JUMP | {'PARRY', 'DEF'}
LIGHT = re.compile(r'^[25]?L[PK]$')
BEFORE, AFTER, NEXT = 40, 30, 30


def startup(fd, label):
    """Wiki startup for a move label (normals by input; specials through the frame-data aliases), or None."""
    fr_ = (fd or {}).get('frames') or {}
    if not label: return None
    if label.startswith('Throw'): return 5
    v = fr_.get(label)
    if v is None:
        al = (fd or {}).get('aliases') or {}
        m = re.match(r'(.*?) \((L|M|H|OD)\)$', label)
        base, st = (m.group(1), m.group(2)) if m else (label, None)
        t = al.get(label) or al.get(base)
        if t and '?' in t:
            t = None if not st else (re.sub(r'\?([PK])', lambda x: x.group(1) * 2, t) if st == 'OD' else t.replace('?', st))
        v = fr_.get(t) if t else None
    return v[0] if isinstance(v, (list, tuple)) and v and isinstance(v[0], (int, float)) else None


def _presses(fr, side, k0, k1, names, mname, same_move):
    """Frames in [k0, k1) where `side` starts a press (new attack state, or a new move while attacking)."""
    out = []
    for k in range(max(1, k0), min(len(fr), k1)):
        a, b = fr[k][side], fr[k - 1][side]
        st, pst = a.get('act_st_name'), b.get('act_st_name')
        if fr[k]['round'] != fr[k - 1]['round'] or st not in ACT: continue
        if pst not in ACT: out.append(k); continue
        ai, bi = a.get('action_id'), b.get('action_id')
        if ai != bi and not same_move(mname(names, side, bi), mname(names, side, ai)): out.append(k)
        elif ai == bi and (a.get('action_frame') or 0) < (b.get('action_frame') or 0): out.append(k)   # the same button again
    return out


def _hits_by_frame(rows):
    by = {}
    for r in rows: by.setdefault(r['frame'], []).append(r)
    return by


def _outcome(fr, side, o, k, k_end, hits, side_name):
    """What happened to a press started at k, up to k_end: ('hit', row) / ('got hit', row) / ('thrown',) / ('blocked', s0) / ('parried',) / ('whiff',)."""
    for j in range(k, min(len(fr), k_end)):
        if fr[j]['round'] != fr[k]['round']: break
        for r in hits.get(fr[j]['i'], []):
            if r['attacker'] == side_name[side]: return ('hit', r)
            if r['attacker'] == side_name[o]: return ('got hit', r)
        if fr[j][o].get('act_st_name') == 'HOLD': return ('throw', None)
        b, pb = fr[j][o].get('blockstun') or 0, (fr[j - 1][o].get('blockstun') or 0) if j > 0 else 0
        if b > pb and fr[j][o].get('act_st_name') != 'DAMAGE': return ('blocked', j)   # a new block (blockstun started or refreshed)
        if fr[j][o].get('act_st_name') == 'PARRY' and (fr[j][o].get('blockstun') or 0) == 0 and j > k + 2: pass
    return ('whiff', None)


def _block_end(fr, o, s0):
    """First frame the defender is out of blockstun (not into DAMAGE) after blockstun started at s0, or None."""
    for j in range(s0 + 1, min(len(fr), s0 + 120)):
        if (fr[j][o].get('blockstun') or 0) == 0:
            return None if fr[j][o].get('act_st_name') == 'DAMAGE' else j
    return None


def _att_free(fr, side, s0, start_k, names, mname, same_move):
    """(frame, how) for the attacker after blockstun began at s0: how = 'free' (a free state, the move simply recovered),
    'press' (a new move: a chain, cancel or the next button) or 'rush' (a Drive Rush cancel); (None, None) if neither in 120 frames."""
    cur = fr[start_k][side].get('action_id')
    for j in range(s0, min(len(fr), s0 + 120)):
        y = fr[j][side]; st = y.get('act_st_name'); aid = y.get('action_id')
        n = mname(names, side, aid)
        if aid != cur and ('RUSH' in n or 'CTA_DASH' in n): return j, 'rush'
        if st in FREE: return j, 'free'
        if aid != cur:
            if st in ACT and same_move(mname(names, side, cur), n): cur = aid; continue
            return j, 'press'
    return None, None


def _sign(meas, wiki, continued):
    if continued: return 'plus'
    v = meas if meas is not None else wiki
    return None if v is None else ('plus' if v > 0 else 'minus' if v < 0 else 'even')


def _follow(fr, side, o, k_free, k_next, names, mname, label_of):
    """What the attacker did after the defender got free at k_free, when the next press (if any) starts at k_next."""
    if k_next is not None:
        lab = label_of(k_next)
        if lab.startswith('Throw'): return 'throw'
        return None   # decided by the gap
    x0 = fr[k_free][side].get('posX') or 0; ox = fr[k_free][o].get('posX') or 0
    for j in range(k_free, min(len(fr), k_free + NEXT)):
        y = fr[j][side]; st = y.get('act_st_name')
        if st in JUMP: return 'jump'
        n = mname(names, side, y.get('action_id'))
        if 'RUSH' in n or 'CTA_DASH' in n: return 'drive rush'
    x1 = fr[min(len(fr) - 1, k_free + NEXT - 1)][side].get('posX') or 0
    toward = (ox - x0) > 0
    moved = (x1 - x0) if toward else (x0 - x1)
    if moved < -0.15: return 'shimmy'
    if moved > 0.15: return 'walk forward'
    return 'block / nothing'


def oki_strings(fr, names, side_name, side_char, other, mname, pretty, rid, rows, fd_of, same_move, block_adv):
    hits = _hits_by_frame(rows)
    out = []; sid = 0
    for o in ('p1', 'p2'):
        side = other[o]; fd = fd_of(side_char[side])
        label_of = lambda k, s=side: pretty(mname(names, s, fr[k][s].get('action_id')), side_char[s])
        k = 1
        while k < len(fr):
            was, now = fr[k - 1][o].get('act_st_name'), fr[k][o].get('act_st_name')
            if not (was == 'GETUP' and now != 'GETUP'): k += 1; continue
            w = k; k += 1
            ps = [p for p in _presses(fr, side, w - BEFORE, w + 400, names, mname, same_move) if p >= w - BEFORE]
            if not ps or ps[0] > w + AFTER: continue
            # the attacker mustn't be in a combo / their own wake-up: the first press must start after the knockdown began
            sid += 1; idx = 0; lights = 0; prev_free = None; prev_start = None
            for n_, p in enumerate(ps):
                if prev_start is not None and p <= prev_start: continue
                lab = label_of(p); idx += 1
                su = startup(fd, lab); wiki = block_adv(side_char[side], lab)
                # judge against the press before
                gap, kind = None, None
                if idx > 1:
                    if prev_free is None: kind = 'blockstring'
                    elif p < prev_free: kind = 'blockstring'
                    elif su is not None:
                        gap = (p + su - 1) - (prev_free + 3); kind = 'frame trap' if gap <= 0 else 'gapped'
                    else: kind = 'unknown startup'
                    if lab.startswith('Throw'): kind = 'throw'
                nxt = ps[n_ + 1] if n_ + 1 < len(ps) else None
                res = _outcome(fr, side, o, p, (nxt if nxt else p + 90), hits, side_name)
                rec = dict(game_id=rid, round=fr[p]['round'] + 1, round_timer=fr[w]['round_timer'], attacker=side_name[side],
                           defender=side_name[o], string_no=sid, idx=idx, move=lab, startup=su, wiki_adv=wiki, measured_adv=None,
                           kind=kind or 'meaty', gap=gap, result=res[0], hit_kind=None, damage=0, ends_turn=1, end_reason=None, follow=None)
                if res[0] in ('hit', 'got hit'):
                    rec['hit_kind'] = res[1]['hit_kind']; rec['damage'] = res[1]['damage'] * (1 if res[0] == 'hit' else -1)
                    rec['end_reason'] = res[0]; rec['follow'] = 'end'; out.append(rec); break
                if res[0] != 'blocked':
                    rec['end_reason'] = res[0]; rec['follow'] = 'end' if res[0] == 'throw' else None
                    if res[0] == 'whiff':
                        rec['follow'] = _follow(fr, side, o, min(len(fr) - 1, p + 20), nxt if nxt and nxt - p < 60 else None, names, mname, label_of) or ('next press' if nxt else None)
                    out.append(rec); break
                s0 = res[1]; kf = _block_end(fr, o, s0)
                af, how = _att_free(fr, side, s0, p, names, mname, same_move)
                if kf is not None and af is not None and (how == 'free' or af >= kf): rec['measured_adv'] = kf - af
                plus = (wiki > 0) if wiki is not None else (rec['measured_adv'] is not None and rec['measured_adv'] > 0)
                if LIGHT.match(lab): lights += 1
                keeps = plus or (LIGHT.match(lab) and lights < 3)
                in_reach = nxt is not None and kf is not None and nxt < kf + NEXT
                rec['follow'] = (_follow(fr, side, o, kf, nxt if in_reach else None, names, mname, label_of) if kf is not None else None)
                if rec['follow'] is None and in_reach:
                    nl = label_of(nxt); ns = startup(fd, nl)
                    if nxt < kf: rec['follow'] = 'blockstring'
                    elif nl.startswith('Throw'): rec['follow'] = 'throw'
                    elif ns is not None: g = (nxt + ns - 1) - (kf + 3); rec['follow'] = 'frame trap' if g <= 0 else 'gapped'
                    else: rec['follow'] = 'next press'
                if not keeps or not in_reach or kf is None:
                    rec['end_reason'] = 'not plus' if not plus and not (LIGHT.match(lab) and lights < 3) else ('3 lights' if LIGHT.match(lab) and lights >= 3 else 'no follow-up')
                    out.append(rec); break
                rec['ends_turn'] = 0; out.append(rec)
                prev_free, prev_start = kf, p
    return out


def after_block(fr, names, side_name, side_char, other, mname, pretty, rid, rows, same_move, block_adv):
    hits = _hits_by_frame(rows)
    out = []
    for o in ('p1', 'p2'):   # o = the defender
        side = other[o]; s0 = None
        for k in range(1, len(fr)):
            if fr[k]['round'] != fr[k - 1]['round']: s0 = None; continue
            b0, b1 = fr[k - 1][o].get('blockstun') or 0, fr[k][o].get('blockstun') or 0
            if b1 > b0: s0 = k   # blockstun started or refreshed by the next blocked hit: time the last blocked move
            if not (b0 > 0 and b1 == 0) or s0 is None or fr[k][o].get('act_st_name') == 'DAMAGE': continue
            move = pretty(mname(names, side, fr[s0][side].get('action_id')), side_char[side])
            if fr[s0][side].get('act_st_name') not in ACT: s0 = None; continue   # projectiles, etc.: no attacker move to time
            af, how = _att_free(fr, side, s0, s0, names, mname, same_move)
            adv = (k - af) if af is not None and (how == 'free' or af >= k) else None   # a press on the first free frame times the recovery too
            cont = how in ('press', 'rush') and af < k
            wiki = block_adv(side_char[side], move)
            act, mv, wait = 'held', None, None
            for j in range(k, min(len(fr), k + 30)):
                y = fr[j][o]; st = y.get('act_st_name')
                if (y.get('blockstun') or 0) > 0 or st == 'DAMAGE' or st == 'HOLD': break
                n = mname(names, o, y.get('action_id'))
                if st in ACT:
                    mv = pretty(n, side_char[o]); wait = j - k
                    act = 'throw tech' if mv.startswith('Throw') else 'press'; break
                if st in JUMP: act, wait = 'jump', j - k; break
                if st == 'PARRY': act, wait = 'parry', j - k; break
                if 'RUSH' in n: act, wait = 'drive rush', j - k; break
            res = 'nothing'
            for j in range(k, min(len(fr), k + 45)):
                if fr[j]['round'] != fr[k]['round']: break
                hit = None
                for r in hits.get(fr[j]['i'], []):
                    if r['attacker'] == side_name[o]: res = 'hit first'; hit = r; break
                    if r['attacker'] == side_name[side]:
                        hk = r['hit_kind']; res = 'thrown' if hk == 'throw' else ('got ' + hk if hk in ('counter hit', 'punish counter') else 'got hit'); hit = r; break
                if hit: break
                if fr[j][o].get('act_st_name') == 'HOLD': res = 'thrown'; break
                if j > k and (fr[j][o].get('blockstun') or 0) > 0 and (fr[j - 1][o].get('blockstun') or 0) == 0: res = 'blocked again'; break
            out.append(dict(game_id=rid, round=fr[k]['round'] + 1, round_timer=fr[k]['round_timer'], defender=side_name[o], attacker=side_name[side],
                            move=move, wiki_adv=wiki, measured_adv=adv, attacker_continued=int(cont), adv_sign=_sign(adv, wiki, cont), action=act, action_move=mv, frames_until=wait, result=res))
            s0 = None
    return out


def metrics(oki, ab, name):
    """Per-player totals for set_stats / game_stats."""
    m = {}
    mine = [r for r in oki if r['attacker'] == name]
    strings = {(r['game_id'], r['string_no']) for r in mine}
    m['oki_strings'] = len(strings)
    m['oki_string_presses'] = len(mine)
    fol = [r for r in mine if r['idx'] > 1]
    m['oki_followups'] = len(fol)
    m['oki_frame_traps'] = sum(r['kind'] in ('frame trap', 'blockstring') for r in fol)
    m['oki_gapped'] = sum(r['kind'] == 'gapped' for r in fol)
    m['oki_followup_throws'] = sum(r['kind'] == 'throw' for r in fol)
    m['oki_frame_trap_hits'] = sum(r['kind'] in ('frame trap', 'blockstring') and r['result'] == 'hit' for r in fol)
    m['oki_string_damage'] = sum(r['damage'] or 0 for r in mine)
    mine_ab = [r for r in ab if r['defender'] == name]
    plus = [r for r in mine_ab if r['adv_sign'] == 'plus']
    minus = [r for r in mine_ab if r['adv_sign'] == 'minus']
    m['blocks_vs_plus'] = len(plus)
    m['presses_into_plus'] = sum(r['action'] == 'press' for r in plus)
    m['presses_into_plus_hit'] = sum(r['action'] == 'press' and r['result'].startswith('got') for r in plus)
    m['blocks_vs_minus'] = len(minus)
    m['presses_after_minus'] = sum(r['action'] == 'press' for r in minus)
    m['presses_after_minus_won'] = sum(r['action'] == 'press' and r['result'] == 'hit first' for r in minus)
    return m


KEYS = ('oki_strings', 'oki_string_presses', 'oki_followups', 'oki_frame_traps', 'oki_gapped', 'oki_followup_throws', 'oki_frame_trap_hits',
        'oki_string_damage', 'blocks_vs_plus', 'presses_into_plus', 'presses_into_plus_hit', 'blocks_vs_minus', 'presses_after_minus', 'presses_after_minus_won')
