r"""Frame data: what is ours and what stays internal (T-118, shog 2026-12-17).

tools\frame_data\<char>.json holds two kinds of values. The analyzer needs both, so the local files keep everything; only
our own values leave this PC (the tools repo, claude-brain, the site snapshot, the MCP). SuperCombo shows no content
licence and the FAT app's data is GPL-3.0; frame data isn't protected content, but we respect people's work (shog).

  ours (PUBLIC)       character, aliases (analyzer label -> input: our name mapping), reach / reach_vs_move (contact
                      distances measured from the captures, whiff_reach.py), cancel (measured from combo routes,
                      cancel_measure.py), poke_class (hand marks), sweep / slide (hand lists; the sweep entries' `knockdown`
                      flag is read from the wiki and is left out), and their *_note texts
  internal            source / note (they quote the wiki), block_adv, frames, hit, stand (SuperCombo wiki), invuln /
                      invuln_moves (the wiki's invincibility notes via FAT), their *_note texts, and any key not listed
                      as ours (a new field stays internal until it is added to PUBLIC)

The other files in frame_data\ are ours and ship whole: <char>_boxes.json (box_probe.lua in training mode),
projectile_speeds.json (fitted from the captures), startup_measured.json (punish calibration), movement_measured.json
(walk, dash and raw Drive Rush per character: the punish check's movement table, T-106), whiff_front.json (learned
hurtbox fronts of whiffed moves without a box, the whiff-punish reach check, T-137), README.md.

  public(fd)              -> the character file with only our fields (a new dict; source / note say what was left out)
  public_text(rel, text)  -> the text to ship for frame_data\<rel>, or None when the file doesn't ship (not .json / .md)
  ships(name)             -> whether frame_data\<name> ships at all
  is_character_file(name) -> a <char>.json (filtered), not one of our whole files
  internal_keys(fd)       -> the keys of a character file that must not ship (what `code check` flags in a repo copy)

codesync.py copies frame_data\ through public_text (`code sync`, `code changed`, `code check`); the web repo's
publish\derive\reference.py reads only the same own fields into the snapshot. Measured block advantage and frame counts
are T-114: until then the public copies have no block_adv / frames / hit, and the analyzer's punish and frame-trap
checks are thinner there (it doesn't crash; tests\test_framedata_public.py).
"""
import json, os, re

PUBLIC = ('character', 'aliases', 'reach', 'reach_note', 'reach_vs_move', 'cancel', 'cancel_note',
          'poke_class', 'poke_class_note', 'sweep', 'sweep_note', 'slide', 'slide_note')
WIKI_SWEEP_KEYS = ('knockdown',)   # inside each sweep entry: the wiki's knockdown column (sweeps.py mark)
# our own files, shipped as they are (not character files): box libraries, projectile speeds, measured startups, and the
# move property reference (T-114, 2026-12-17): move_frames.json, the move id map action_ids.json, the hand-checked
# patch-notes -> move ids files patch_moves_<patch>.json; the approach movement table movement_measured.json (T-106);
# the learned whiff fronts whiff_front.json (T-137)
OWN_FILES = re.compile(r'(_boxes\.json|^projectile_speeds\.json|^startup_measured\.json|^movement_measured\.json|^whiff_front\.json|^move_frames\.json|^action_ids\.json'
                       r'|^patch_moves_\d+\.json|\.md)$', re.I)

SOURCE = ('SHOTOKAN: measured from replay captures (reach, reach_vs_move, cancel) and marked by hand (poke_class, sweep, '
          'slide). Wiki and FAT values (block advantage, startup / active / recovery, hit advantage, stand notes, '
          'invincibility) are not shipped: see README.md in this folder.')
NOTE = ('aliases: analyzer label -> input; "?" takes the strength from the label (L/M/H), OD doubles the button. '
        'Distances are capture units (2 units = 1 training-room square).')


def public(fd):
    """The character file with our own fields only. Unknown keys are dropped (internal by default)."""
    out = {'character': fd.get('character'), 'source': SOURCE, 'note': NOTE}
    for k in PUBLIC:
        if k in fd and k != 'character':
            out[k] = fd[k]
    if isinstance(out.get('sweep'), dict):
        out['sweep'] = {mv: ({a: b for a, b in e.items() if a not in WIKI_SWEEP_KEYS} if isinstance(e, dict) else e)
                        for mv, e in out['sweep'].items()}
    if out['character'] is None:
        del out['character']
    return out


def internal_keys(fd):
    """Keys of a character file that must not ship: anything not in PUBLIC, except our own source / note texts."""
    bad = [k for k in fd if k not in PUBLIC and not (k == 'source' and fd[k] == SOURCE) and not (k == 'note' and fd[k] == NOTE)]
    for mv, e in (fd.get('sweep') or {}).items():
        if isinstance(e, dict) and any(a in e for a in WIKI_SWEEP_KEYS):
            bad.append(f'sweep.{mv}.knockdown')
    return bad


def is_character_file(name):
    return name.lower().endswith('.json') and not OWN_FILES.search(name)


def ships(name):
    """True when frame_data\\<name> goes to the repo copies at all (.json and .md; backups such as x.json.bak-<date> never)."""
    return name.lower().endswith(('.json', '.md'))


def public_text(rel, text):
    """What frame_data\\<rel> ships as: a character file filtered by public(), our other files as they are, None for the
    rest (backups, other types). rel: the path inside frame_data\\ (a bare file name)."""
    name = os.path.basename(rel)
    if not ships(name):
        return None
    if OWN_FILES.search(name):
        return text
    return json.dumps(public(json.loads(text)), ensure_ascii=False, indent=1) + '\n'
