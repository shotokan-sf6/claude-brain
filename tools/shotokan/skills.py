r"""Skill sync: which skills are shared, exporting anonymized copies to the repos, and a drift check.

Local skills live in .claude\skills (references in skill-refs\<skill>\). Two public copies:
  tools repo   (repos\tools\skills)        placeholders {{PLAYER_NAME}}, {{PLAYER_CFN}}, ... (its skills\README.md)
  claude-brain (repos\claude-brain\skills) "the player", %SHOTOKAN_HOME%
Every local skill must be listed in SHARED or LOCAL; `check` flags anything unlisted, missing, behind or leaked.

    py tools\cli.py skills check            # exit 1 when anything is off
    py tools\cli.py skills export [--dry]   # write both repos' copies (then commit them)
"""
import os, re, sys, glob

import paths

SHARED = ['shared-core-review', 'quick-review-report', 'full-review-report', 'replay-review-prediction', 'sf6-replay-analysis',
          'sf6-drive-efficiency', 'sf6-coach-shog', 'sf6-character-notes', 'sf6-fgc-glossary',
          'sf6-footsies-handbook-maj', 'sf6-coach-juzzy-sessions', 'sf6-coach-juzzy-tips', 'sf6-mr-band-coaching',
          'pull-buckler-replays', 'batch-record-replays', 'shotokan-report',
          'coach-shog-optimization-combo-efficiency', 'coach-shog-optimization-confirm-efficiency',
          'coach-shog-optimization-neutralskip-defense',
          'shotokan-player-styles']   # T-101 (2026-12-17): archetypes, set styles, spectra, labels
# sf6-review-dashboard retired 2026-12-18 (T-100 S5): its datasets / lens references moved to full-review-report
# Kept local (CLAUDE.md): creators' paid or session material, private hosts, non-SHOTOKAN skills.
LOCAL = {'sf6-coach-coosco': 'Coosco material', 'sf6-coach-doctaafrikan': 'private coaching sessions',
         'sf6-coach-dualkevin': 'Dual Kevin material', 'sf6-coach-christ': 'Chris Tatarian material', 'highspeedwara-coaching': 'members-only note.com articles',
         'sf6-replay-feedback': 'E.X. Dojo material', 'shotokan-publish': 'private server hosts and paths',
         'impeccable': 'not a SHOTOKAN skill', 'shotokan-coach-satorha': "one player's preferences",
         'shotokan-coach-dywtaste': "one player's preferences", 'shotokan-coach-cheez': "one player's preferences",
         'shotokan-coach-exous': "one player's preferences", 'shotokan-coach-ecason': "one player's preferences",
         'shotokan-coach-schmiddy': "one player's preferences", 'shotokan-coach-rrdoubler': "one player's preferences",
         'shotokan-coach-yamakookie': "one player's preferences",
         'shotokan-drill-creation': 'third-party training mod internals, probe history (T-178)'}
LOCAL_SUFFIX = '-exdojo'                     # every E.X. Dojo lens skill
REPO_ONLY = {'plugin': ['shotokan-setup']}   # skills that exist only in a repo

HOME = paths.HOME
SRC = os.path.join(HOME, '.claude', 'skills')
REFS = os.path.join(HOME, 'skill-refs')
REPOS = {'tools': os.path.join(HOME, 'repos', 'tools', 'skills'), 'plugin': os.path.join(HOME, 'repos', 'claude-brain', 'skills')}
BS = chr(92)

# third-person verbs after a they-swap: they plays -> they play
_KEEP_S = {'always', 'also', 'as', 'its', 'thus', 'plus', 'this', 'less', 'unless', 'perhaps', 'is', 'was', 'has', 'does'}
_AGREE = {'is': 'are', 'was': 'were', 'has': 'have', 'does': 'do', "doesn't": "don't", "isn't": "aren't", "wasn't": "weren't",
          "hasn't": "haven't", "he's": "they're"}


