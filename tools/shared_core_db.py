"""SF6 review history database (SQLite).

One file (history\\sf6.db in the coaching folder) holding every reviewed set: players (CFN ID + names),
sets, games, the analyzer's hits / events / timings, per-set stats, player reads, habits and matchup notes.

  python shared_core_db.py init  DB
  python shared_core_db.py ingest DB ANALYZER_OUTDIR META.json      # one set; META describes it (see ingest_set); also
                                                          # computes its spectra (spectra_backfill.py), --no-spectra to skip,
                                                          # and refreshes the personal baseline (player_baseline.py)
  python shared_core_db.py sql   DB "SELECT ..."                   # ad-hoc query, prints rows
  python shared_core_db.py mr    DB [SETKEY ...]                  # MR change per game and MR after each ranked set (sfbuff's Elo, K=16);
                                                          # ingest does this for its set. Warns when MR says the games are out of order
  python shared_core_db.py odds  DB MY_MR OPP_MR                  # MR at stake (win / loss), game and FT2 / FT3 win chances from the MR gap
  python shared_core_db.py predict DB PREDICTION.json [--replace]  # store a blind prediction BEFORE the analyzer runs
                                                          # (ingest and predict queue as a short job while a batch holds
                                                          # sf6.db, T-151: store/lock.py short_job)
  python shared_core_db.py history DB --opp NAME|CFN [--opp-char C] [--player NAME|CFN (default: shotokan.json)] [--my-char C] [--before ISO] [--exclude ID,ID]
                                                          # pre-set history for a prediction, only from earlier sets

Blind predictions: build the pre-set facts with shared_core_blind_manifest.py (no results, no later MR), gather history with
`history` (only sets before the one predicted), write PREDICTION.json and store it with `predict` before running the
analyzer. `predict` refuses a set whose games are already in the database, and a stored prediction can't be replaced
once its set is ingested. Ingest links the prediction to its set and records the grade from review_docs.prediction.

Re-ingesting a set replaces it (same set_key), so a set can be re-analysed without duplicates.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import rank as RANK
import json, os, sqlite3, sys, datetime, collections as C

# The schema lives in shotokan/store/schema.sql (2026-12-10); store.ensure() creates and upgrades it.
from shotokan import store as STORE
from shotokan import chars as CHARS   # the set's character per player (T-152)
SCHEMA = STORE.schema_sql()   # kept for scripts that still read it

DR_TYPES = ('raw drive rush', 'pressure drive rush cancel', 'combo drive rush cancel', 'whiff drive rush cancel')



PW_COLS = ('set_key', 'replay_id', 'round', 'round_timer', 'defender_id', 'attacker_id', 'move', 'adv', 'distance', 'range', 'result', 'action',
           'wiki_adv', 'check_note', 'attacker_char', 'defender_char', 'adv_src', 'reach_dist', 'punish_hit_id', 'punish_starter', 'punish_damage',
           'defender_drive')
PW_INSERT = f"INSERT INTO punish_windows ({', '.join(PW_COLS)}) VALUES ({','.join('?' * len(PW_COLS))})"


def pw_row(k, x, defender_id, attacker_id, defender_char, attacker_char, hit_id):
    """One punish_windows row (PW_COLS) from an analyzer punish window (2026-12-16: names the columns, so added columns don't
    shift; analyzer output from before 2026-12-16 has no characters, reach profile or punish link: NULL; from before T-106,
    2026-12-18, no defender_drive: NULL)."""
    rd = x.get('reach_dist')
    return (k, x['game_id'], x['round'], x['round_timer'], defender_id, attacker_id, x['move'], x['adv'], x['distance'], x['range'], x['result'],
            x['action'], x['wiki_adv'], x['check'], attacker_char, defender_char, x.get('adv_src'), json.dumps(rd) if rd is not None else None,
            hit_id, x.get('punish_starter'), x.get('punish_damage'), x.get('defender_drive'))

def connect(db):
    """Open sf6.db for writing; store.ensure() brings its schema up to date first (tables, columns, migrations)."""
    return STORE.connect(db)


NAME_DAYS = 30   # past_player: how far outside a name's first / last sighting (player_names) a set's date may be


def past_player(con, name, seen, taken=()):
    """(player_id, current name) of the one player with a CFN ID who was seen under `name` around the date `seen` (within
    NAME_DAYS days of its first / last sighting in player_names); None when nobody was, or more than one (T-215)."""
    rows = con.execute('SELECT p.player_id, p.name FROM player_names n JOIN players p USING (player_id) WHERE n.name = ? AND p.cfn_id IS NOT NULL '
                       'AND julianday(?) BETWEEN julianday(n.first_seen) - ? AND julianday(n.last_seen) + ?',
                       (name, seen, NAME_DAYS, NAME_DAYS)).fetchall()
    rows = [r for r in rows if r[0] not in taken]
    if len(rows) > 1:
        print(f'WARNING ingest: {name} has no CFN ID in the capture and {len(rows)} players had that name around {seen} '
              f"(players {', '.join(str(r[0]) for r in rows)}): stored as a player without a CFN ID", file=sys.stderr)
    return rows[0] if len(rows) == 1 else None


def player(con, name, cfn_id=None, seen=None, keep=None, taken=()):
    """Find or create a player; records name changes. With a CFN ID, the ID decides (a player stored by name only gets it; a
    namesake with another ID is someone else). Without one (old captures), in this order (T-215, 2026-12-24):
      keep     the player ID the stored game has on this side (a re-ingest): players rename, so the name can't tell
      name     the player whose current name it is
      past     the one player with a CFN ID who had that name around the date (past_player), else a new player.
    taken: the player IDs of the set's other side, never matched."""
    cur = con.cursor()
    row = None
    if cfn_id:
        row = cur.execute('SELECT player_id, name FROM players WHERE cfn_id = ?', (cfn_id,)).fetchone()
        if not row:  # a player first stored by name only, now seen with an ID
            row = cur.execute('SELECT player_id, name FROM players WHERE name = ? AND cfn_id IS NULL', (name,)).fetchone()
            if row: cur.execute('UPDATE players SET cfn_id = ? WHERE player_id = ?', (cfn_id, row[0]))
    else:
        if keep is not None and keep not in taken:
            row = cur.execute('SELECT player_id, name FROM players WHERE player_id = ?', (keep,)).fetchone()
        if not row:
            row = next((r for r in cur.execute('SELECT player_id, name FROM players WHERE name = ? ORDER BY cfn_id IS NULL', (name,)).fetchall()
                        if r[0] not in taken), None)
        if not row:
            row = past_player(con, name, seen, taken)
    if not row:
        cur.execute('INSERT INTO players (cfn_id, name, first_seen, last_seen) VALUES (?, ?, ?, ?)', (cfn_id, name, seen, seen))
        pid = cur.lastrowid
    else:
        pid = row[0]
        # a display-name override (flag 'display_name', set with the rename command) keeps the chosen name;
        # the in-game name is still recorded in player_names
        dn = cur.execute("SELECT note FROM player_flags WHERE player_id = ? AND flag = 'display_name'", (pid,)).fetchone()
        if dn and dn[0]: name_shown = dn[0]
        else: name_shown = name
        if seen:
            # the name only follows the newest set: re-ingesting an old set must not bring back a name the player has since changed
            cur.execute('UPDATE players SET name = ? WHERE player_id = ? AND (last_seen IS NULL OR last_seen <= ?)', (name_shown, pid, seen))
            cur.execute('UPDATE players SET last_seen = MAX(COALESCE(last_seen, ?), ?), first_seen = MIN(COALESCE(first_seen, ?), ?) WHERE player_id = ?',
                        (seen, seen, seen, seen, pid))
    cur.execute('INSERT OR IGNORE INTO player_names (player_id, name, first_seen, last_seen) VALUES (?, ?, ?, ?)', (pid, name, seen, seen))
    if seen:
        cur.execute('UPDATE player_names SET last_seen = MAX(COALESCE(last_seen, ?), ?), first_seen = MIN(COALESCE(first_seen, ?), ?) WHERE player_id = ? AND name = ?',
                    (seen, seen, seen, seen, pid, name))
    return pid


def stored_sides(con, replay_ids):
    """{(replay_id, 'p1' | 'p2'): player_id} from the stored games rows; read before a re-ingest deletes the set. A replay's
    sides never change, so the side says which stored player a name in the capture is."""
    out = {}
    for rid in replay_ids:
        r = con.execute('SELECT p1_player_id, p2_player_id FROM games WHERE replay_id = ?', (rid,)).fetchone()
        for s, pid in zip(('p1', 'p2'), r or ()):
            if pid is not None: out[(rid, s)] = pid
    return out


def set_player_ids(con, games, infos, stored, seen):
    """{name in the capture: player_id} for a set (T-215): each name resolved once over the whole set, so an ID that only one
    game's capture has, or a stored player ID that only some games have (a game added to the set), counts for all of them.
    The side with a CFN ID goes first: the other one can't be the same player."""
    cfn, kept = {}, {}
    for g in games:
        i = infos[g['game_id']]
        for s in ('p1', 'p2'):
            n = i[s + '_name']
            cfn[n] = cfn.get(n) or i.get(s + '_cfn_id')
            kept.setdefault(n, C.Counter()).update([stored[(g['game_id'], s)]] if (g['game_id'], s) in stored else [])
    out = {}
    for n in sorted(cfn, key=lambda n: not cfn[n]):   # stable: otherwise in the order seen
        keep = kept[n].most_common(1)[0][0] if kept[n] else None
        out[n] = player(con, n, cfn[n], seen, keep, set(out.values()))
    return {n: out[n] for n in cfn}


