"""Rekka chains (T-110, shog 2026-12-17, K1-K10; the defender's real choice, outcomes and Yasmine: T-125 K1-K3).

A rekka is a special with follow-up presses (stages). One `rekka_chains` row per attempt: who, when, the first stage's
label (the analyzer's, with its strength), strength, enhanced, branch, the last stage reached, and per stage what it did,
what the defender chose after it and what came of it. Facts, from the capture, written by the ingest step 'rekka' (inside
its savepoint, T-85); nothing else writes the table.

  REKKAS      the per-character definition, the one place a rekka is described (T-125: per character, no character's
              shape forced on another):
                kind      'rekka' (Jamie, the only true rekka) or 'rekka-like' (Yasmine: works like a rekka, but its
                          counterplay changes the rules; shog, 2026-12-17). Stored per row; the counters and metrics of the
                          two kinds are separate families (KINDS) and never pool.
                stages    the game's action ids of each stage -> (stage 1-3, branch or None, strength). Ids, because the
                          move list's names don't always carry the strength (Jamie's 900 / 904 / 908 / 912 are all SPA2_P).
                branched  True when the rekka has more than one follow-up (Jamie punch / kick): branch is punch / kick, or
                          'none' when the chain stopped at stage 1. False: branch is NULL (Yasmine has one follow-up line).
                enhanced  'name': the first stage's name is the game's enhanced version (shared_core_analyze.ENHANCED_EX,
                          Jamie SPA2_EX_*; the drink level is T-111); a set of ids: those first-stage ids are the enhanced
                          version (Yasmine: the SA2 Nakatagong Lakas ids, the wiki's "Bayani Mode", likely).
              Jamie  Freeflow Strikes 236P > ~6P > ~6P (punch) or ~6K > ~6K (kick); L / M / H / OD and enhanced (T-110: -6
                     L/M/H, -3 OD, -15 kick 2 measured).
              Yasmine  Daloy ng Tubig 236P > Alon ~6P > Alon 2 ~6P (T-125 K3; both follow-ups are a new forward + punch
                     press in the captures). Three id sets per strength: two plain ones (0928.. and 0946..; what tells them
                     apart is unclear: both come in the same games, not by side, facing, burnout or SA2) and the SA2 one
                     (0964.., enhanced). The OD chain has two stages: OD Alon goes into a hit animation (SPA_236P_HIT_02_OD,
                     stage 2) and no Alon 2. Stage 2 is sometimes skipped (Daloy ng Tubig straight into an Alon 2 id).
  chain       starts on a stage-1 id; each later id of a higher stage is the next stage (a second id of the same stage,
              e.g. Jamie 918 / 919, is the same stage); a stage-1 id inside a chain starts a new chain.
  strength    from the first stage's id (L / M / H / OD).
  s<n>_result hit (a hit row by the attacker in the stage's window), blocked (the defender's blockstun rose), parried (no
              hit or block, the defender in PARRY while the attacker froze in hitstop), interrupted (the attacker was hit
              or grabbed before the stage made contact), whiffed (none of these).
  s<n>_adv    measured advantage of the chain's last stage when it was blocked or hit and the attacker simply recovered:
              the defender's first free frame minus the attacker's (shared_core_turns' after_block rule; on hit only when
              the defender was not knocked down and no further hit followed). NULL on earlier stages (cancelled into the
              next one) and when the attacker was hit first.
  After a blocked stage (F = the defender's first free frame: no blockstun, no hitstop, not in DAMAGE / HOLD; the search
  ends at the next stage's contact):
  s<n>_def    the defender's real choice, never replaced by what came of it (T-125): 'pressed' (a button, special, super,
              throw or throw tech; shared_core_turns._defender_action, 30 frames), 'jumped', 'parried', 'backdashed',
              'drive rush'; a hold split by the walk in the 30 frames from F (ended by blockstun or DAMAGE / HOLD): any
              forward walk = 'walked forward', else any back walk = 'walked back' (holding back to block the next stage
              included), else 'waited'; 'no gap' when the next stage, or another move the attacker cancelled into, made
              contact before F (no choice to make). Before T-125 a choice whose next stage hit was stored as 'hit by next
              stage' (19 of the 21 Jamie stage-1 rows were presses, 2 forward walks).
  s<n>_def_move the move pressed. s<n>_def_wait: frames from F to the action (NULL for holds and no gap).
  s<n>_def_won 1 when the press hit the attacker first within WON_WINDOW = 30 frames of F, else 0 (NULL when not
              pressed). 90 frames before T-125 (a third of those wins were later neutral, not the press).
  s<n>_out    what came of it. The attacker continued: 'next stage hit' / 'next stage blocked' / 'beat next stage' (the
              next stage interrupted by a defender hit) / 'next stage interrupted' (no defender hit, e.g. grabbed) /
              'next stage parried' / 'next stage whiffed'. The attacker stopped: the first event within 30 frames of F (of
              the stage's contact when no gap): 'defender hit first', 'attacker hit first', 'attacker blocked' (the
              attacker's blockstun rose), or 'nothing'.
  s<n>_out_dmg HP lost by the side that was hit (the hit's frame until that side is free and standing for 10 frames, at
              most 300 frames; all their HP when the round ends first); NULL when nobody was hit.
  s<n>_next_lead the attacker continued: frames the next stage started before F (positive = committed before the defender
              could act; NULL when no gap).
  last_blocked the last stage that was blocked (NULL when none).

Counters (game_stats / set_stats, registry group Offense / Defense; only in games with a rekka character), one family per
kind: rk_* / rkd_* for a rekka (Jamie), rkl_* / rkld_* for a rekka-like special (Yasmine), the same shape:
  attacker  rk_n (chains), rk_stop1 / rk_stop2 / rk_stop3 (chains whose last stage was 1 / 2 / 3)
  defender  per blocked stage n with a gap (rkd_s<n>_n, the base): _cont / _stop (the attacker continued / stopped),
            _press (every press), _press_cont / _press_stop (into a continuing stage / the attacker stopped), _press_won
            (the press hit first, 30 frames), _wait (held: waited or walked), _walkf / _walkb, _stop_wait (held while the
            attacker stopped), _hit (the next stage hit them, whatever they chose); _cont, _press_cont and _hit for n < 3

  facts_from_capture(path, loaded)   one game's chains (side names), no database
  store(con, set_key, facts=)        the ingest step 'rekka'
  backfill(db, only, workers)        every set with a rekka character, from the captures (cli.py rekka backfill)
  show(con, set_key, player)         one set's chains, for a review
  table(con, char, player, kind)     per kind (never pooled): stop shares, and per blocked stage the attacker continued /
                                     stopped x the defender's choice with outcomes (counts, average damage), pooled

  py tools\\cli.py rekka backfill [--set KEY] [--workers N] | show SET_KEY [--player NAME|CFN] | table [--char C] [--player CFN|NAME] [--kind K]
"""
import collections as C
import os, sys

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

