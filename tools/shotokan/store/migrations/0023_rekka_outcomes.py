r"""0023 (2026-12-17): rekka chains keep the defender's real choice and record what came of it (T-125, shog approved
K1-K3 2026-12-17; shotokan/rekka.py; facts in work\t125\facts.md).

New rekka_chains columns per stage (schema.sql; `ensure()` adds them): s<n>_def_wait (frames from the defender's first
free frame to the action), s<n>_out (next stage hit / blocked / parried / whiffed / interrupted, beat next stage when the
attacker continued; defender hit first / attacker hit first / attacker blocked / nothing within 30 frames when the attacker
stopped), s<n>_out_dmg (HP lost by the side that was hit) and s<n>_next_lead (frames the next stage started before the
defender was free). The meaning of existing columns changes: s<n>_def is the real choice ('hit by next stage' is gone: an
outcome now, s<n>_out; 'waited' splits into waited / walked forward / walked back) and s<n>_def_won uses 30 frames (90
before). New set_stats / game_stats counters rkd_s<n>_cont / _stop / _press_cont / _press_stop / _press_won / _walkf /
_walkb / _stop_wait; rkd_s<n>_press now counts every press and rkd_s<n>_wait every hold (walks included).

Yasmine's Daloy ng Tubig joins rekka.REKKAS (K3) as kind 'rekka-like' (shog, 2026-12-17: Jamie's is the only true rekka;
Yasmine's works like one but its counterplay changes the rules): new column rekka_chains.kind (rekka / rekka-like) and her own
counter family rkl_* / rkld_* (metrics rekkalike_*), never pooled with Jamie's rk_* / rkd_* (rekka_*). And the analyzer labels its second follow-up (ATK_SPA_236P_03) "Alon 2"
instead of "Alon" (K2): stored labels change only through a re-analysis of the Yasmine sets.

Stored rows change only by re-reading the captures, so this migration only reports: run `py tools\cli.py rekka backfill`
(Jamie and Yasmine sets, no re-analysis), and re-analyze the Yasmine sets for the label. Safe to run again.
"""


def up(con):
    old = con.execute("SELECT COUNT(*) FROM rekka_chains WHERE s1_def = 'hit by next stage' OR s2_def = 'hit by next stage' "
                      "OR s3_def = 'hit by next stage'").fetchone()[0]
    yas = con.execute("SELECT COUNT(DISTINCT set_key) FROM games WHERE p1_char = 'Yasmine' OR p2_char = 'Yasmine'").fetchone()[0]
    if old or yas:
        print(rf'  0023: {old} rekka_chains rows still hold the old defender choice; {yas} sets with Yasmine. Run '
              r'py tools\cli.py rekka backfill (Jamie + Yasmine), then re-analyze the Yasmine sets for the "Alon 2" label '
              r'(py tools\cli.py reanalyze --live --sets ...)')