def _verb(m):
    w = m.group(2); lw = w.lower()
    if lw in _AGREE: return f'{m.group(1)} {_AGREE[lw]}'
    if lw in _KEEP_S or not lw.endswith('s') or lw.endswith(('ss', 'us', 'is', "'s")) or len(lw) < 4: return m.group(0)
    if lw.endswith('ies'): w = w[:-3] + 'y'
    elif lw.endswith(('ches', 'shes', 'xes', 'sses', 'oes')): w = w[:-2]
    else: w = w[:-1]
    return f'{m.group(1)} {w}'


def neutral(s):
    """he / his / him -> they / their / them, with verb agreement for the common cases."""
    for a, b in (('himself', 'themselves'), ('him', 'them'), ('his', 'their'), ('he', 'they')):
        s = re.sub(rf'\b{a}\b', b, s); s = re.sub(rf'\b{a.capitalize()}\b', b.capitalize(), s)
    s = re.sub(r"\b(they|They) ([A-Za-z']+)\b", _verb, s)
    for a, b in (('does', 'do'), ('is', 'are'), ('was', 'were'), ('has', 'have'), ("doesn't", "don't"), ("isn't", "aren't")):
        s = re.sub(rf'\b{a} they\b', f'{b} they', s)
        s = re.sub(rf'\b{a.capitalize()} they\b', f'{b.capitalize()} they', s)
    return s


def strip_local(s):
    """Drop E.X. Dojo source blocks (a bullet starting with the source, plus its deeper-indented lines)."""
    out, skip = [], None
    for line in s.split('\n'):
        ind = len(line) - len(line.lstrip())
        if skip is not None:
            if line.strip() and ind <= skip: skip = None
            else: continue
        if re.match(r'\s*- (\*\*)?E\.X\. Dojo, "', line): skip = ind; continue
        if 'E.X. Dojo matchup notes' in line and 'local-only' in line:
            line = re.sub(r' ?The E\.X\. Dojo matchup notes.*?exported copy\.', '', line)
        out.append(line)
    s = '\n'.join(out)
    return re.sub(r',? plus E\.X\. Dojo matchup notes \([^)]*\)', '', s)


def _who():
    """The player's private details, from shotokan.json (player_name, cfn_id, export.real_name, export.windows_user)."""
    ex = paths.CONFIG.get('export') or {}
    return (ex.get('real_name') or '', paths.PLAYER or '', paths.PLAYER_CFN or '', ex.get('windows_user') or '', paths.HOME)


def leaks():
    """Regex of the private strings that must never reach a repo copy."""
    parts = [re.escape(x) for x in _who() if x] + [re.escape(os.path.basename(paths.HOME)), r'E\.X\. Dojo, "']
    return re.compile('|'.join(p for p in parts if p))


def anonymize(s, flavor, pronouns=True):
    """pronouns=False keeps he / his / him as written (agents.py: agent text names players, never 'he')."""
    real, cfn, cid, user, home = _who()
    s = s.replace('\r\n', '\n')
    if real:
        s = re.sub(rf' ?\({real}, (\d{{4}}-\d\d-\d\d)\)', r' (\1)', s); s = re.sub(rf'{real}, (\d{{4}}-\d\d-\d\d)', r'\1', s)
    videos = os.path.join('C:' + BS, 'Users', user, 'Videos') if user else None
    if flavor == 'tools':
        rep = [(f'{real} ({cfn})', '{{PLAYER_NAME}} ({{PLAYER_CFN}})'), (f"{real}'s ({cfn})", "{{PLAYER_NAME}}'s ({{PLAYER_CFN}})"),
               (real, '{{PLAYER_NAME}}'), (cfn, '{{PLAYER_CFN}}'), (cid, '{{PLAYER_CFN_ID}}'), (videos, '{{VIDEOS_DIR}}'),
               (home, '{{COACHING_DIR}}')]
    else:
        rep = [(f"{real}'s ({cfn})", "The player's"), (f'{real} ({cfn})', 'the player'), (f'Coach {cfn}', 'Coach'),
               (f"{real}'s", "the player's"), (real, 'the player'), (f'({cfn})', ''), (cfn, 'the player'),
               (cid, "the player's CFN ID"), (videos, 'the OBS recordings folder'), (home, '%SHOTOKAN_HOME%'),
               ('{{PLAYER_NAME}}', 'the player')]
    rep.append(('$HOME/mnt/' + os.path.basename(home), '$HOME/mnt/<coaching folder>'))
    for a, b in rep:
        if a: s = s.replace(a, b)
    s = strip_local(neutral(s) if pronouns else s)
    if flavor == 'plugin':  # sentence-initial "the player"
        s = re.sub(r'(^|\n\s*(?:[-*>|] |\d+\. )?(?:\*\*)?|[.!?] (?:\*\*)?)the player', lambda m: m.group(1) + 'The player', s)
    return s