OTHER = {'p1': 'p2', 'p2': 'p1'}


def _jamie():
    st = {}
    for sid, strength in zip((900, 904, 908, 912), 'L M H OD'.split()):   # hit 1, then punch 2 / 3 at +1 / +2
        st[sid] = (1, None, strength); st[sid + 1] = (2, 'punch', strength); st[sid + 2] = (3, 'punch', strength)
    for k2, strength in zip((917, 921, 925, 929), 'L M H OD'.split()):   # kick 2, then kick 3 (two ids each)
        st[k2] = (2, 'kick', strength); st[k2 + 1] = (3, 'kick', strength); st[k2 + 2] = (3, 'kick', strength)
    # the enhanced rekka (SPA2_EX_*): hit 1 at L / M / H / OD position; 938 / 939 punch 2 / 3 after L / M / H, 942 / 943 after OD
    st.update({934: (1, None, 'L'), 935: (1, None, 'M'), 936: (1, None, 'H'), 941: (1, None, 'OD'),
               938: (2, 'punch', None), 939: (3, 'punch', None), 942: (2, 'punch', 'OD'), 943: (3, 'punch', 'OD')})
    return st


# Yasmine's Daloy ng Tubig (T-125 K3). The move list (the same in all 260 Yasmine sides checked, 2026-12-17):
# ATK_SPA_236P_01_<s> stage 1, ATK_SPA_236P_02 stage 2 (Alon), ATK_SPA_236P_03_<s> stage 3 (Alon 2); the OD id is named
# like L (the drain makes it OD, T-112) and its Alon goes into SPA_236P_HIT_02_OD / _DMG_02_OD (still stage 2, no Alon 2).
# These are the ids from before patch 20261217; ids_on gives a later patch's (T-221).
# Ids per set: {strength: (stage-1 id, stage-2 id, [stage-3 ids])}; OD: (stage-1, stage-2, [stage-2 hit animation ids]).
_YAS_SETS = (
    ({'L': (928, 929, [930]), 'M': (932, 933, [934]), 'H': (936, 937, [938])}, (940, 941, [942, 943]), False),
    ({'L': (946, 947, [948, 949, 950]), 'M': (951, 952, [953]), 'H': (954, 955, [956, 957])}, (959, 960, [961, 962]), False),
    ({'L': (964, 965, [966]), 'M': (967, 968, [969]), 'H': (970, 971, [972])}, (974, 975, [976, 977]), True),   # in SA2
)


def _yasmine():
    st, enhanced = {}, set()
    for lmh, od, sa2 in _YAS_SETS:
        for strength, (s1, s2, s3s) in lmh.items():
            st[s1] = (1, None, strength); st[s2] = (2, None, strength)
            for x in s3s: st[x] = (3, None, strength)
            if sa2: enhanced.add(s1)
        s1, s2, hits = od
        st[s1] = (1, None, 'OD'); st[s2] = (2, None, 'OD')
        for x in hits: st[x] = (2, None, 'OD')
        if sa2: enhanced.add(s1)
    return st, frozenset(enhanced)


_YAS_STAGES, _YAS_ENHANCED = _yasmine()