def clear_moved(con, set_key, replay_ids, pids):
    """A re-ingest gave these games another player (T-215): drop what the set's delete doesn't reach, so nothing stays under the
    old ID. The rows by player go; the games count as not done for the extras step, which then writes press_outcomes and
    fireball_rushes again (it skips a game it did at this version)."""
    q = ','.join('?' * len(pids))
    for t in ('spectra', 'spectra_raw', 'style_labels', 'corner_time'):
        con.execute(f'DELETE FROM {t} WHERE set_key = ? AND player_id NOT IN ({q})', [set_key, *pids])
    con.executemany('DELETE FROM capture_extras_done WHERE replay_id = ?', [(r,) for r in replay_ids])


def defense_metrics(whf, jin, name):
    """Whiff-punish (shared_core_whiffs.py) and jump-in (shared_core_antiair.py) totals for one player; {} when not analysed."""
    m = {}
    if whf is not None:   # chances (>= 15f, free, in reach) and how many were punished; own whiffs and how many got punished
        # whiffed throws are kept apart (2026-12-12, shog): a whiffed throw tech punished is a shimmy, a whiffed offensive throw punished
        # its own thing; neither counts as a whiff punish of a button
        thr = [x for x in whf if x['move'] == 'LPLK']; whf = [x for x in whf if x['move'] != 'LPLK']
        ws = [x for x in whf if x['punisher'] == name and x['chance']]
        m['whiff_chances'] = len(ws); m['whiff_punishes'] = sum(x['result'] == 'punished' for x in ws)
        m['whiffs'] = sum(x['whiffer'] == name for x in whf)
        m['whiffs_punished'] = sum(x['whiffer'] == name and x['result'] == 'punished' for x in whf)
        for kind, pre in (('tech', 'tech_whiff'), ('throw', 'throw_whiff')):
            th = [x for x in thr if (x.get('throw_kind') or 'throw') == kind]
            m[pre + '_chances'] = sum(x['punisher'] == name and x['chance'] for x in th)
            m[pre + '_punishes'] = sum(x['punisher'] == name and x['result'] == 'punished' for x in th)
            m[pre + '_chance_punishes'] = sum(x['punisher'] == name and x['chance'] and x['result'] == 'punished' for x in th)
            m['own_' + pre + 's'] = sum(x['whiffer'] == name for x in th)
            m['own_' + pre + 's_punished'] = sum(x['whiffer'] == name and x['result'] == 'punished' for x in th)
        # the opponent's short whiffs (under 15 frames of recovery) in reach of this player, and how many they punished (2026-11-28):
        # not reactable, so these are spacing traps and pre-pressed buttons
        sh = [x for x in whf if x['punisher'] == name and (x['window'] or 0) < 15 and x.get('in_reach')]
        if any('in_reach' in x for x in whf):
            m['whiff_short_chances'] = len(sh); m['whiff_short_punishes'] = sum(x['result'] == 'punished' for x in sh)
    if jin is not None:   # jump-ins faced: anti-aired / stopped over the ones they were free for; own jump-ins and how many got anti-aired
        import shared_core_antiair
        # super jump cancels (C. Viper's High Jump out of a normal or special) aren't jump-ins (2026-12-16); their own counters
        sjc = [x for x in jin if x['jumper'] == name and not shared_core_antiair.counted(x)]
        m['super_jump_cancels'] = len(sjc)
        m['super_jumps_raw'] = sum(x['jumper'] == name and x.get('jump_type') == 'super jump' and shared_core_antiair.counted(x) for x in jin)
        # arc specials (T-56, 2026-12-16: E. Honda Sumo Smash, M. Bison Shadow Rise > Devil Reverse, C. Viper Burn Kick, ...):
        # left out of the default jump-in counters below, counted apart (arc_*), and both together in the *_all counters
        arc = shared_core_antiair.arc_counts(jin, name)
        m.update(arc)
        jin = [x for x in jin if shared_core_antiair.default(x)]
        m.update(shared_core_antiair.summary(jin, name))
        m['jumps_in'] = sum(x['jumper'] == name for x in jin)
        m['jumps_in_anti_aired'] = sum(x['jumper'] == name and x['result'] in shared_core_antiair.ANTI_AIRED for x in jin)
        m.update(shared_core_antiair.context_counts([x for x in jin if x['jumper'] == name], 'jumps_in'))   # own jumps by context (2026-12-15)
        m['jump_ins_free_all'] = m['jump_ins_free'] + arc['arc_faced_free']
        m['jump_ins_anti_aired_all'] = m['jump_ins_anti_aired'] + arc['arc_faced_aa']
        m['jump_ins_stopped_all'] = m['jump_ins_stopped'] + arc['arc_faced_stopped']
        m['jumps_in_all'] = m['jumps_in'] + arc['arc_own']
        m['jumps_in_anti_aired_all'] = m['jumps_in_anti_aired'] + arc['arc_own_aa']
    return m


def drive_impact_stats(mine, took):
    """Drive Impact results from hit rows (dicts with game_id, round, round_timer, starter, victim_move, damage; 2026-12-10).
    mine: hits this player dealt; took: hits this player took. One Drive Impact can leave two rows (the armor hit, then the
    combo after the crumple or wall splat, both with starter Drive Impact), so rows of one player within 3 seconds of the
    previous one in the same round are the same Drive Impact. A Drive Impact that beat the opponent's own Drive Impact counts
    in both drive_impact_hits and drive_impact_reactions."""
    def events(rows):
        out, last = [], {}
        for h in sorted(rows, key=lambda h: (h.get('game_id'), h.get('round'), -(h.get('round_timer') or 0))):
            g = (h.get('game_id'), h.get('round')); t = h.get('round_timer') or 0
            if g in last and 0 <= last[g] - t <= 3: out[-1]['damage'] += h['damage'] or 0; out[-1]['vs_di'] |= h.get('victim_move') == 'Drive Impact'
            else: out.append(dict(damage=h['damage'] or 0, vs_di=h.get('victim_move') == 'Drive Impact'))
            last[g] = t
        return out
    mine = [h for h in mine if h.get('hit_kind') != 'armor']; took = [h for h in took if h.get('hit_kind') != 'armor']   # armor absorbs (2026-12-16)
    di = events([h for h in mine if h.get('starter') == 'Drive Impact']); dl = events([h for h in took if h.get('victim_move') == 'Drive Impact'])
    dd, bd = sum(x['damage'] for x in di), sum(x['damage'] for x in dl)
    return dict(drive_impact_hits=len(di), drive_impact_damage=dd, drive_impact_reactions=sum(x['vs_di'] for x in di),
                drive_impact_beaten=len(dl), drive_impact_beaten_damage=bd, drive_impact_net_damage=dd - bd)


def drive_impact_counts(con, k):
    """set_stats / game_stats 'drive_impacts': Drive Impacts pressed (2026-12-10). From usage when it lists Drive Impact;
    else from resources (Drive spent on Drive Impact per round: one bar each, a partial bar near burnout counts as one),
    because before 2026-12-10 usage kept only each player's 30 most-used moves. 0 for players who pressed none.
    Looks rows up by replay ID: usage, resources and game_stats are keyed by replay_id, not set_key."""
    rids = [r for r, in con.execute('SELECT replay_id FROM games WHERE set_key=?', (k,))]
    if not rids:
        return
    q = ','.join('?' * len(rids))
    use = {(rid, p): n for rid, p, n in con.execute(f"SELECT replay_id, player_id, SUM(n) FROM usage WHERE replay_id IN ({q}) AND move='Drive Impact' GROUP BY 1, 2", rids)}
    res = {}
    for rid, p, b in con.execute(f'SELECT replay_id, player_id, drive_impact FROM resources WHERE replay_id IN ({q})', rids):
        b = b or 0; res[(rid, p)] = res.get((rid, p), 0) + (round(b) if b >= 1 else 1 if b > 0.05 else 0)
    games = con.execute(f"SELECT DISTINCT replay_id, player_id, character FROM game_stats WHERE replay_id IN ({q}) AND metric='rounds'", rids).fetchall()
    per = {(rid, p): use.get((rid, p)) or res.get((rid, p), 0) for rid, p, _ in games}
    con.executemany('INSERT OR REPLACE INTO game_stats VALUES (?,?,?,?,?,?)', [(k, rid, p, ch, 'drive_impacts', per[(rid, p)]) for rid, p, ch in games])
    tot = {}
    for (rid, p), n in per.items(): tot[p] = tot.get(p, 0) + n
    for (p,) in con.execute("SELECT player_id FROM set_stats WHERE set_key=? AND metric='rounds'", (k,)).fetchall():
        con.execute('INSERT OR REPLACE INTO set_stats VALUES (?,?,?,?)', (k, p, 'drive_impacts', tot.get(p, 0)))