def plan():
    """{flavor: {skill: {relative path: exported text}}} for every shared skill."""
    out = {}
    for fl in REPOS:
        d = out[fl] = {}
        for sk in SHARED:
            files = {'SKILL.md': open(os.path.join(SRC, sk, 'SKILL.md'), encoding='utf-8').read()}
            for p in sorted(glob.glob(os.path.join(REFS, sk, '*'))):
                if os.path.isfile(p) and '.bak' not in os.path.basename(p):
                    files['references/' + os.path.basename(p)] = open(p, encoding='utf-8').read()
            d[sk] = {k: anonymize(v, fl) for k, v in files.items()}
    return out


def _read(p):
    return open(p, encoding='utf-8').read().replace('\r\n', '\n') if os.path.exists(p) else None


def check(verbose=True):
    problems = []
    local = sorted(x for x in os.listdir(SRC) if os.path.isfile(os.path.join(SRC, x, 'SKILL.md')))
    for sk in local:
        if sk not in SHARED and sk not in LOCAL and not sk.endswith(LOCAL_SUFFIX):
            problems.append(f'unlisted: {sk} (add it to SHARED or LOCAL in shotokan/skills.py)')
    want = plan(); LK = leaks()
    for fl, root in REPOS.items():
        have = sorted(x for x in os.listdir(root) if os.path.isdir(os.path.join(root, x)))
        for sk in have:
            if sk in LOCAL or sk.endswith(LOCAL_SUFFIX): problems.append(f'{fl}: {sk} is local-only but in the repo')
            elif sk not in SHARED and sk not in REPO_ONLY.get(fl, []): problems.append(f'{fl}: {sk} in the repo but not listed')
        for sk, files in want[fl].items():
            for rel, text in files.items():
                cur = _read(os.path.join(root, sk, rel))
                if cur is None: problems.append(f'{fl}: {sk}/{rel} missing')
                elif cur != text: problems.append(f'{fl}: {sk}/{rel} behind the local copy')
        for sk in os.listdir(root):
            for p in glob.glob(os.path.join(root, sk, '**', '*.md'), recursive=True):
                for i, line in enumerate(open(p, encoding='utf-8'), 1):
                    if LK.search(line): problems.append(f'{fl}: leak {os.path.relpath(p, root)}:{i}: {line.strip()[:90]}')
    if verbose: print('\n'.join(problems) or 'skills in step')
    return problems


def export(dry=False):
    n = 0
    for fl, skills in plan().items():
        for sk, files in skills.items():
            for rel, text in files.items():
                p = os.path.join(REPOS[fl], sk, rel)
                if _read(p) == text: continue
                n += 1; print(('would write ' if dry else 'wrote ') + os.path.relpath(p, HOME))
                if not dry:
                    os.makedirs(os.path.dirname(p), exist_ok=True); open(p, 'w', encoding='utf-8', newline='\n').write(text)
    print(f'{n} files {"to write" if dry else "written"}')
    return n