# character -> {'kind': 'rekka' | 'rekka-like', 'move': the first stage's name, 'stages': {game action id: (stage, branch,
#               strength)}, 'branched': bool, 'enhanced': 'name' | a set of first-stage ids}
REKKAS = {
    'Jamie': {'kind': 'rekka', 'move': 'Freeflow Strikes', 'stages': _jamie(), 'branched': True, 'enhanced': 'name'},   # 236P, ~6P, ~6P~6P, ~6K, ~6K~6K (T-110)
    'Yasmine': {'kind': 'rekka-like', 'move': 'Daloy ng Tubig', 'stages': _YAS_STAGES, 'branched': False, 'enhanced': _YAS_ENHANCED},   # 236P, ~6P Alon, ~6P Alon 2 (T-125)
}
# the counter families per kind (shog, 2026-12-17, T-125): only Jamie's is a true rekka; Yasmine's works like one but its
# counterplay differs, so her chains get their own counters and metrics and never pool with Jamie's
KINDS = {'rekka': ('rk', 'rkd'), 'rekka-like': ('rkl', 'rkld')}
STAGES = 3
HIT_ST = {'DAMAGE', 'HOLD'}
DOWN_ST = {'DOWN', 'NOKI', 'GETUP', 'UKEMI', 'SLEEP'}
WON_WINDOW = 30   # frames after F in which the press must land first (s<n>_def_won); 90 before T-125
OUT_WINDOW = 30   # frames after F (or the contact, no gap) for a stopped chain's outcome (s<n>_out)
WALK_WINDOW = 30  # frames after F read for a walk when the defender held
FREE_RUN = 10     # frames free and standing that end a hit's damage count (s<n>_out_dmg)
DEF_NAME = {'press': 'pressed', 'throw tech': 'pressed', 'held': 'waited', 'jump': 'jumped', 'parry': 'parried',
            'backdash': 'backdashed', 'drive rush': 'drive rush'}
HELD = ('waited', 'walked forward', 'walked back')
CHOICES = ('pressed',) + HELD + ('jumped', 'parried', 'backdashed', 'drive rush', 'no gap')
NEXT_OUT = {'hit': 'next stage hit', 'blocked': 'next stage blocked', 'parried': 'next stage parried', 'whiffed': 'next stage whiffed'}

STAGE_COLS = ('result', 'adv', 'def', 'def_move', 'def_wait', 'def_won', 'out', 'out_dmg', 'next_lead')
COLS = ('set_key', 'replay_id', 'round', 'round_timer', 'frame', 'player_id', 'opp_id', 'char', 'opp_char', 'kind', 'move', 'strength',
        'enhanced', 'branch', 'last_stage', 'last_blocked', 'distance') + \
       tuple(f's{n}_{c}' for n in range(1, STAGES + 1) for c in STAGE_COLS)
_DEF_ALL = ('n', 'stop', 'press', 'press_stop', 'press_won', 'wait', 'walkf', 'walkb', 'stop_wait')
_DEF_CONT = ('cont', 'press_cont', 'hit')   # only where a next stage can follow (n < STAGES)


def kind_keys(kind):
    """The counters of one kind: the attacker's (<a>_n, <a>_stop1..3) and the defender's (<d>_s<n>_*)."""
    a, d = KINDS[kind]
    return (f'{a}_n',) + tuple(f'{a}_stop{n}' for n in range(1, STAGES + 1)) + \
           tuple(f'{d}_s{n}_{c}' for n in range(1, STAGES + 1) for c in _DEF_ALL + (_DEF_CONT if n < STAGES else ()))


KEYS_OF = {k: kind_keys(k) for k in KINDS}
KEYS = tuple(x for k in KINDS for x in KEYS_OF[k])
KEYS_ATT = KEYS_OF['rekka'][:1 + STAGES]                       # rk_n, rk_stop1..3 (Jamie)
KEYS_DEF = KEYS_OF['rekka'][1 + STAGES:]


def kind_of(char):
    return (REKKAS.get(char) or {}).get('kind')


def is_rekka_char(char):
    return char in REKKAS


def _gid(a):
    """The game's action id: label_capture remaps strength-labelled ids to 7x00000 + id and OD later phases to 900000 + id."""
    return None if a is None else (a % 100000 if a >= 900000 else a)


def ids_on(char, patch=None):
    """{the game's id on `patch`: the id REKKAS has} of a rekka's stages (T-221). REKKAS holds the ids from before patch 20261217,
    which put new ids into Yasmine's list; movelabels.MOVED says where each went (the one table of moved ids). The patch also
    split some stage 1s in two: a new id between a stage 1 and its stage 2, or an ADDED one right before a stage 1 (945 > 946), is
    another part of that stage 1."""
    from . import movelabels as MV
    stages = REKKAS[char]['stages']
    out = {MV.move_id(char, i, '0', patch): i for i in stages}
    out.pop(None, None)
    if all(n == i for n, i in out.items()): return out
    for n, i in list(out.items()):
        if stages[i][0] != 1: continue
        if n + 1 not in out and n + 2 in out: out[n + 1] = i
        if n - 1 not in out and n - 1 in MV.ADDED.get(char, {}): out[n - 1] = i
    return out