# the string / poke tables by column name (2026-12-16): their `install` column is filled by the install step afterwards, so a
# bare 'INSERT ... VALUES' with 20 / 14 values broke once schema.sql added it
STRING_COLS = ('set_key, replay_id, round, round_timer, attacker_id, defender_id, string_no, idx, move, startup, wiki_adv, measured_adv, kind, gap, '
               'result, hit_kind, damage, ends_turn, end_reason, follow')
OKI_COLS = STRING_COLS + ', wake_active, meaty'   # T-167: the first press's timing against the wake-up (oki_strings only)
POKE_COLS = 'set_key, replay_id, round, round_timer, attacker_id, defender_id, move, startup, distance, result, reward, follow, next_move, class'
AFTER_BLOCK_COLS = ('set_key, replay_id, round, round_timer, defender_id, attacker_id, move, wiki_adv, measured_adv, attacker_continued, '
                    'adv_sign, action, action_move, frames_until, result, recovery, throw_inv, next_contact, gap')

def set_stats(hits, events, timings, games, pids, presses=None, pwin=None, whf=None, jin=None):
    """Per-player metrics for trend tracking (ints and shares)."""
    out = {}
    for name, pid in pids.items():
        mine = [h for h in hits if h['attacker'] == name]; took = [h for h in hits if h['victim'] == name]
        taken = sum(h['damage'] for h in took) or 0
        m = dict(games=len(games), rounds=sum(len([w for w in (g.get('round_winners') or '').split(',') if w.strip()]) for g in games),
                 damage_dealt=sum(h['damage'] for h in mine), damage_taken=taken,
                 counter_hits=sum(h['hit_kind'] == 'counter hit' for h in mine), punish_counters=sum(h['hit_kind'] == 'punish counter' for h in mine),
                 throws=sum(h['hit_kind'] == 'throw' for h in mine), anti_airs=sum(bool(h['anti_air']) for h in mine),
                 burnouts=sum(e['player'] == name and e['type'] == 'burnout' for e in events),
                 throw_techs=sum(e['player'] == name and e['type'] == 'throw tech' for e in events),
                 perfect_parries=sum(e['player'] == name and e['type'] == 'perfect parry' for e in events),
                 drive_reversals=sum(e['player'] == name and e['type'] == 'drive reversal' for e in events))
        # counter flags (T-61, 2026-12-16): cf_games / cf_rounds and the counter hits / punish counters of the games whose capture
        # carries the victim counter flags; the registry's counter metrics read these (shotokan/counterflags.py)
        from shotokan import counterflags as _CF
        m.update(_CF.stats(games, hits, name))
        m.update(drive_impact_stats(mine, took))   # Drive Impact results (2026-12-10); presses: drive_impact_counts()
        if presses:   # button economy (Theory #4): all presses and decision presses (opponent not being hit / knocked down)
            pr = [x for x in presses if x['player'] == name]
            m['presses'] = sum(x['presses'] for x in pr); m['decision_presses'] = sum(x['decision_presses'] for x in pr); m['press_rounds'] = len(pr)
        if pwin is not None:   # block punishes: windows of -5 or worse in reach (close / mid), and how many were punished
            # an unpunished window no starter of the defender's could reach in time is not a missed punish (2026-12-16,
            # shotokan/punish.window_reach; unknown reach stays counted). One rule with punish.recount (window_counts): the
            # stand-still counters and (T-106) their _mv twins, where the defender may walk, dash or Drive Rush in first
            from shotokan.punish import window_counts as _wc, attacker_counts as _ac
            m.update(_wc(pwin, name))
            m.update(_ac(pwin, name))   # T-159: the same windows from the attacker's side (unsafe moves left at range)
        m.update(defense_metrics(whf, jin, name))
        for t in DR_TYPES:
            m[t.replace(' ', '_')] = sum(e['player'] == name and e['type'] == t for e in events)
        # after-block / wake-up choices (2026-12-16: + backdash and the air options; shotokan/wakeup.timing_counters, which the
        # wake-up backfill shares)
        from shotokan import wakeup as _W
        m.update(_W.timing_counters([t for t in timings if t['player'] == name]))
        lens = C.Counter()
        sit = C.Counter()
        for h in took:
            lens[h['lens'] or 'Unclear / super'] += h['damage']; sit[h['situation']] += h['damage']
        for k, v in lens.items(): m['taken_share: ' + k] = round(v / taken, 4) if taken else 0
        for k, v in lens.items(): m['taken_dmg: ' + k] = v   # raw damage too, so shares can be weighted by how much was taken
        for k, v in sit.items(): m['taken_situation_share: ' + k] = round(v / taken, 4) if taken else 0
        out[pid] = m
    return out


def resource_row(k, r, names):
    b = r['drive_bars']
    return (k, r['game_id'], r['round'], names[r['player']], b.get('Drive Rush'), b.get('Drive Parry'), b.get('Drive Impact'), b.get('Drive Reversal'),
            b.get('OD specials'), b.get('other'), r['drive_total_bars'], r['super_bars'], json.dumps(r['supers']), r['burnouts'],
            round((r['drive_end'] or 0) / 10000, 2), round((r['super_end'] or 0) / 10000, 2),
            r.get('gain_hit'), r.get('gain_block'), r.get('parry_regain'), r.get('loss_block'), r.get('loss_hit'), r.get('loss_hit_drive_impact'), r.get('loss_hit_punish_counter'), r.get('drive_rush_cancel_bars'),
            b.get('Super Jump'))


_VERSIONS = {}   # {file: (its mtime and size, {replay_id: battle_version})}: a batch reads each battle log once (T-245)


def battle_versions(ids):
    """replay_id -> Buckler battle_version, from the battle logs buckler_replays.py saves (tools/batch/*_replays.json; the field
    is kept since 2026-12-02). Replays in no saved log are left out."""
    import glob
    want, out = set(ids), {}
    here = os.path.dirname(os.path.abspath(__file__))   # batch/ sits next to this script locally, at the repo root in the tools repo
    for f in glob.glob(os.path.join(here, 'batch', '*_replays.json')) + glob.glob(os.path.join(here, '..', 'batch', '*_replays.json')):
        try:
            st = os.stat(f); sig = (st.st_mtime_ns, st.st_size)
            if _VERSIONS.get(f, (None,))[0] != sig:
                rows = json.load(open(f, encoding='utf-8'))
                _VERSIONS[f] = (sig, {r['replay_id']: r['battle_version'] for r in (rows if isinstance(rows, list) else [])
                                      if isinstance(r, dict) and r.get('replay_id') and r.get('battle_version') is not None})
        except (OSError, ValueError): continue
        out.update((i, v) for i, v in _VERSIONS[f][1].items() if i in want)
    return out


def read_json(path):
    """A JSON file as UTF-8 (2026-12-16: a bare open() used the Windows code page and failed on Japanese names unless
    PYTHONUTF8=1). Falls back to the locale code page for an analyzer output written before the analyzer wrote UTF-8."""
    raw = open(path, 'rb').read()
    try:
        return json.loads(raw.decode('utf-8-sig'))
    except UnicodeDecodeError:
        import locale
        return json.loads(raw.decode(locale.getpreferredencoding(False)))


def focus_name(con, focus, info, names=None):
    """The focus player's name as written in this capture (what the analyzer output uses), from meta 'focus' given as a
    capture name, a CFN ID, or any current / past name of one of the two players (players / player_names). Players rename
    (2026-12-16): a later sf6.db name must not silently make the other player the focus. Raises when it matches neither side."""
    f = str(focus or '').strip()
    side = {s: (info.get(s + '_name'), str(info.get(s + '_cfn_id') or '')) for s in ('p1', 'p2')}
    for s, (n, cfn) in side.items():
        if f == n or (f and f == cfn):
            return n
    hit = []
    for s, (n, cfn) in side.items():
        pid = (names or {}).get(n)
        if pid is None and cfn:
            r = con.execute('SELECT player_id FROM players WHERE cfn_id = ?', (cfn,)).fetchone(); pid = r[0] if r else None
        if pid is not None and con.execute('SELECT 1 FROM players WHERE player_id = ? AND lower(name) = lower(?) UNION '
                                           'SELECT 1 FROM player_names WHERE player_id = ? AND lower(name) = lower(?)', (pid, f, pid, f)).fetchone():
            hit.append(n)
    if len(hit) == 1:
        return hit[0]
    raise ValueError(f"focus {focus!r} matches {'both' if hit else 'neither'} of {side['p1'][0]} / {side['p2'][0]}: pass the capture name or CFN ID")


def set_chars(games, infos, names):
    """{player_id: [character per game, in game order]} from the capture info blocks (T-152): sides can swap between games,
    so each game's character is taken by the player's name in that game's capture."""
    out = C.defaultdict(list)
    for g in sorted(games, key=lambda g: g.get('game_no') or 0):   # stable: games without a number keep their order
        i = infos[g['game_id']]
        for s in ('p1', 'p2'):
            pid = names.get(i.get(s + '_name'))
            if pid is not None:
                out[pid].append(i.get(s + '_char'))
    return dict(out)


