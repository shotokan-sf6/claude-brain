r"""0036 (2026-12-23, T-190): Buckler's recent and highest MR per ranked phase and character.

New tables player_phase_mr (cfn_id, phase, character: recent MR / LP / league / ranking at the end of the phase, the highest
MR in the phase and its ranking) and phase_mr_pulls (every pull per player and phase, and the queue), in schema.sql;
`ensure()` creates them before this runs. The rows come from Buckler, never from sf6.db, so this migration only reports:
the coordinator runs the first live pull (`py tools\cli.py buckler phase-mr pull CFN`), then `pull --notable` for the
notable players. From then on the ingest step 'phasemr' queues every new set's players and `review ingest` / `queue run`
start a background pull of the queue. Safe to run again.
"""


def up(con):
    n = con.execute('SELECT COUNT(*) FROM player_phase_mr').fetchone()[0]
    print(f'  T-190: player_phase_mr has {n} rows; first pull by hand: py tools\\cli.py buckler phase-mr pull CFN (makes Buckler calls)')