def walk_split(fr, o, F, names, mname):
    """A hold split by the defender's walk in the WALK_WINDOW frames from F (ended by blockstun or DAMAGE / HOLD): any
    BAS_FORWARD* frame = 'walked forward', else any BAS_BACKWARD* = 'walked back', else 'waited'."""
    fwd = back = False
    for t in range(F, min(len(fr), F + WALK_WINDOW)):
        y = fr[t][o]
        if (y.get('blockstun') or 0) > 0 or y.get('act_st_name') in HIT_ST: break
        n = mname(names, o, y.get('action_id')) or ''
        if n.startswith('BAS_FORWARD'): fwd = True
        elif n.startswith('BAS_BACKWARD'): back = True
    return 'walked forward' if fwd else 'walked back' if back else 'waited'


def facts_from_capture(path, loaded=None):
    """One game's capture -> [chain dict] (sides 'p1' / 'p2'). loaded: (d, char, names) when already labelled."""
    import shared_core_analyze as A
    import shared_core_turns as T
    if loaded:
        d, char, mn = loaded
    else:
        d = A.load_capture(path)
        char, mn = A.label_capture(d)
    fr = d['frames']; N = len(fr)
    if not fr or not any(is_rekka_char(char.get(s)) for s in ('p1', 'p2')): return []
    fidx = {f['i']: k for k, f in enumerate(fr) if 'i' in f}
    hits_at = C.defaultdict(list)
    for h in d.get('hits') or []:
        k = fidx.get(h.get('frame'))
        if k is not None: hits_at[k].append(h)
    st_ = lambda k, s: fr[k][s].get('act_st_name')
    raw = lambda k, s: (mn.get(s) or {}).get('%04d' % fr[k][s]['action_id'], '') if fr[k][s].get('action_id') is not None else ''
    out = []
    from . import actionids
    patch = actionids.patch_of_replay((d.get('info') or {}).get('replay_id'))
    for s in ('p1', 'p2'):
        R = REKKAS.get(char.get(s))
        if not R: continue
        o, ids = OTHER[s], R['stages']
        own = ids_on(char[s], patch)
        gid = lambda k: own.get(_gid(fr[k][s].get('action_id')))   # the stage's id in REKKAS, None outside the rekka

        def first_hit(k0, k1, by):
            """Frame index of the first hit by side `by` in [k0, k1), else None."""
            for t in range(max(0, k0), min(N, k1)):
                if fr[t]['round'] != rnd: return None
                if any(h.get('attacker') == by for h in hits_at.get(t, ())): return t
            return None

        def damage(t, victim):
            """HP the victim lost from the hit at t until free and standing for FREE_RUN frames (300 at most); when the round
            ends first, all the HP they had (the hit or its combo killed)."""
            hp0 = fr[t - 1][victim].get('hp') if t > 0 else fr[t][victim].get('hp')
            hp1, run = hp0, 0
            for u in range(t, min(N, t + 300)):
                if fr[u]['round'] != rnd: hp1 = 0; break
                hp1 = fr[u][victim].get('hp')
                x = st_(u, victim)
                run = run + 1 if (x in T.FREE and x not in DOWN_ST and not (fr[u][victim].get('hitstun') or 0)) else 0
                if run >= FREE_RUN: break
            return max(0, (hp0 or 0) - (hp1 or 0))

        def stopped_outcome(base):
            """(out, dmg): the first event within OUT_WINDOW frames of base after a stage the attacker stopped at."""
            for t in range(base, min(N, base + OUT_WINDOW)):
                if fr[t]['round'] != rnd: break
                hs = hits_at.get(t, ())
                if any(h.get('attacker') == o for h in hs): return 'defender hit first', damage(t, s)
                if any(h.get('attacker') == s for h in hs): return 'attacker hit first', damage(t, o)
                if t > 0 and (fr[t][s].get('blockstun') or 0) > (fr[t - 1][s].get('blockstun') or 0): return 'attacker blocked', None
            return 'nothing', None

        k = 1
        while k < N:
            a = gid(k)
            if not (a in ids and ids[a][0] == 1 and gid(k - 1) != a):
                k += 1; continue
            # walk the chain's stages
            stages, j, rnd = [], k, fr[k]['round']
            while j < N and fr[j]['round'] == rnd:
                aa = gid(j)
                if aa not in ids: break
                stg = ids[aa][0]
                if not stages:
                    stages.append(dict(aid=aa, stage=stg, branch=ids[aa][1], start=j))
                elif aa != stages[-1]['aid']:
                    if stg == 1: break                               # a new chain
                    if stg > stages[-1]['stage']:
                        stages.append(dict(aid=aa, stage=stg, branch=ids[aa][1], start=j))
                    elif stg < stages[-1]['stage']: break
                    else: stages[-1]['aid'] = aa                     # same stage, another id (Jamie 918 -> 919)
                j += 1
            end = j
            for si, sg in enumerate(stages):
                stop = stages[si + 1]['start'] if si + 1 < len(stages) else end
                sg.update(stop=stop, result=None, contact=None, adv=None, dfree=None, def_=None, def_move=None, def_wait=None,
                          def_won=None, out=None, out_dmg=None, next_lead=None)
                last = si + 1 == len(stages)
                for t in range(sg['start'], stop):
                    if any(h.get('attacker') == s for h in hits_at.get(t, ())):
                        sg.update(result='hit', contact=t); break
                    if t > 0 and (fr[t][o].get('blockstun') or 0) > (fr[t - 1][o].get('blockstun') or 0):
                        sg.update(result='blocked', contact=t); break
                    if st_(t, s) in HIT_ST or any(h.get('attacker') == o for h in hits_at.get(t, ())):
                        sg.update(result='interrupted'); break
                if sg['result'] is None:
                    if last and end < N and fr[end]['round'] == rnd and (st_(end, s) in HIT_ST or any(h.get('attacker') == o for h in hits_at.get(end, ()))):
                        sg['result'] = 'interrupted'
                    elif any(st_(t, o) == 'PARRY' and (fr[t][s].get('hitstop') or 0) > 0 for t in range(sg['start'], stop)):
                        sg['result'] = 'parried'
                    else:
                        sg['result'] = 'whiffed'
            # after each blocked stage: the defender's first free frame, their choice, what came of it, and the last stage's advantage
            for si, sg in enumerate(stages):
                nxt = stages[si + 1] if si + 1 < len(stages) else None
                last = nxt is None
                if sg['result'] == 'blocked':
                    F = None
                    for t in range(sg['contact'] + 1, min(N, sg['contact'] + 120)):
                        if fr[t]['round'] != rnd: break
                        if nxt and nxt['contact'] is not None and t >= nxt['contact']: break
                        if (fr[t][o].get('blockstun') or 0) == 0 and (fr[t][o].get('hitstop') or 0) == 0 and st_(t, o) not in HIT_ST:
                            F = t; break
                    sg['dfree'] = F
                    if F is None:   # still in blockstun when the next stage (or another move: Jamie 914 > SA2) made contact
                        sg['def_'] = 'no gap'
                    else:
                        act, mv, wait, _, _ = T._defender_action(fr, o, F, mn, char, A.mname, A.pretty)
                        sg['def_'] = DEF_NAME.get(act, act)
                        if sg['def_'] == 'waited':
                            sg['def_'] = walk_split(fr, o, F, mn, A.mname)
                        else:
                            sg['def_wait'] = wait
                        if sg['def_'] == 'pressed':
                            sg['def_move'] = mv
                            th, ts = first_hit(F, F + WON_WINDOW, o), first_hit(F, F + WON_WINDOW, s)
                            sg['def_won'] = int(th is not None and (ts is None or th < ts))
                    # what came of it (T-125): the choice is kept, the outcome is its own field
                    if nxt:
                        if F is not None: sg['next_lead'] = F - nxt['start']
                        x = nxt['result']
                        if x == 'hit':
                            sg['out'], sg['out_dmg'] = 'next stage hit', damage(nxt['contact'], o)
                        elif x == 'interrupted':
                            th = first_hit(nxt['start'], nxt['stop'] + 1, o)
                            sg['out'], sg['out_dmg'] = ('beat next stage', damage(th, s)) if th is not None else ('next stage interrupted', None)
                        else:
                            sg['out'] = NEXT_OUT.get(x, x)
                    else:
                        sg['out'], sg['out_dmg'] = stopped_outcome(F if F is not None else sg['contact'] + 1)
                if last and sg['result'] in ('blocked', 'hit') and sg['contact'] is not None:
                    af = None   # the attacker's first free frame (the move simply recovered)
                    for t in range(sg['contact'], min(N, sg['contact'] + 150)):
                        if fr[t]['round'] != rnd: break
                        x = st_(t, s)
                        if x in HIT_ST: break
                        if x in T.FREE: af = t; break
                        if gid(t) not in ids and x in T.ACT: break   # cancelled into another move
                    kf = None
                    if sg['result'] == 'blocked':
                        kf = sg['dfree']
                    else:   # on hit: the defender out of hitstun, on their feet, with no further hit by the attacker
                        for t in range(sg['contact'] + 1, min(N, sg['contact'] + 150)):
                            if fr[t]['round'] != rnd or st_(t, o) in DOWN_ST: break
                            if t > sg['contact'] + 1 and any(h.get('attacker') == s for h in hits_at.get(t, ())): break
                            if (fr[t][o].get('hitstun') or 0) == 0 and (fr[t][o].get('hitstop') or 0) == 0 and st_(t, o) in T.FREE:
                                kf = t; break
                    if af is not None and kf is not None:
                        sg['adv'] = kf - af
            k0 = stages[0]['start']
            first_raw = raw(k0, s)
            blocked = [sg['stage'] for sg in stages if sg['result'] == 'blocked']
            enh = R.get('enhanced', 'name')
            ch = dict(side=s, round=fr[k0]['round'] + 1, round_timer=fr[k0].get('round_timer'), frame=fr[k0].get('i'), kind=R['kind'],
                      move=A.pretty(first_raw, char[s]) if first_raw else R['move'],
                      strength=ids[stages[0]['aid']][2] if stages else None,
                      enhanced=int(A.enhanced_name(first_raw, char[s])) if enh == 'name' else int(stages[0]['aid'] in enh),
                      branch=next((sg['branch'] for sg in stages if sg['branch']), 'none') if R.get('branched', True) else None,
                      last_stage=stages[-1]['stage'], last_blocked=max(blocked) if blocked else None,
                      distance=round(abs((fr[k0][s].get('posX') or 0) - (fr[k0][o].get('posX') or 0)), 3))
            for sg in stages:
                n = sg['stage']
                ch.update({f's{n}_result': sg['result'], f's{n}_adv': sg['adv'], f's{n}_def': sg['def_'],
                           f's{n}_def_move': sg['def_move'], f's{n}_def_wait': sg['def_wait'], f's{n}_def_won': sg['def_won'],
                           f's{n}_out': sg['out'], f's{n}_out_dmg': sg['out_dmg'], f's{n}_next_lead': sg['next_lead']})
            out.append(ch)
            k = max(end, k + 1)
    return out


