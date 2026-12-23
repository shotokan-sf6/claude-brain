r"""0035 (2026-12-22, T-181): the economy counters for every stored set, and metric_defs.internal.

set_stats / game_stats econ_* and set_decision_presses (shotokan/economy.fill_all): Drive / OD / super bars spent, Drive lost
and gained on block, rounds lost and the ones lost holding 3 super bars (the loser from the game's round results), damage dealt
by situation, both players' decision presses. They back the registry metrics press_share, drive_spent_pr, od_pr,
drive_lost_block_pr, drive_gain_block_pr, super_pr, lost_round_full_super and dealt_<situation>, which were 'value' metrics the
MR bands page computed by itself (Rule 3). Sets ingested from now on get them from the ingest step `economy`.

metric_defs.internal (schema.sql) is added by ensure() before this runs and filled by its meta refresh after it. Works from
sf6.db alone (one pass over resources, games, hits and game_stats). Safe to run again.
"""


def up(con):
    from shotokan import economy
    n_sets, n_rows = economy.fill_all(con)
    print(f"  0035: economy counters for {n_rows} game-player rows in {n_sets} sets")
