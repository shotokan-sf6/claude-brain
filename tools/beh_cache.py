"""Count behavior.counts for every capture in the capture folders and merge them into the behaviour cache
(history\\beh_cache.json, shotokan/behcache.py; T-86). A full rebuild by hand: the spectra step fills the cache per set."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import behavior, paths
from shotokan import behcache
DIRS = [d for d in paths.CAPTURE_DIRS if os.path.isdir(d)]   # SHOTOKAN_REPLAYS + SHOTOKAN_CAPTURE_DIRS (see paths.py)
cache = {}
for d in DIRS:
    for f in sorted(os.listdir(d)):
        if (f.endswith('.json') and len(f) == 14 or f.endswith('.json.gz') and len(f) == 17) and f[:9].isalnum() and f[:9] not in cache:
            try: cache[f[:9]] = dict(behavior.counts(os.path.join(d, f)), _v=behavior.VERSION)
            except Exception as e: print('skip', f, e)
behcache.update(cache)
print(len(cache), 'replays ->', behcache.path())