# ---------------------------------------------------------------- database side (one set)

def _set_games(con, set_key):
    return con.execute('SELECT replay_id, capture_file, game_no, p1_player_id, p2_player_id, p1_char, p2_char FROM games WHERE set_key = ? ORDER BY game_no',
                       (set_key,)).fetchall()


def _capture_path(rid, cap, extra=()):
    import paths
    return cap if cap and os.path.exists(cap) else paths.find_capture(cap or rid, extra) or paths.find_capture(rid, extra)


def counters(rows):
    """{(replay_id, player_id): {counter: value}}: attacker counters for the rekka player, defender counters for the opponent,
    in the row's kind's family (rk_* / rkd_* for a rekka, rkl_* / rkld_* for a rekka-like special; T-125: never pooled).
    T-125: every press counts (also into a continuing stage), split by whether the attacker continued or stopped."""
    out = {}
    for r in rows:
        kind = r.get('kind') or kind_of(r.get('char')) or 'rekka'
        ak, dk = KINDS[kind]
        a = out.setdefault((r['replay_id'], r['player_id']), {}); dfn = out.setdefault((r['replay_id'], r['opp_id']), {})
        for m in (a, dfn):
            for k in KEYS_OF[kind]: m.setdefault(k, 0)
        a[f'{ak}_n'] += 1
        a[f"{ak}_stop{r['last_stage']}"] += 1
        for n in range(1, STAGES + 1):
            if r.get(f's{n}_result') != 'blocked': continue
            d = r.get(f's{n}_def')
            if d in (None, 'no gap'): continue
            cont = (r.get('last_stage') or 0) > n
            p = f'{dk}_s{n}_'
            dfn[p + 'n'] += 1
            if not cont: dfn[p + 'stop'] += 1
            elif n < STAGES: dfn[p + 'cont'] += 1
            if d == 'pressed':
                dfn[p + 'press'] += 1
                if not cont: dfn[p + 'press_stop'] += 1
                elif n < STAGES: dfn[p + 'press_cont'] += 1
                if r.get(f's{n}_def_won'): dfn[p + 'press_won'] += 1
            elif d in HELD:
                dfn[p + 'wait'] += 1
                if d == 'walked forward': dfn[p + 'walkf'] += 1
                elif d == 'walked back': dfn[p + 'walkb'] += 1
                if not cont: dfn[p + 'stop_wait'] += 1
            if n < STAGES and r.get(f's{n}_out') == 'next stage hit': dfn[p + 'hit'] += 1
    return out


