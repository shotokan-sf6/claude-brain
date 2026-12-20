"""Full-round ticks in the game-state timeline (T-12 step 2, shog 2026-12-19, Q2: TICK_UNDER = 100).

Regression: until T-12 the timeline ticked only once the round timer was under 40, so the hand-built capture
(fixtures\\drive_lens.json: one round, 210 live frames at @99-@96) had no tick rows. Now a tick lands every 60 live frames
from the round's first live frame."""
import os

from shotokan import timeline as TL

FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fixtures')


def test_ticks_cover_the_whole_round():
    rows = TL.facts_from_capture(os.path.join(FIXTURES, 'drive_lens.json'))
    cols = TL.ROW_COLS
    ticks = [dict(zip(cols, r)) for r in rows if r[cols.index('trigger')] == 'tick']
    assert TL.TICK_UNDER == 100
    assert [t['frame'] for t in ticks] == [1, 61, 121, 181]          # every 60 live frames from the first live frame
    assert all(t['round_timer'] >= 96 for t in ticks)                # far above the old @40 cut
    assert sum(1 for r in rows if r[cols.index('trigger')] == 'round_start') == 1