def ingest_set(con, outdir, meta, commit=True):
    """meta: set_key, focus (name), played_date, ranked, review ('Full'/'Quick'), format, note, dashboard,
    games_missing, game_times [..], focus_mr [..] (per game, optional), capture_infos {replay_id: capture info block} (optional), reads [rows], habits [rows] (default: review_docs archetypes / habits), source (reads/habits origin),
    review_docs {dataset: rows} (hand-written Full-review content, kept across re-ingests), dash {"dashboard": "quick-dashboard", "set_no": N} (stable Set N)."""
    L = lambda n: read_json(os.path.join(outdir, n + '.json'))
    hits, events, timings, games = L('hits'), L('events'), L('timings'), L('games')
    presses = L('presses') if os.path.exists(os.path.join(outdir, 'presses.json')) else None
    infos = {}
    for n, g in enumerate(games):
        # capture_infos {replay_id: info}: the info blocks a caller already read (cli.py reanalyze, 2026-12-16), else the capture
        ci = (meta.get('capture_infos') or {}).get(g['game_id'])
        infos[g['game_id']] = dict(ci) if ci else load_info(meta['captures_local'][g['game_id']])
        for s_ in ('p1', 'p2'):   # names typed in Move Export for ids the game doesn't name (char_names.json)
            c_ = infos[g['game_id']].get(s_ + '_char') or ''
            if c_.startswith('char_') and c_[5:] in (meta.get('char_names') or {}):
                infos[g['game_id']][s_ + '_char'] = meta['char_names'][c_[5:]]
        for s_, c_ in (meta.get('override') or {}).get(g['game_id'], {}).items():   # stale labels in pre-v3.1 captures
            infos[g['game_id']][s_ + '_char'] = c_
        if meta.get('game_numbers'): g['game_no'] = meta['game_numbers'][n]          # e.g. a game missing from the set
    # T-146: analyzer output written before the reversal lens split carries the one old lens; sort it the way the analyzer
    # does now (the attacker's character and the starter label), before the hits rows and the damage-taken shares are written
    from shotokan import revlens
    revlens.split_rows(hits, infos)
    k = meta['set_key']
    cur = con.cursor()
    prev_reviewed, prev_excluded = cur.execute('SELECT reviewed_at, excluded FROM sets WHERE set_key = ?', (k,)).fetchone() or (None, None)
    prev_version = dict(cur.execute('SELECT replay_id, battle_version FROM games WHERE set_key = ? AND battle_version IS NOT NULL', (k,)).fetchall())
    stored = stored_sides(con, [g['game_id'] for g in games])   # before the delete: the games rows go with the set
    set_ids = {r for (r,) in cur.execute('SELECT replay_id FROM games WHERE set_key = ?', (k,))} | {g['game_id'] for g in games} | set(k.split('_'))   # every game the set has or had
    cur.execute('DELETE FROM sets WHERE set_key = ?', (k,))
    seen = meta.get('played_date')
    names = set_player_ids(con, games, infos, stored, seen)
    moved = [g['game_id'] for g in games if any(stored.get((g['game_id'], s), names[infos[g['game_id']][s + '_name']]) != names[infos[g['game_id']][s + '_name']]
                                                for s in ('p1', 'p2'))]
    if moved: clear_moved(con, k, moved, set(names.values()))
    focus = focus_name(con, meta['focus'], infos[games[0]['game_id']], names); opp = next(n for n in names if n != focus)
    i0 = infos[games[0]['game_id']]
    fs = 'p1' if i0['p1_name'] == focus else 'p2'; os_ = 'p2' if fs == 'p1' else 'p1'
    fg = sum(g['winner'] == focus for g in games) + meta.get('extra_focus_wins', 0)
    og = len(games) - sum(g['winner'] == focus for g in games) + meta.get('extra_opp_wins', 0)
    winner = None if meta.get('incomplete') else (names[focus] if fg > og else names[opp])   # incomplete set (e.g. FT2 left 1-0 / 1-1): no winner
    # the set's character per player: the most-played one, ties to the one played first (T-152 Q1, 2026-12-19; was game 1's),
    # with a warning when a player switches mid-set (Q4). A META focus_char / opp_char still overrides.
    played = set_chars(games, infos, names)
    for n_, pid_ in ((focus, names[focus]), (opp, names[opp])):
        note_ = CHARS.switch_note(played.get(pid_, []))
        if note_:
            print(f'WARNING ingest {k}: {n_} switched character mid-set ({note_}); set character {CHARS.main_char(played[pid_])} '
                  '(most games, ties to the first)', file=sys.stderr)
    cur.execute('INSERT INTO sets (set_key, played_date, ranked, format, review, focus_player_id, opp_player_id, focus_char, opp_char, '
                'focus_games, opp_games, winner_player_id, focus_mr_start, games_missing, note, dashboard, analyzer, ingested_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                (k, seen, meta.get('ranked'), meta.get('format', 'FT2'), meta.get('review'), names[focus], names[opp],
                 meta.get('focus_char') or CHARS.main_char(played.get(names[focus], [])) or i0[fs + '_char'],
                 meta.get('opp_char') or CHARS.main_char(played.get(names[opp], [])) or i0[os_ + '_char'], fg, og, winner,
                 (meta.get('focus_mr') or [None])[0] or None, meta.get('games_missing', 0), meta.get('note'), meta.get('dashboard'),
                 meta.get('analyzer', 'shared_core_analyze.py'), datetime.datetime.now().isoformat(timespec='seconds')))
    cur.execute('UPDATE sets SET reviewed_at = ? WHERE set_key = ?',
                (meta.get('reviewed_at') or prev_reviewed or datetime.datetime.now().isoformat(timespec='seconds'), k))   # first review time, kept on re-ingest
    # excluded: a reason (e.g. '1v1me' for a betting match that opens with a ~30 s warm-up). Kept in the database, left out of
    # history, the published site and its stats. Set by META 'excluded' or `shared_core_db.py exclude`; kept on re-ingest.
    cur.execute('UPDATE sets SET excluded = ? WHERE set_key = ?', (meta.get('excluded', prev_excluded), k))
    for n, g in enumerate(games):
        i = infos[g['game_id']]
        fm = (meta.get('focus_mr') or [None] * len(games))[n] if n < len(meta.get('focus_mr') or []) else None
        # the focus player's side in this game (2026-12-16: was game 1's side, so after a side swap a per-game focus MR went to the opponent)
        fsg = 'p1' if names.get(i['p1_name']) == names[focus] else 'p2'
        p1mr = i.get('p1_mr') or (fm if fsg == 'p1' else None); p2mr = i.get('p2_mr') or (fm if fsg == 'p2' else None)
        lp1, lp2 = i.get('p1_lp'), i.get('p2_lp')
        cur.execute('INSERT OR REPLACE INTO games (replay_id, set_key, game_no, played_time, p1_player_id, p2_player_id, p1_char, p2_char, '
                    'p1_control, p2_control, p1_mr, p2_mr, winner_player_id, round_score, round_winners, capture_file, p1_lp, p2_lp, p1_rank, p2_rank) '
                    'VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                    (g['game_id'], k, g['game_no'], (meta.get('game_times') or [None] * 9)[n] if meta.get('game_times') else None,
                     names[i['p1_name']], names[i['p2_name']], i['p1_char'], i['p2_char'], i.get('p1_control'), i.get('p2_control'),
                     p1mr or None, p2mr or None, names[g['winner']], g['round_score'], g['round_winners'], meta['captures'][g['game_id']],
                     lp1, lp2, RANK.label(lp1, p1mr), RANK.label(lp2, p2mr)))
    # battle_version: META battle_versions {replay_id: version}, else the saved Buckler battle logs, else what the game had before
    bv = dict(prev_version); bv.update(battle_versions([g['game_id'] for g in games])); bv.update(meta.get('battle_versions') or {})
    for g in games:
        if bv.get(g['game_id']) is not None: cur.execute('UPDATE games SET battle_version = ? WHERE replay_id = ?', (bv[g['game_id']], g['game_id']))
    charof = {}
    for g in games:
        i = infos[g['game_id']]
        for s in ('p1', 'p2'): charof[(g['game_id'], i[s + '_name'])] = i[s + '_char']
    cur.executemany('INSERT INTO hits (set_key, replay_id, round, round_timer, attacker_id, victim_id, attacker_char, victim_char, damage, starter, hits_in_combo, hit_kind, anti_air, situation, lens, victim_state, victim_move, note, drive_spent, super_spent, drive_gained, drive_damage, knockdown, kd_adv, corner_dist, victim_drive_after, recoverable, white_cashed) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                    [(k, h['game_id'], h['round'], h['round_timer'], names[h['attacker']], names[h['victim']], charof.get((h['game_id'], h['attacker'])),
                      charof.get((h['game_id'], h['victim'])), h['damage'], h['starter'], h.get('hits_in_combo'), h['hit_kind'], int(bool(h.get('anti_air'))),
                      h.get('situation'), h.get('lens'), h.get('victim_state'), h.get('victim_move'), h.get('note'),
                      h.get('drive_spent'), h.get('super_spent'), h.get('drive_gained'), h.get('drive_damage'), h.get('knockdown'), h.get('kd_adv'), h.get('corner_dist'), h.get('victim_drive_after'), h.get('recoverable'), h.get('white_cashed')) for h in hits])
    # combo routes (analyzer 2026-11-30+): paired with the hit rows just inserted, in the same order
    cur.execute('DELETE FROM combo_routes WHERE set_key=?', (k,))
    hid = [r[0] for r in cur.execute('SELECT hit_id FROM hits WHERE set_key=? ORDER BY hit_id', (k,))][-len(hits):] if hits else []
    cur.executemany('INSERT INTO combo_routes VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                    [(i, k, h['game_id'], names[h['attacker']], charof.get((h['game_id'], h['attacker'])), h['route'], h.get('drive_before'), h.get('super_before'),
                      h.get('victim_hp_before'), h.get('victim_hp_after'), h.get('killed'), h.get('corner_dist_start'), h.get('dist_start'), h.get('stocks_before'), h.get('attacker_hp_before'),
                      h.get('back_dist_start'), h.get('back_dist_end'), h.get('carry'), h.get('side_switch'), h.get('install'), h.get('stun'))
                     for i, h in zip(hid, hits) if h.get('route') is not None])
    cur.executemany('INSERT INTO events (set_key, replay_id, round, round_timer, player_id, type, note) VALUES (?,?,?,?,?,?,?)',
                    [(k, e['game_id'], e['round'], e.get('round_timer'), names[e['player']], e['type'], e.get('note')) for e in events])
    cur.executemany('INSERT INTO timings (set_key, replay_id, round, round_timer, player_id, event, action, frames_until, recovery, throw_inv, air_delay) VALUES (?,?,?,?,?,?,?,?,?,?,?)',
                    [(k, t['game_id'], t['round'], t['round_timer'], names[t['player']], t['event'], t['action'], t['frames_until'],
                      t.get('recovery'), t.get('throw_inv'), t.get('air_delay')) for t in timings])
    if os.path.exists(f'{outdir}/resources.json'):
        cur.execute('DELETE FROM resources WHERE set_key=?', (k,))
        cur.executemany('INSERT OR REPLACE INTO resources VALUES (' + ','.join('?' * 25) + ')', [resource_row(k, r, names) for r in L('resources')])
    cur.execute('DELETE FROM parries WHERE set_key=?', (k,))
    if os.path.exists(f'{outdir}/parries.json'):
        cur.executemany('INSERT INTO parries VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)', [(k, x['game_id'], x['round'], x['round_timer'], names[x['player']], x['frames'], x['drive_before'], x['cost'],
                                                                                x['hits_parried'], x['regained'], x['net'], int(bool(x['perfect'])), x['next']) for x in L('parries')])
    cur.execute('DELETE FROM punish_windows WHERE set_key=?', (k,))
    pwin = L('punish_windows') if os.path.exists(f'{outdir}/punish_windows.json') else []
    # 2026-12-16: the characters, where the advantage came from, the reach profile and the punish combo (frame-exact link:
    # the hits row whose first hit is the window's hit_frame, from the analyzer's punish_hit); the punish step fills the verdict
    hit_of = {(h['game_id'], h.get('frame')): i for i, h in zip(hid, hits)}
    cur.executemany(PW_INSERT, [pw_row(k, x, names[x['defender']], names[x['attacker']], x.get('defender_char') or charof.get((x['game_id'], x['defender'])),
                                       x.get('attacker_char') or charof.get((x['game_id'], x['attacker'])),
                                       hit_of.get((x['game_id'], x.get('punish_frame'))) if x.get('punish_hit') else None) for x in pwin])
    cur.execute('DELETE FROM whiff_windows WHERE set_key=?', (k,))
    whf = L('whiffs') if os.path.exists(f'{outdir}/whiffs.json') else None
    if whf:
        cur.executemany('INSERT INTO whiff_windows VALUES (' + ','.join('?' * 18) + ')', [(k, x['game_id'], x['round'], x['round_timer'], names[x['whiffer']], names[x['punisher']], x['move'], x['window'],
                                                                                         x['distance'], x['punisher_state'], x['result'], x['why'], x['punish'], x['pressed'], x['best'], int(x['chance']),
                                                                                         None if x.get('in_reach') is None else int(x['in_reach']), x.get('throw_kind')) for x in whf])
    cur.execute('DELETE FROM jump_ins WHERE set_key=?', (k,))
    jin = L('jump_ins') if os.path.exists(f'{outdir}/jump_ins.json') else None
    if jin:
        cur.executemany('INSERT INTO jump_ins VALUES (' + ','.join('?' * 20) + ')', [(k, x['game_id'], x['round'], x['round_timer'], names[x['jumper']], names[x['defender']], x['direction'], x['jump_attack'],
                                                                                    x['result'], int(x['defender_free']), x['pressed'], x['anti_air_with'], None if x['opened'] is None else int(x['opened']), x['distance'], x['land_distance'],
                                                                                    x.get('context'), x.get('context_gap'), x.get('context_side'), x.get('jump_type'), x.get('cancel_from')) for x in jin])
    cur.execute('DELETE FROM doll_setups WHERE set_key=?', (k,))
    dol = L('dolls') if os.path.exists(f'{outdir}/dolls.json') else []
    cur.executemany('INSERT INTO doll_setups VALUES (' + ','.join('?' * 17) + ')', [(k, x['game_id'], x['round'], x['round_timer'], names[x['owner']], names[x['opponent']], x['placed_on'],
                    x['trigger'], x['end'], x['opp_wake'], x['owner_next'], x['result'], x['damage'], x['damage_taken'], x['frames'], x.get('strength'), x['actions']) for x in dol])
    import shared_core_projectiles as PJ   # projectiles / objects (2026-12-13); fireball metrics only from games that had a projectile log
    cur.execute('DELETE FROM projectiles WHERE set_key=?', (k,))
    prj = L('projectiles') if os.path.exists(f'{outdir}/projectiles.json') else None
    prj_games = {g['game_id'] for g in games if g.get('projectile_log')} if prj is not None else set()
    if prj: cur.executemany('INSERT INTO projectiles VALUES (' + ','.join('?' * PJ.COLUMNS) + ')', [PJ.db_row(k, x, names.get) for x in prj])
    cur.execute('DELETE FROM oki_strings WHERE set_key=?', (k,)); cur.execute('DELETE FROM after_block WHERE set_key=?', (k,))
    import shared_core_turns
    oks = shared_core_turns.legacy_kinds(L('oki_strings')) if os.path.exists(f'{outdir}/oki_strings.json') else []   # T-167: old output said 'meaty'
    abl = L('after_block') if os.path.exists(f'{outdir}/after_block.json') else []
    prs = L('pressure_strings') if os.path.exists(f'{outdir}/pressure_strings.json') else []
    cur.execute('DELETE FROM pressure_strings WHERE set_key=?', (k,))
    pks = L('pokes') if os.path.exists(f'{outdir}/pokes.json') else []
    wku = L('wake_ups') if os.path.exists(f'{outdir}/wake_ups.json') else None   # every wake-up, for the after-a-reversal counts (2026-12-14)
    cur.execute('DELETE FROM pokes WHERE set_key=?', (k,))
    cur.executemany(f'INSERT INTO pokes ({POKE_COLS}) VALUES (' + ','.join('?' * 14) + ')', [(k, x['game_id'], x['round'], x['round_timer'], names[x['attacker']], names[x['defender']],
                    x['move'], x['startup'], x['distance'], x['result'], x['reward'], x['follow'], x['next_move'], x.get('cls')) for x in pks])
    cur.executemany(f'INSERT INTO pressure_strings ({STRING_COLS}) VALUES (' + ','.join('?' * 20) + ')', [(k, x['game_id'], x['round'], x['round_timer'], names[x['attacker']], names[x['defender']],
                    x['string_no'], x['idx'], x['move'], x['startup'], x['wiki_adv'], x['measured_adv'], x['kind'], x['gap'], x['result'], x['hit_kind'], x['damage'],
                    x['ends_turn'], x['end_reason'], x['follow']) for x in prs])
    cur.executemany(f'INSERT INTO oki_strings ({OKI_COLS}) VALUES (' + ','.join('?' * 22) + ')', [(k, x['game_id'], x['round'], x['round_timer'], names[x['attacker']], names[x['defender']],
                    x['string_no'], x['idx'], x['move'], x['startup'], x['wiki_adv'], x['measured_adv'], x['kind'], x['gap'], x['result'], x['hit_kind'], x['damage'],
                    x['ends_turn'], x['end_reason'], x['follow'], x.get('wake_active'), x.get('meaty')) for x in oks])
    cur.executemany(f'INSERT INTO after_block ({AFTER_BLOCK_COLS}) VALUES (' + ','.join('?' * 19) + ')', [(k, x['game_id'], x['round'], x['round_timer'], names[x['defender']], names[x['attacker']],
                    x['move'], x['wiki_adv'], x['measured_adv'], x['attacker_continued'], x['adv_sign'], x['action'], x['action_move'], x['frames_until'], x['result'],
                    x.get('recovery'), x.get('throw_inv'), x.get('next_contact'), x.get('gap')) for x in abl])
    if os.path.exists(f'{outdir}/corner.json'):   # time cornered per round (tools/corner_time.py); totals go into set_stats / game_stats below
        import corner_time
        crn = L('corner')
        for g in games:
            corner_time.store(con, k, g['game_id'], [r for r in crn if r['game_id'] == g['game_id']], names)
    import shared_core_doll, shared_core_turns
    for pid, m in set_stats(hits, events, timings, games, names, presses, pwin, whf, jin).items():
        m.update(shared_core_doll.doll_metrics(dol, next((n for n, i in names.items() if i == pid), None)))
        m.update(shared_core_turns.metrics(oks, abl, next((n for n, i in names.items() if i == pid), None), prs, pks, wku))
        if prj_games: m.update(PJ.metrics([x for x in prj if x['game_id'] in prj_games], next((n for n, i in names.items() if i == pid), None),
                                          sum(g.get('projectile_short_rounds') or 0 for g in games if g['game_id'] in prj_games)))
        cur.executemany('INSERT INTO set_stats VALUES (?,?,?,?)', [(k, pid, a, b) for a, b in m.items()])
    cur.executemany('DELETE FROM game_stats WHERE replay_id = ? AND set_key = ?', [(r, k) for r in set_ids])   # T-245: by the key's first column, not a table scan
    for g in games:   # per game too, so a player's stats can be split by character (and a mid-set character switch is split correctly)
        gid = g['game_id']; only = lambda rows: [x for x in rows if x.get('game_id') == gid]
        for name, pid in names.items():
            m = set_stats(only(hits), only(events), only(timings), [g], {name: pid}, only(presses) if presses else None, only(pwin), only(whf) if whf is not None else None, only(jin) if jin is not None else None)[pid]
            m.update(shared_core_doll.doll_metrics(only(dol), name))
            m.update(shared_core_turns.metrics(only(oks), only(abl), name, only(prs), only(pks), only(wku) if wku is not None else None))
            if gid in prj_games: m.update(PJ.metrics(only(prj), name, g.get('projectile_short_rounds') or 0))
            cur.executemany('INSERT OR REPLACE INTO game_stats VALUES (?,?,?,?,?,?)', [(k, gid, pid, charof.get((gid, name)), a, b) for a, b in m.items()])
    if os.path.exists(f'{outdir}/corner.json'):
        corner_time.write_stats(con, k, crn, names, per_game={g['game_id']: [r for r in crn if r['game_id'] == g['game_id']] for g in games})
    rep = os.path.join(outdir, 'report.md')
    if os.path.exists(rep):
        import ast, re
        gi = -1
        for line in open(rep, encoding='utf-8'):
            if line.startswith('# Game'): gi += 1
            m = re.match(r'\s+usage (.+?): (\[.*\])$', line)
            if m and 0 <= gi < len(games) and m.group(1) in names:
                cur.executemany('INSERT OR REPLACE INTO usage VALUES (?,?,?,?,?)',
                                [(k, games[gi]['game_id'], names[m.group(1)], mv, n) for mv, n in ast.literal_eval(m.group(2))])
    drive_impact_counts(con, k)
    for ds, rows in (meta.get('review_docs') or {}).items():
        if ds == 'story':   # the set page's Top highs / lows need scope 'set' and a rank (2026-12-03: 5 sets came in without them)
            rows = [dict(r, scope=r.get('scope') or 'set', rank=r.get('rank') or i + 1, confidence=r.get('confidence') or 'Medium')
                    for i, r in enumerate(rows)]
        cur.execute('INSERT OR REPLACE INTO review_docs VALUES (?,?,?,?)', (k, ds, json.dumps(rows, ensure_ascii=False), datetime.datetime.now().isoformat(timespec='seconds')))
    if meta.get('dash'):   # {"dashboard": name, "set_no": N or None (next free)}
        d = meta['dash']; have = cur.execute('SELECT set_no FROM dashboard_sets WHERE dashboard=? AND set_key=?', (d['dashboard'], k)).fetchone()
        if not have:
            no = d.get('set_no') or (cur.execute('SELECT COALESCE(MAX(set_no),0)+1 FROM dashboard_sets WHERE dashboard=?', (d['dashboard'],)).fetchone()[0])
            cur.execute('INSERT INTO dashboard_sets VALUES (?,?,?)', (d['dashboard'], k, no))
    src = meta.get('source')
    # A Full review's hand-written archetypes / habits live in review_docs; use them when META has no
    # separate reads / habits, so the reads and habits tables (and SHOTOKAN-WEB) always get them.
    docs = meta.get('review_docs') or {}
    if not meta.get('reads') and docs.get('archetypes'): meta['reads'] = docs['archetypes']
    if not meta.get('habits') and docs.get('habits'): meta['habits'] = docs['habits']
    for r in meta.get('reads', []):
        if r['player'] not in names: continue
        cur.execute('INSERT OR REPLACE INTO reads VALUES (?,?,?,?,?,?,?,?,?,?,?)',
                    (k, names[r['player']], r.get('character'), r.get('archetype'), r.get('lean'), r.get('confidence'), r.get('evidence'),
                     r.get('counter_note'), r.get('doc_risk_tolerance'), r.get('doc_temperament'), src))
    cur.executemany('INSERT INTO habits (set_key, player_id, kind, area, habit, seen, times, fix, confidence, source) VALUES (?,?,?,?,?,?,?,?,?,?)',
                    [(k, names[h['player']], h.get('kind'), h.get('area'), h.get('habit'), h.get('seen'), h.get('times'), h.get('fix'), h.get('confidence'), src)
                     for h in meta.get('habits', []) if h['player'] in names])
    if commit:   # commit=False: the ingest pipeline owns the transaction (review/ingest.py, a savepoint per step; T-85)
        con.commit()
    return k