def build_rows(set_key, rid, pid, chs, facts):
    rows = []
    for b in facts:
        s, o = b['side'], OTHER[b['side']]
        r = {c: b.get(c) for c in COLS}
        r.update(set_key=set_key, replay_id=rid, player_id=pid[s], opp_id=pid[o], char=chs[s], opp_char=chs[o])
        rows.append(r)
    return rows


def _write(con, set_key, rows, charof):
    """rekka_chains rows + counters. charof: {(replay_id, player_id): char} for the games with a rekka character only."""
    con.execute('DELETE FROM rekka_chains WHERE set_key = ?', (set_key,))
    con.executemany(f"INSERT INTO rekka_chains ({','.join(COLS)}) VALUES ({','.join('?' * len(COLS))})",
                    [tuple(r.get(c) for c in COLS) for r in rows])
    q = ','.join('?' * len(KEYS))
    con.execute(f'DELETE FROM game_stats WHERE set_key = ? AND metric IN ({q}) AND replay_id IN (SELECT replay_id FROM games WHERE set_key = ?)', (set_key, *KEYS, set_key))   # T-245: no table scan
    con.execute(f'DELETE FROM set_stats WHERE set_key = ? AND metric IN ({q})', (set_key, *KEYS))
    if not charof: return
    per_game = counters(rows)
    kinds = C.defaultdict(set)   # replay_id -> the kinds of its rekka characters: those families are written, zeros included
    for (rid, _), c in charof.items():
        if kind_of(c): kinds[rid].add(kind_of(c))
    tot = C.defaultdict(lambda: C.defaultdict(float)); fams = C.defaultdict(set)
    for (rid, p), c in charof.items():
        keys = [k for kd in sorted(kinds[rid]) for k in KEYS_OF[kd]]
        m = per_game.get((rid, p), {})
        con.executemany('INSERT OR REPLACE INTO game_stats VALUES (?,?,?,?,?,?)', [(set_key, rid, p, c, k, m.get(k, 0)) for k in keys])
        for k in keys: tot[p][k] += m.get(k, 0)
        fams[p] |= kinds[rid]
    for p, ks in fams.items():
        con.executemany('INSERT INTO set_stats VALUES (?,?,?,?)', [(set_key, p, k, tot[p].get(k, 0)) for kd in sorted(ks) for k in KEYS_OF[kd]])


