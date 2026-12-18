"""The test setup itself: every data path is a temp folder, never the live data (conftest.py)."""
import os

import conftest


def test_data_paths_are_temp():
    import paths
    home = os.path.normcase(conftest.HOME)
    for p in (paths.HOME, paths.DB, paths.REPLAYS, paths.FEEDBACK, paths.WEB, paths.MANUAL, paths.TICKETS, paths.BEH_CACHE):
        assert os.path.normcase(os.path.abspath(p)).startswith(home), p
    assert paths.CONFIG == {}            # no shotokan.json in the temp home: no real player name or CFN ID
    assert paths.PLAYER_CFN is None
    assert os.environ.get('SF6_MOVES') == ''


def test_tools_on_path_is_this_tree():
    import paths
    assert os.path.normcase(paths.TOOLS) == os.path.normcase(conftest.TOOLS)
