r"""The publish hold (T-223, 2026-12-24): a file beside sf6.db that keeps the site as it is while a piece of work has the
database half updated.

`code finish` writes it once it holds the sf6.db lock, before its first lock step, and takes it away only when every step ran.
A failed step, a crash or a restart leaves it, although the lock is free again by then: until T-223 the next hourly publish
uploaded whatever the failed run had left. It is not a lock: anything may write sf6.db meanwhile, only publishing looks at it.

  history\sf6.db.publish-hold    {label: {ticket, why, since, step}}, one entry per piece of work

`publish auto` skips the hour and logs why (its --force doesn't skip the hold), `cli.py publish` refuses without --force,
`cli.py publish hold` shows it and `cli.py publish hold --clear [LABEL]` takes it away by hand. A file that can't be read counts as a hold.
"""
import datetime, json, os

import paths

UNREADABLE = '(unreadable)'


def path(db=None):
    return os.path.abspath(db or paths.DB) + '.publish-hold'


def read(db=None):
    """{label: entry}; {} without a hold."""
    p = path(db)
    try:
        with open(p, encoding='utf-8') as f:
            d = json.load(f)
        if not (isinstance(d, dict) and all(isinstance(v, dict) for v in d.values())): raise ValueError('not a list of holds')
        return d
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as e:
        return {UNREADABLE: dict(why=f'{p} could not be read ({type(e).__name__})')}


def _write(d, db):
    p = path(db)
    if not d:
        if os.path.exists(p): os.remove(p)
        return
    with open(p + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(d, f, indent=1); f.flush(); os.fsync(f.fileno())   # a power cut must not lose it
    os.replace(p + '.tmp', p)


def put(label, db=None, **entry):
    """Write or update a label's hold; the first `since` stays."""
    d = read(db); d.pop(UNREADABLE, None)
    d[label] = dict(dict(since=datetime.datetime.now().isoformat(timespec='seconds')), **dict(d.get(label) or {}, **entry))
    _write(d, db)


def clear(label=None, db=None):
    """Take one label's hold away, or all of them. Returns the labels taken away."""
    d = read(db)
    gone = [k for k in d if label is None or k == label]
    if gone: _write({k: v for k, v in d.items() if k not in gone}, db)
    return gone


def text(db=None):
    """One line per hold, or None."""
    return '; '.join(f"{k} since {v.get('since') or '?'}: {v.get('why') or '?'}" for k, v in read(db).items()) or None