def store(con, set_key, extra_dirs=(), facts=None):
    """The ingest step: the set's games with a rekka character -> rekka_chains + counters. Returns the rows. Games without
    one are not read (and a set without one only has stale rows removed)."""
    rows, charof = [], {}
    for rid, cap, gno, p1, p2, c1, c2 in _set_games(con, set_key):
        if not (is_rekka_char(c1) or is_rekka_char(c2)): continue
        charof[(rid, p1)] = c1; charof[(rid, p2)] = c2
        if facts is not None and rid in facts:
            f = facts[rid]
        else:
            path = _capture_path(rid, cap, extra_dirs)
            if not path: continue
            f = facts_from_capture(path)
        rows += build_rows(set_key, rid, {'p1': p1, 'p2': p2}, {'p1': c1, 'p2': c2}, f)
    _write(con, set_key, rows, charof)
    return rows


# ---------------------------------------------------------------- backfill (sets with a rekka character, from the captures)

def _job(args):
    rid, path = args
    try:
        import paths  # noqa: F401  loads tools\.env (SF6_MOVES) before the analyzer reads it
        return rid, facts_from_capture(path), None
    except Exception as e:
        return rid, None, f'{type(e).__name__}: {e}'


def backfill(db, only=None, workers=None, quiet=False):
    """Fill rekka_chains and the rk_* / rkd_* counters for every set with a rekka character (or one set) from the captures,
    without a re-analysis. The labels come from the current analyzer (label_capture). Back up first."""
    import sqlite3
    from concurrent.futures import ProcessPoolExecutor
    from . import store as STORE
    con = sqlite3.connect(db); STORE.ensure(con, db)
    chars = sorted(REKKAS)
    q = (f"SELECT set_key, replay_id, capture_file FROM games WHERE (p1_char IN ({','.join('?' * len(chars))}) OR p2_char IN ({','.join('?' * len(chars))}))"
         + (' AND set_key = ?' if only else '') + ' ORDER BY set_key, game_no')
    jobs, sets_of, miss = [], C.defaultdict(list), 0
    for sk, rid, cap in con.execute(q, (*chars, *chars) + ((only,) if only else ())):
        p = _capture_path(rid, cap)
        if p: jobs.append((rid, p)); sets_of[sk].append(rid)
        else: miss += 1
    facts = {}
    from .store import chunk as _chunk   # T-150: clean points for the writer lock (a waiting short job gets in)
    with ProcessPoolExecutor(max_workers=workers or max(1, (os.cpu_count() or 2) - 1)) as ex:
        for i, (rid, f, err) in enumerate(ex.map(_job, jobs, chunksize=2), 1):
            _chunk(con)
            if err:
                if not quiet: print('skip', rid, err)
                miss += 1; continue
            facts[rid] = f
    n = rows = 0
    for sk, rids in sets_of.items():
        rows += len(store(con, sk, facts={r: facts[r] for r in rids if r in facts})); n += 1
        if n % 100 == 0: con.commit()
        _chunk(con)
    con.commit(); con.close()
    return dict(sets=n, games=len(facts), chains=rows, skipped=miss)


# ---------------------------------------------------------------- reading it back

def _row_dicts(con, where='', args=()):
    cur = con.execute(f"SELECT {','.join(COLS)} FROM rekka_chains {where} ORDER BY set_key, replay_id, frame", args)
    return [dict(zip(COLS, r)) for r in cur]


def _player(con, player):
    if not player: return None
    r = con.execute('SELECT player_id FROM players WHERE cfn_id = ? OR name = ? ORDER BY cfn_id = ? DESC', (player, player, player)).fetchone()
    return r[0] if r else -1


def show(con, set_key, player=None):
    """Text: one set's rekka chains, game by game (player = a name or CFN: only theirs)."""
    sk = con.execute('SELECT set_key FROM sets WHERE set_key LIKE ?', (set_key + '%',)).fetchone()
    if not sk: return f'no set {set_key}'
    sk = sk[0]
    names = dict(con.execute('SELECT player_id, name FROM players'))
    pid = _player(con, player)
    gno = dict(con.execute('SELECT replay_id, game_no FROM games WHERE set_key = ?', (sk,)))
    rows = sorted((r for r in _row_dicts(con, 'WHERE set_key = ?', (sk,)) if pid is None or r['player_id'] == pid),
                  key=lambda r: (gno.get(r['replay_id']) or 0, r['frame']))
    if not rows: return f'{sk}: no rekka chains'
    L = [f'{sk}: {len(rows)} rekka chains']
    for r in rows:
        parts = []
        for n in range(1, r['last_stage'] + 1):
            x = r[f's{n}_result']
            if x is None: continue
            t = f"{n}:{x}" + (f" ({r[f's{n}_adv']:+d})" if r[f's{n}_adv'] is not None else '')
            if r[f's{n}_def']:
                t += f" -> {names.get(r['opp_id'])} {r[f's{n}_def']}" + (f" {r[f's{n}_def_move']}" if r[f's{n}_def_move'] else '') + \
                     (f" after {r[f's{n}_def_wait']}f" if r[f's{n}_def_wait'] else '') + \
                     (f": {r[f's{n}_out']}" if r[f's{n}_out'] else '') + (f" ({r[f's{n}_out_dmg']} dmg)" if r[f's{n}_out_dmg'] else '')
            parts.append(t)
        L.append(f"  G{gno.get(r['replay_id'])} R{r['round']} @{r['round_timer']}  {names.get(r['player_id'])} ({r['char']}{', ' + r['kind'] if r.get('kind') == 'rekka-like' else ''}) {r['move']}"
                 f"{' enhanced' if r['enhanced'] else ''}{', branch ' + r['branch'] if r['branch'] else ''}, stage {r['last_stage']}, {r['distance'] / 2:.2f} sq: " + '; '.join(parts))
    return '\n'.join(L)