def _ids_key(ids):
    return ','.join(sorted(i.strip().upper() for i in ids if i.strip()))


def store_prediction(con, pred, replace=False):
    """Store a blind prediction before any of its games are ingested. pred needs 'replays' (list of replay IDs) and
    'written_at'; 'manifest' (shared_core_blind_manifest.py output) is kept if present. Returns the prediction_id."""
    ids = pred.get('replays') or []
    if isinstance(ids, str): ids = ids.replace(',', ' ').split()
    if not ids: raise SystemExit("prediction needs 'replays': the set's replay IDs")
    if not pred.get('written_at'): raise SystemExit("prediction needs 'written_at'")
    key = _ids_key(ids)
    seen = [r[0] for r in con.execute(f"SELECT replay_id FROM games WHERE replay_id IN ({','.join('?' * len(ids))})", [i.upper() for i in ids])]
    if seen:
        raise SystemExit(f"refused: {', '.join(seen)} already ingested, so the result is known. Store predictions before the analyzer runs.")
    old = con.execute('SELECT prediction_id, set_key FROM predictions WHERE replay_ids=?', (key,)).fetchone()
    if old and not replace:
        raise SystemExit(f'a prediction for these replays is already stored (id {old[0]}); --replace to overwrite it before ingest')
    if old: con.execute('DELETE FROM predictions WHERE prediction_id=?', (old[0],))
    cur = con.execute('INSERT INTO predictions (replay_ids, written_at, stored_at, manifest, body) VALUES (?,?,?,?,?)',
                      (key, pred['written_at'], datetime.datetime.now().isoformat(timespec='seconds'),
                       json.dumps(pred.get('manifest')) if pred.get('manifest') is not None else None, json.dumps(pred)))
    con.commit()
    return cur.lastrowid