def _pct(a, b):
    return f'{100 * a / b:.0f}% ({a}/{b})' if b else '-'


def _avg(v):
    return f' ({sum(v) / len(v):.0f})' if v else ''


def grid(rows, n):
    """{('continued' | 'stopped', choice): {'n': count, 'out': Counter(out), 'dmg': {out: [damage]}}} after a blocked stage n."""
    g = {}
    for r in rows:
        if r.get(f's{n}_result') != 'blocked' or not r.get(f's{n}_def'): continue
        cell = g.setdefault(('continued' if (r.get('last_stage') or 0) > n else 'stopped', r[f's{n}_def']),
                            dict(n=0, out=C.Counter(), dmg=C.defaultdict(list)))
        cell['n'] += 1; o = r.get(f's{n}_out') or 'unknown'; cell['out'][o] += 1
        if r.get(f's{n}_out_dmg'): cell['dmg'][o].append(r[f's{n}_out_dmg'])
    return g


def table(con, char=None, player=None, kind=None):
    """Text: per kind (rekka, rekka-like: never pooled, T-125), stop shares (attacker), then per blocked stage the attacker
    continued / stopped x the defender's choice, with what came of it (count, average damage in brackets) and the pooled
    rates, over the rows."""
    where, args = [], []
    if char: where.append('char = ?'); args.append(char)
    if kind: where.append('kind = ?'); args.append(kind)
    pid = _player(con, player)
    if pid is not None: where.append('(player_id = ? OR opp_id = ?)'); args += [pid, pid]
    rows = _row_dicts(con, ('WHERE ' + ' AND '.join(where)) if where else '', tuple(args))
    if not rows: return 'no rekka chains'
    by_kind = C.defaultdict(list)
    for r in rows: by_kind[r.get('kind') or kind_of(r['char']) or 'rekka'].append(r)
    return '\n\n'.join(_table_kind(k, by_kind[k], char, player) for k in KINDS if by_kind.get(k))


def _table_kind(kind, rows, char, player):
    ak, dk = KINDS[kind]
    m = counters([dict(r, opp_id=-2, player_id=-1) for r in rows])
    att = C.Counter(); dfn = C.Counter()
    for (_, p), v in m.items():
        (att if p == -1 else dfn).update(v)
    n = att[f'{ak}_n']
    chars = ', '.join(sorted({r['char'] for r in rows}))
    br = C.Counter(r['branch'] for r in rows if r['branch'])
    L = [f"{n} {kind} chains ({char or chars}{', player ' + player if player else ''})",
         f"  stopped at stage 1 {_pct(att[f'{ak}_stop1'], n)}, 2 {_pct(att[f'{ak}_stop2'], n)}, 3 {_pct(att[f'{ak}_stop3'], n)}"]
    if br: L.append("  branch: " + ', '.join(f'{b} {c}' for b, c in br.most_common()))
    for s in range(1, STAGES + 1):
        g = grid(rows, s)
        if not g: continue
        tot = sum(c['n'] for c in g.values()); ng = sum(c['n'] for (_, d), c in g.items() if d == 'no gap')
        d_ = lambda x: dfn[f'{dk}_s{s}_{x}']
        b = d_('n')
        L.append(f"  after a blocked stage {s}: {tot} (no gap {ng})")
        for side in ('continued', 'stopped'):
            cells = [(d, g[(side, d)]) for d in CHOICES if (side, d) in g] + \
                    [(d, c) for (sd, d), c in g.items() if sd == side and d not in CHOICES]
            if not cells: continue
            L.append(f"    attacker {side} ({sum(c['n'] for _, c in cells)}):")
            for d, c in cells:
                L.append(f"      {d:15} {c['n']:4}  " + ', '.join(f"{o} {k}{_avg(c['dmg'].get(o))}" for o, k in c['out'].most_common()))
        rates = [f"pressed {_pct(d_('press'), b)}", f"press won {_pct(d_('press_won'), d_('press'))}",
                 f"pressed when stopped {_pct(d_('press_stop'), d_('stop'))}",
                 f"held when stopped {_pct(d_('stop_wait'), d_('stop'))}",
                 f"walked forward {_pct(d_('walkf'), b)}"]
        if s < STAGES:
            rates[3:3] = [f"pressed when continued {_pct(d_('press_cont'), d_('cont'))}"]
            rates.append(f"hit by the next stage {_pct(d_('hit'), b)}")
        L.append(f"    with a gap (n {b}): " + ', '.join(rates))
    return '\n'.join(L)