def link_prediction(con, set_key, meta, commit=True):
    """After ingest: attach the stored prediction to its set and record the grade from review_docs.prediction."""
    ids = [r[0] for r in con.execute('SELECT replay_id FROM games WHERE set_key=?', (set_key,))]
    row = con.execute('SELECT prediction_id FROM predictions WHERE replay_ids=?', (_ids_key(ids),)).fetchone()
    if not row:
        print('note: no stored blind prediction for this set (shared_core_db.py predict stores one before the analyzer runs)')
        return None
    grade = (meta.get('review_docs') or {}).get('prediction')
    con.execute('UPDATE predictions SET set_key=?, grade=COALESCE(?, grade), graded_at=CASE WHEN ? IS NULL THEN graded_at ELSE ? END WHERE prediction_id=?',
                (set_key, json.dumps(grade) if grade else None, json.dumps(grade) if grade else None,
                 datetime.datetime.now().isoformat(timespec='seconds'), row[0]))
    if commit:   # commit=False: inside the ingest pipeline's transaction (T-85)
        con.commit()
    return row[0]


def _pid(con, who):
    if not who: return None
    r = con.execute('SELECT player_id FROM players WHERE cfn_id=? OR name=? UNION SELECT player_id FROM player_names WHERE name=?', (who, who, who)).fetchone()
    return r[0] if r else None


def mr_change(my_mr, opp_mr, result):
    """MR change for one ranked game: Elo with K = 16, as in sfbuff (github.com/alanoliveira/sfbuff,
    app/models/master_rating_calculator.rb, MIT). result 1 win, 0 loss, 0.5 draw. Checked on sf6.db 2026-11-25:
    it matches the next game's MR in 314 of 316 game sides (the other 2 were one set stored in the wrong game order)."""
    return round(16 * (result - 1 / (1 + 10 ** ((opp_mr - my_mr) / 400.0))))


def mr_odds(my_mr, opp_mr):
    """What the MR gap says before a set (2026-11-25): every ranked game has 16 MR at stake, split by the Elo
    expectation, so the MR a player would lose is 16 x their chance to win the game (8 / 8 = 50%; +6 / -10 = 62.5%).
    Returns the win / loss MR, the game win chance and the chance to win an FT2 and an FT3 if every game had that chance."""
    p = 1 / (1 + 10 ** ((opp_mr - my_mr) / 400.0)); q = 1 - p
    return dict(win=mr_change(my_mr, opp_mr, 1), loss=mr_change(my_mr, opp_mr, 0), game=round(p, 3),
                ft2=round(p * p * (1 + 2 * q), 3), ft3=round(p ** 3 * (1 + 3 * q + 6 * q * q), 3))


def mr_changes(con, set_key):
    """Fill games.p1/p2_mr_change and sets.opp_mr_start / focus_mr_end / opp_mr_end for a ranked set where both players
    have an MR. A game's change is observed (the same player's MR in the set's next game minus this one) when there is a
    next game, else calculated with mr_change(); the last game of a set is always calculated. mr_change_source says which:
    'observed', 'calculated', or 'observed; formula says X / Y' when they disagree, which usually means the games are
    stored out of played order. Returns a list of those disagreements."""
    ranked = con.execute('SELECT ranked, focus_player_id, opp_player_id, focus_char, opp_char FROM sets WHERE set_key=?', (set_key,)).fetchone()
    if not ranked: return []
    rk, fpid, opid, fch, och = ranked
    g = con.execute('SELECT replay_id, game_no, p1_player_id, p2_player_id, p1_mr, p2_mr, winner_player_id, p1_char, p2_char FROM games '
                    'WHERE set_key=? ORDER BY game_no', (set_key,)).fetchall()
    mr_of = lambda row, pid: row[4] if row[2] == pid else row[5] if row[3] == pid else None
    # MR is per character: after a mid-set switch (T-152) the next game's MR is another character's, so it observes nothing
    char_of = lambda row, pid: row[7] if row[2] == pid else row[8] if row[3] == pid else None
    warn = []
    for i, row in enumerate(g):
        rid, _, p1, p2, m1, m2, w = row[:7]
        if not rk or not m1 or not m2 or m1 <= 0 or m2 <= 0:
            con.execute('UPDATE games SET p1_mr_change=NULL, p2_mr_change=NULL, mr_change_source=NULL WHERE replay_id=?', (rid,)); continue
        res = lambda pid: 0.5 if w is None else (1 if w == pid else 0)
        calc = (mr_change(m1, m2, res(p1)), mr_change(m2, m1, res(p2)))
        nxt = g[i + 1] if i + 1 < len(g) else None
        obs = None
        if nxt and char_of(nxt, p1) == char_of(row, p1) and char_of(nxt, p2) == char_of(row, p2):
            n1, n2 = mr_of(nxt, p1), mr_of(nxt, p2)
            if n1 and n2 and n1 > 0 and n2 > 0: obs = (n1 - m1, n2 - m2)
        if obs is None: ch, src = calc, 'calculated'
        elif all(abs(a - b) <= 1 for a, b in zip(obs, calc)): ch, src = obs, 'observed'
        else:
            ch, src = obs, f'observed; formula says {calc[0]:+d} / {calc[1]:+d}'
            warn.append(f'{set_key} game {row[1]} ({rid}): MR moved {obs[0]:+d} / {obs[1]:+d}, formula {calc[0]:+d} / {calc[1]:+d} (games out of order?)')
        con.execute('UPDATE games SET p1_mr_change=?, p2_mr_change=?, mr_change_source=? WHERE replay_id=?', (ch[0], ch[1], src, rid))
    first = g[0] if g else None; last = g[-1] if g else None
    # each player's first and last game on the set's character (T-152: a player who switched mid-set has their main's MR)
    on = lambda pid, ch: [row for row in g if not ch or not char_of(row, pid) or char_of(row, pid) == ch] or g
    firsts = {pid: on(pid, ch)[0] for pid, ch in ((fpid, fch), (opid, och))} if g else {}
    lasts = {pid: on(pid, ch)[-1] for pid, ch in ((fpid, fch), (opid, och))} if g else {}
    if first:   # MR at the start of the set from game 1, for every set (ranked or not; the MR bands use it). Before
        # 2026-12-10 only ranked sets got opp_mr_start here, so a re-ingest erased it on custom-room and casual sets.
        o0, f0 = mr_of(firsts[opid], opid), mr_of(firsts[fpid], fpid)
        con.execute('UPDATE sets SET opp_mr_start=?, focus_mr_start=COALESCE(NULLIF(focus_mr_start, 0), ?) WHERE set_key=?',
                    (o0 if o0 and o0 > 0 else None, f0 if f0 and f0 > 0 else None, set_key))
    ends = {}
    if first and last and rk:
        for pid in (fpid, opid):
            lg = lasts[pid]
            lc = con.execute('SELECT p1_mr_change, p2_mr_change FROM games WHERE replay_id=?', (lg[0],)).fetchone()
            m = mr_of(lg, pid); d = lc[0] if lg[2] == pid else lc[1]
            ends[pid] = m + d if m and m > 0 and d is not None else None
        con.execute('UPDATE sets SET focus_mr_end=?, opp_mr_end=? WHERE set_key=?', (ends.get(fpid), ends.get(opid), set_key))
    return warn


# Character names as stored in sf6.db (the capture's keys). Buckler's battle log and people write them differently
# ("Edmond Honda", "A.K.I.", "C. Viper", "M. Bison"); char_key() maps any spelling to the stored one (2026-11-30).
CHAR_KEYS = ['AKI', 'Akuma', 'Alex', 'Arjun', 'Blanka', 'C.Viper', 'Cammy', 'Chun-Li', 'Dee Jay', 'Dhalsim', 'E Honda', 'Ed', 'Elena',
             'Guile', 'Ingrid', 'JP', 'Jamie', 'Juri', 'Ken', 'Kimberly', 'Lily', 'Luke', 'M Bison', 'Mai', 'Manon', 'Marisa', 'Rashid',
             'Ryu', 'Sagat', 'Terry', 'Yasmine', 'Zangief']
CHAR_EXTRA = {'edmondhonda': 'E Honda', 'honda': 'E Honda', 'bison': 'M Bison', 'vega': 'M Bison', 'viper': 'C.Viper',
              'chun': 'Chun-Li', 'chunli': 'Chun-Li', 'char33': 'Yasmine', 'deejay': 'Dee Jay', 'gief': 'Zangief'}


def char_key(name):
    """Any spelling of a character's name -> the name sf6.db stores (unknown names come back unchanged)."""
    if not name: return name
    k = ''.join(ch for ch in name.lower() if ch.isalnum())
    for c in CHAR_KEYS:
        if ''.join(ch for ch in c.lower() if ch.isalnum()) == k: return c
    return CHAR_EXTRA.get(k, name)


def history(con, opp=None, opp_char=None, player=None, my_char=None, before=None, exclude=()):
    """Pre-set history for a prediction, only from sets before `before` (ISO date or datetime; default now).
    A set counts as earlier if played_date is before the date, or on the same date and its first game was played
    before the time (games.played_time, from the meta's game_times; ingest time only when no game time is stored).
    Times are compared as 'YYYY-MM-DD HH:MM[:SS]', so 'T' or ' ' separators both work."""
    import paths
    player = paths.require_player(player)
    opp_char, my_char = char_key(opp_char), char_key(my_char)
    before = (before or datetime.datetime.now().isoformat(timespec='seconds')).replace('T', ' ')
    day, tm = before[:10], (before[11:] if len(before) > 10 else None)
    ex = set(i.upper() for i in exclude)
    played = {}   # set_key -> its games' stored times: one query, not one per set (T-245)
    for sk_, t_ in con.execute('SELECT set_key, played_time FROM games WHERE played_time IS NOT NULL AND played_time<>""'):
        played.setdefault(sk_, []).append(t_)
    def started(sk, date, ing):
        ts = played.get(sk, [])
        ts = [t if len(t) > 8 else f'{date} {t}' for t in ts]   # some older rows store only 'HH:MM'
        return min(ts) if ts else (ing or '').replace('T', ' ')
    def earlier(sk, date, ing):
        if ex and any(r[0] in ex for r in con.execute('SELECT replay_id FROM games WHERE set_key=?', (sk,))): return False
        if date < day: return True
        if date != day or tm is None: return False
        st = started(sk, date, ing)
        return bool(st) and st[:16] < before[:16]   # to the minute; a set starting at `before` is the set itself
    me, op = _pid(con, player), _pid(con, opp)
    sets = [r for r in con.execute('SELECT set_key, played_date, ingested_at, format, ranked, focus_player_id, opp_player_id, focus_char, opp_char, '
                                   'focus_games, opp_games, winner_player_id FROM sets WHERE excluded IS NULL ORDER BY played_date') if earlier(r[0], r[1], r[2])]
    sets.sort(key=lambda r: (r[1], started(r[0], r[1], r[2])))   # same-day sets in played order
    out = {'before': before, 'vs_player': [], 'char_matchup': [], 'opp_reads': [], 'opp_habits': [], 'my_recent_habits': []}
    # how the opponent was found (2026-12-11): players rename, so look up by the CFN ID from the blind manifest; a name only
    # finds sets played under that name (or a recorded alias in player_names)
    by_cfn = bool(opp) and str(opp).isdigit() and op is not None and con.execute('SELECT 1 FROM players WHERE player_id=? AND cfn_id=?', (op, str(opp))).fetchone() is not None
    out['opp_lookup'] = ('not found' if op is None else 'cfn_id' if by_cfn else 'name') + ('' if by_cfn else ': pass the CFN ID from the blind manifest; players rename')
    name = lambda p: (con.execute('SELECT name FROM players WHERE player_id=?', (p,)).fetchone() or ['?'])[0]
    for sk, d, _, fmt, rk, f, o, fc, oc, fg, og, w in sets:
        pids = {f: fc, o: oc}
        row = dict(set_key=sk, date=d, format=fmt, ranked=rk, players=f'{name(f)} ({fc}) {fg}-{og} {name(o)} ({oc})', winner=name(w) if w else None)
        if op and op in pids: out['vs_player'].append(row)
        other = o if f == me else f
        if me in pids and opp_char and pids[me] == (my_char or pids[me]) and pids.get(other) == opp_char and other != me:
            out['char_matchup'].append(row)
        if op in pids:
            for r in con.execute('SELECT archetype, lean, confidence, evidence FROM reads WHERE set_key=? AND player_id=?', (sk, op)):
                out['opp_reads'].append(dict(set_key=sk, date=d, archetype=r[0], lean=r[1], confidence=r[2], evidence=r[3]))
            for r in con.execute('SELECT kind, area, habit, times FROM habits WHERE set_key=? AND player_id=?', (sk, op)):
                out['opp_habits'].append(dict(set_key=sk, kind=r[0], area=r[1], habit=r[2], times=r[3]))
    mine = [s for s in sets if me in (s[5], s[6])][-5:]
    for s in mine:
        for r in con.execute("SELECT kind, area, habit, times FROM habits WHERE set_key=? AND player_id=? AND kind IN ('Leak','Strength')", (s[0], me)):
            out['my_recent_habits'].append(dict(set_key=s[0], date=s[1], kind=r[0], area=r[1], habit=r[2], times=r[3]))
    return out


def load_info(path):
    """Just the capture's info block (plain or .gz): raw_decode from the "info" key, about 4x faster than the whole capture
    (T-175, here since T-245 for the queue, the blind manifest and the ingest); the whole capture when that fails."""
    import gzip
    with (gzip.open if path.endswith('.gz') else open)(path, 'rb') as f:
        raw = f.read()
    k = raw.find(b'"info"')
    if k >= 0:
        try:
            info = json.JSONDecoder().raw_decode(raw[raw.index(b'{', k):].decode('utf-8'))[0]
            if isinstance(info, dict) and 'p1_cfn_id' in info and 'battle_type' in info:
                return info
        except ValueError:
            pass
    return json.loads(raw)['info']


if __name__ == '__main__':
    from shotokan import store as _store
    cmd, db = sys.argv[1], sys.argv[2]
    # read commands open sf6.db read-only: no backup, no writer lock, no schema ensure (2026-12-16: a `history` lookup during
    # a review printed "backup: ..." and took the writer lock); sql is read-only too, a writing statement fails
    READ_CMDS = ('history', 'odds', 'sql', 'flags')
    if cmd in READ_CMDS:
        con = _store.connect(db, readonly=True)
    else:
        if cmd in ('ingest', 'predict'):   # T-151: a single-set writer queues as a short job while a batch holds sf6.db
            import atexit as _atexit, contextlib as _cl
            from shotokan.store import lock as _lock
            _job = _cl.ExitStack()
            _atexit.register(_job.close)   # the short hold is released however the command ends (SystemExit included)
            _job.enter_context(_lock.short_job(f'shared_core_db {cmd}', db))
        _store.backup_cli(sys.argv, 'shared_core_db')   # Rule 8: back up before writing (2026-12-13); none in a short hold
        con = connect(db)
    if cmd == 'ingest':   # the ingest pipeline lives in shotokan/review/ingest.py (2026-12-10); this command runs it
        con.close()
        from shotokan.review.ingest import ingest as _ingest
        _ingest(sys.argv[3], sys.argv[4], db, skip=('spectra', 'baseline') if '--no-spectra' in sys.argv else ())
        _job.close()
    elif cmd == 'predict':
        pid = store_prediction(con, json.load(open(sys.argv[3], encoding='utf-8')), replace='--replace' in sys.argv)
        con.close(); _job.close()
        print('stored prediction', pid)
    elif cmd == 'history':
        a = sys.argv[3:]
        opt = lambda k: a[a.index(k) + 1] if k in a else None
        h = history(con, opt('--opp'), opt('--opp-char'), opt('--player'), opt('--my-char'), opt('--before'),
                    (opt('--exclude') or '').replace(',', ' ').split())
        print(json.dumps(h, indent=1, ensure_ascii=False))
    elif cmd == 'mr':   # fill MR changes for every set (or the set keys given); prints sets whose MR says the game order is wrong
        keys = sys.argv[3:] or [r[0] for r in con.execute('SELECT set_key FROM sets')]
        warns = [w for k in keys for w in mr_changes(con, k)]
        con.commit()
        n = con.execute('SELECT COUNT(*), SUM(mr_change_source LIKE "observed%"), SUM(mr_change_source = "calculated") FROM games WHERE mr_change_source IS NOT NULL').fetchone()
        print(f'MR changes: {n[0]} games ({n[1]} observed, {n[2]} calculated) in {len(keys)} sets checked')
        for w in warns: print('MR check:', w)
    elif cmd == 'odds':   # python shared_core_db.py odds DB MY_MR OPP_MR
        print(json.dumps(mr_odds(float(sys.argv[3]), float(sys.argv[4]))))
    elif cmd == 'sql':
        cur = con.execute(sys.argv[3]); print(' | '.join(d[0] for d in cur.description))
        for r in cur.fetchall(): print(' | '.join('' if v is None else str(v) for v in r))
    elif cmd == 'flag':   # python shared_core_db.py flag DB "NAME|CFN" [FLAG] [--note "..."] [--remove]; FLAG defaults to 'notable'
        a = [x for x in sys.argv[3:]]
        note = a[a.index('--note') + 1] if '--note' in a else None
        args = [x for i, x in enumerate(a) if not x.startswith('--') and (i == 0 or a[i - 1] != '--note')]
        who, flag = args[0], (args[1] if len(args) > 1 else 'notable')
        row = con.execute('SELECT p.player_id, p.name FROM players p WHERE p.cfn_id = ? OR lower(p.name) = lower(?) '
                          'UNION SELECT n.player_id, p.name FROM player_names n JOIN players p USING (player_id) WHERE lower(n.name) = lower(?)',
                          (who, who, who)).fetchall()
        if len(row) != 1:
            sys.exit(f'{who}: {len(row)} players match; use the CFN ID')
        pid, name = row[0]
        if '--remove' in a:
            con.execute('DELETE FROM player_flags WHERE player_id = ? AND flag = ?', (pid, flag)); print('unflagged', name, flag)
        else:
            con.execute('INSERT OR REPLACE INTO player_flags VALUES (?,?,?,?)', (pid, flag, note, datetime.date.today().isoformat())); print('flagged', name, flag)
        con.commit()
    elif cmd == 'rename':   # python shared_core_db.py rename DB "NAME|CFN" NEWNAME [--remove]: display name kept across ingests
        args = sys.argv[3:]; who = args[0]
        r = con.execute('SELECT player_id, name FROM players WHERE cfn_id = ? OR name = ?', (who, who)).fetchone()
        if not r: sys.exit(f'no player {who}')
        if '--remove' in args:
            con.execute("DELETE FROM player_flags WHERE player_id = ? AND flag = 'display_name'", (r[0],)); print('display name removed for', r[1])
        else:
            new_name = args[1]
            con.execute('INSERT OR REPLACE INTO player_flags VALUES (?,?,?,?)', (r[0], 'display_name', new_name, datetime.date.today().isoformat()))
            con.execute('UPDATE players SET name = ? WHERE player_id = ?', (new_name, r[0])); print('renamed', r[1], '->', new_name)
        con.commit()
    elif cmd == 'exclude':   # python shared_core_db.py exclude DB SETKEY [REASON] [--remove]; REASON defaults to '1v1me'
        a = [x for x in sys.argv[3:] if not x.startswith('--')]
        k, why = a[0], (a[1] if len(a) > 1 else '1v1me')
        n = con.execute('UPDATE sets SET excluded = ? WHERE set_key = ?', (None if '--remove' in sys.argv else why, k)).rowcount
        con.commit(); print(('included' if '--remove' in sys.argv else f'excluded ({why})') if n else 'no such set', k)
    elif cmd == 'flags':   # list flagged players
        for r in con.execute('SELECT p.name, p.cfn_id, f.flag, f.note, f.added FROM player_flags f JOIN players p USING (player_id) ORDER BY f.flag, lower(p.name)'):
            print(' | '.join('' if v is None else str(v) for v in r))
    elif cmd == 'init':
        print('ok')
